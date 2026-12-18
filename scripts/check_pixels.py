"""Cross-check stationary transparent AE card renders against a layout manifest."""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

DEFAULTS = dict(alphaThreshold=201, inkThreshold=141, edgeContrast=12,
                inkMode="light", gapBias=1)


def numeric(v):
    return type(v) in (float, int) and math.isfinite(v)


def box(b):
    return (isinstance(b, (tuple, list)) and len(b) == 4 and all(map(numeric, b))
            and b[0] < b[2] and b[1] < b[3])


def load_panel(folder, panel):
    name = Path(panel["png"])
    if name.anchor or ".." in name.parts or name.suffix.lower() != ".png":
        raise ValueError("panel.png 必须是 PNGDIR 内的相对 PNG 路径")
    file = (folder / name).resolve()
    if not file.is_relative_to(folder):
        raise ValueError("PNG 文件位于允许目录之外")
    with Image.open(file) as im:
        if im.format != "PNG" or im.size != (panel["width"], panel["height"]):
            raise ValueError("PNG 格式或像素尺寸与清单不符")
        if getattr(im, "is_animated", False):
            raise ValueError("请提供定帧 PNG")
        return np.asarray(im.convert("RGBA"))


def scan_panel(px, panel, rows, cfg, report):
    """Pixel coordinates refer to outer edges, with right/bottom exclusive."""
    pid, (h, w) = panel["id"], px.shape[:2]
    if not rows or not box(panel["bounds"]) or [w, h] != [panel["width"], panel["height"]]:
        raise ValueError("缺行、内框无效或画幅不匹配")
    if any(not box(r["frame"]) or not box(r["textBox"]) or
           (r.get("imageBox") is not None and not box(r["imageBox"])) for r in rows):
        raise ValueError("缺有效 frame、textBox 或 imageBox")
    rows = sorted(rows, key=lambda r: r["frame"][1])
    frames = [r["frame"] for r in rows]
    tol = cfg["tolerance"]
    alpha = cfg["alphaThreshold"]
    if px[..., 3].min() == 255:
        raise ValueError("需要透明卡片原尺寸 PNG，不能用已合成的背景")
    # Search across the stack, rather than slicing every row at its nominal Y.
    # The central strip avoids image wells, corner curves and isolated glints.
    left, right = max(f[0] for f in frames), min(f[2] for f in frames)
    x = max(0, math.ceil(left + (right - left) * .34))
    x2 = min(w, math.floor(right - (right - left) * .10))
    y = max(0, math.floor(frames[0][1]) - 4)
    y2 = min(h, math.ceil(frames[-1][3]) + 4)
    if x2 - x < 8 or y2 - y < 5:
        raise ValueError("各行没有足够的共用扫描区域")
    run = (px[y:y2, x:x2, 3] > alpha).mean(axis=1) >= .75
    start, end = np.flatnonzero(np.diff(np.r_[False, run, False])).reshape(-1, 2).T + y
    bands = [(int(t), int(b)) for t, b in zip(start, end) if b - t >= 4]
    if len(bands) != len(rows) or bands[0][0] == y or bands[-1][1] == y2:
        report["unverified"].append(dict(at=str(pid), code="bands", expected=len(rows),
                                         actual=bands, message="框数不符或扫描区域边缘未闭合"))
        return

    for i, (r, (t, b)) in enumerate(zip(rows, bands)):
        l, top, right, bottom = r["frame"]
        key = dict(panel=pid, row=r["id"])
        m = dict(**key, band=[t, b])
        report["measurements"].append(m)

        def flag(code, actual, expected, uncertain=False):
            bucket = "unverified" if uncertain else "issues"
            report[bucket].append(dict(at=f"{pid}/{r['id']}", code=code, actual=actual, expected=expected))

        for label, real, expected in [("frameTop", t, top), ("frameBottom", b, bottom)]:
            if abs(real - expected) > tol:
                flag(label, real, expected)
        if i:
            gap = t - bands[i - 1][1] + cfg["gapBias"]
            target = cfg.get("gap", top - frames[i - 1][3])
            m["gap"] = gap
            if abs(gap - target) > tol:
                flag("gap", gap, target)
        if i == len(rows) - 1:
            m["bottomSpace"] = panel["bounds"][3] - b
            if m["bottomSpace"] < cfg["minBottom"] - tol:
                flag("bottomSpace", m["bottomSpace"], cfg["minBottom"])

        # At least half of the central strip must carry a stroke, not just text.
        strip = px[t:b, x:x2, :3].astype(np.int16)
        # Estimate the frame's fill separately at each X, suppressing glyphs.
        face = np.percentile(strip[1:-1], 25 if cfg["inkMode"] == "light" else 75, axis=0)
        diff = np.median(abs(strip[[0, -1]] - face).max(axis=2), axis=1)
        m["edgeContrast"] = np.round(diff, 1).tolist()
        if min(diff) < cfg["edgeContrast"]:
            flag("edgeContrast", m["edgeContrast"], cfg["edgeContrast"],
                 uncertain=max(diff) < cfg["edgeContrast"])

        # Deliberately use the entire text lane, not the predicted glyph crop.
        a = max(0, math.ceil(l + 3))
        if r.get("imageBox"):
            a = max(a, math.ceil(r["imageBox"][2]) + 1)
        z = min(w, math.floor(right - 3))
        area = px[t+1:b-1, a:z]
        if area.size == 0:
            flag("textLane", [a, z], "可用文字区", True)
            continue
        rgb = area[..., :3]
        if cfg["inkMode"] == "light":
            ink = rgb.min(axis=2) > cfg["inkThreshold"]
        else:
            ink = rgb.max(axis=2) < cfg["inkThreshold"]
        ink &= area[..., 3] > alpha
        yy, xx = np.nonzero(ink)
        if yy.size < 4 or ink.mean() > .65:
            flag("ink", int(yy.size), "可分离文字", True)
            continue
        bbox = [a+int(xx.min()), t+1+int(yy.min()), a+int(xx.max())+1, t+2+int(yy.max())]
        m["ink"] = bbox
        m["centerOffset"] = (bbox[1] + bbox[3] - t - b) / 2
        if abs(m["centerOffset"]) > tol:
            flag("centerOffset", m["centerOffset"], 0)
        if bbox[1] <= t + 1 or bbox[3] >= b - 1:
            flag("inkEdge", [bbox[1], bbox[3]], [t + 2, b - 2])
        if max(abs(u-v) for u, v in zip(bbox, r["textBox"])) > max(2, tol):
            flag("inkBounds", bbox, r["textBox"], True)


def audit(data, read):
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1:
        raise ValueError("需要 version 1 清单")
    panels, rows = data["panels"], data["rows"]
    if not all(isinstance(a, list) and a for a in (panels, rows)):
        raise ValueError("空清单或 panels/rows 格式错误")
    for items in (panels, rows):
        if any(not isinstance(i, dict) or type(i.get("id")) not in (str, int) for i in items):
            raise ValueError("条目必须是含有效 ID 的对象")
        ids = [(i["panel"] if items is rows else None, i["id"]) for i in items]
        if len(set(ids)) != len(ids) or any(k == "" for _, k in ids):
            raise ValueError("ID 缺失或重复")
    policy = data.get("policy", {})
    if not isinstance(policy, dict) or not isinstance(policy.get("pixels", {}), dict):
        raise ValueError("policy 和 pixels 需为对象")
    options = policy.get("pixels", {})
    if set(options) - DEFAULTS.keys():
        raise ValueError("未知 pixels 参数")
    cfg = dict(DEFAULTS, **options)
    cfg.update(tolerance=policy.get("tolerance", 1), minBottom=policy.get("minBottom", 0))
    if "gap" in policy:
        cfg["gap"] = policy["gap"]
    for k, v in cfg.items():
        if k == "inkMode":
            valid = v in ("light", "dark")
        else:
            valid = numeric(v) and v >= 0
            if k in ("alphaThreshold", "inkThreshold", "edgeContrast"):
                valid = valid and v < 255 and (k != "edgeContrast" or v > 0)
        if not valid:
            raise ValueError(f"无效配置 {k}")
    result = dict(issues=[], unverified=[], measurements=[], settings=cfg)
    for warning in data.get("warnings", []):
        result["unverified"].append(dict(code="source.warning", at="manifest", message=str(warning)))
    by_panel = {p["id"]: [] for p in panels}
    if len(by_panel) != len(panels):
        raise ValueError("卡片 ID 重复")
    for r in rows:
        if r["panel"] not in by_panel:
            raise ValueError(f"找不到行 {r['id']} 的所属卡片")
        by_panel[r["panel"]].append(r)
    for p in panels:
        try:
            scan_panel(read(p), p, by_panel[p["id"]], cfg, result)
        except (ValueError, OSError, TypeError, KeyError, Image.DecompressionBombError) as e:
            result["unverified"].append(dict(at=str(p["id"]), code="input", message=str(e)))
    ms = result["measurements"]
    result["stats"] = dict(panels=len(panels), rows=len(rows), frames=len(ms),
                           measuredRows=sum("ink" in m for m in ms),
                           gaps=sum("gap" in m for m in ms),
                           issues=len(result["issues"]), unverified=len(result["unverified"]))
    result["status"] = "issues" if result["issues"] else ("incomplete" if result["unverified"] else "pass")
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", type=Path)
    ap.add_argument("pngdir", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    try:
        root = args.pngdir.resolve(strict=True)
        data = json.loads(args.input.read_text(encoding="utf-8-sig"))
        result = audit(data, lambda panel: load_panel(root, panel))
    except (ValueError, OSError, TypeError, KeyError, OverflowError) as e:
        result = dict(status="invalid", error=str(e))
    js = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
    if args.out:
        try:
            with args.out.open("x", encoding="utf-8") as f:
                f.write(js + "\n")
        except OSError as e:
            print(e, file=sys.stderr)
            return 2
        print(result["status"], result.get("stats", result.get("error")))
    else:
        print(js)
    return {"pass": 0, "issues": 1, "incomplete": 2, "invalid": 2}[result["status"]]


if __name__ == "__main__":
    sys.exit(main())