"""Suggest local Pen glass from aligned, interface-free sRGB plates. No AE session needed.

Only explicit IDs are edited. Without --out, print the proposed changes without
writing anything. One tint per rectangle is shared across all sampled frames.
"""

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from check_contrast import luminance
from pen_artwork import index_board
from pen_bridge import require, write_new
from pen_capture import check_assets
from pen_materials import effects, validate
from pen_scene import num, paint
from pen_sync import safe

# Transmission, tint, blur radius (px), shadow opacity, inner highlight opacity.
PRESETS = {
    "adaptive": (68, 60, 23, 18, 40),
    "clear": (84, 30, 10, 10, 32),
    "frost": (60, 48, 36, 18, 42),
    "dark": (38, 35, 24, 22, 30),
    "light": (35, 24, 22, 12, 70),
}
PRESETS["custom"] = PRESETS["adaptive"]
CONTROLS = ("transmission", "tint", "blur", "shadow", "highlight")
SRGB = [.3127, .329, .64, .33, .30, .60, .15, .06]


def local(name, extension):
    path = Path(name)
    require(path.suffix.lower() == extension and ".." not in path.parts and
            not (path.drive and not path.is_absolute()) and
            all(":" not in part for part in path.parts if part != path.anchor),
            "Expected a local " + extension + " path")
    return safe(path.absolute())


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate JSON key")
    return obj


def targets(doc, board, ids):
    """Resolve literal coordinates relative to the board, never the desktop canvas."""
    require(board and ids and len(set(ids)) == len(ids), "Select a board and distinct rectangle IDs")
    _, index = index_board(doc, board)
    require(all(key in index for key in ids), "Unknown rectangle ID on this board")
    root = index[board]
    size = (root.get("width"), root.get("height"))
    require(all(type(v) in (int, float) and 0 < v <= 30000 and int(v) == v for v in size),
            "Expected integer board dimensions at 1x")
    selected = {}

    def walk(n, x, y, clips):
        key = n["id"]
        if key not in needed:
            return
        validate(n)
        require(n.get("enabled", True) is True and not n.get("locked") and not n.get("reusable")
                and num(n.get("opacity", 1), "opacity") == 1 and not num(n.get("rotation", 0), "rotation")
                and not any(n.get(k) for k in ("scale", "scaleX", "scaleY", "skew", "transform")),
                "Resolve hidden, linked, locked or transformed node " + key)
        if key != board:
            x += num(n.get("x", 0), "x")
            y += num(n.get("y", 0), "y")
        if key in ids:
            require(n["type"] == "rectangle" and not n.get("children"), "Choose a rectangle: " + key)
            w, h = (num(n.get(d), d, 1) for d in ("width", "height"))
            num(n.get("cornerRadius", 0), "uniform radius", 0)
            require(all(x >= l and y >= t and x + w <= r and y + h <= b for l, t, r, b in clips),
                    "Plate outside board or clipping frame: " + key)
            selected[key] = (n, (math.floor(x), math.floor(y), math.ceil(x + w), math.ceil(y + h)))
            return
        default = "none" if n["type"] == "group" else None
        require(n["type"] in ("frame", "group") and n.get("layout", default) == "none",
                "Use explicit layout:none ancestors: " + key)
        if n.get("clip"):
            require(not n.get("cornerRadius"), "Resolve rounded clipping at " + key)
            clips = clips + [(x, y, x + num(n.get("width"), "width", 1), y + num(n.get("height"), "height", 1))]
        for child in n.get("children", []):
            walk(child, x, y, clips)

    needed = set()
    for key in ids:
        require(index[key]["type"] == "rectangle", "Choose a rectangle: " + key)
        while key:
            needed.add(key)
            key = index[key]["parent"]
    for page in doc["children"]:
        for node in page["children"] if page["type"] == "page" else [page]:
            if node.get("type") == "frame" and node["id"] == board:
                walk(node, 0, 0, [(0, 0, *size)])
    require(selected.keys() == set(ids), "Nested or invalid target selection")
    return size, selected


def sample(backgrounds, size, selected):
    """Bound memory to one frame and small strips. Include the full box for safety."""
    require(backgrounds, "Supply one or more aligned, UI-free background PNGs")
    result = {key: [] for key in selected}
    for i, name in enumerate(backgrounds, 1):
        with local(name, ".png").open("rb") as stream:
            require(stream.read(25)[24:] == b"\x08", "Expected 8-bit PNG")
            stream.seek(0)
            with Image.open(stream, formats=["PNG"]) as im:
                require(im.size == size and not im.is_animated and im.mode in ("RGB", "RGBA")
                        and "transparency" not in im.info, "Use a 1x RGB(A) PNG still matching the board")
                require("icc_profile" not in im.info and abs(im.info.get("gamma", .45455) - .45455) < .001
                        and np.allclose(im.info.get("chromaticity", SRGB), SRGB, atol=.001)
                        and not any(c[0] == b"cICP" for c in getattr(im, "private_chunks", ())),
                        "Use a standard sRGB export without an embedded profile")
                for key, (_, (l, t, r, b)) in selected.items():
                    total = np.zeros(3)
                    peak = np.zeros(3)
                    dark, area = 0, (b - t) * (r - l)
                    lo, hi = 1., 0.
                    for y in range(t, b, 64):
                        pixels = np.asarray(im.crop((l, y, r, min(y + 64, b))))
                        if im.mode == "RGBA":
                            require(pixels[..., 3].min() == 255, f"Missing backdrop under {key} in frame {i}")
                        rgb = pixels[..., :3]
                        total += rgb.sum(axis=(0, 1), dtype=float)
                        peak = np.maximum(peak, rgb.max(axis=(0, 1)))
                        lum = luminance(rgb)
                        dark += int(np.count_nonzero(lum < .01))
                        lo, hi = min(lo, lum.min()), max(hi, lum.max())
                    result[key].append(dict(mean=(total / area).round(3).tolist(), darkFraction=round(dark / area, 6),
                                            peak=peak.tolist(), luma=[round(float(lo), 6), round(float(hi), 6)]))
    return result


def byte(percent):
    return round(percent * 255 / 100)


def color(rgb, alpha):
    return "#" + "".join(f"{round(x):02X}" for x in rgb) + f"{alpha:02X}"


def design(n, samples, preset, overrides):
    key = n["id"]
    require(isinstance(n.get("fill"), str), "Use a single literal fill: " + key)
    prev = paint(n["fill"], key)
    require(isinstance(n.get("stroke", "#fff"), str) and not n.get("strokeDash")
            and not n.get("strokeDashPattern") and not isinstance(n.get("strokeWidth"), dict),
            "Protect styled borders: " + key)
    paint(n.get("stroke"), key)
    cfg = dict(zip(CONTROLS, PRESETS[preset]))
    cfg.update(overrides)
    warnings = []
    if int(prev[-2:], 16) >= 240:
        warnings.append("opaque-original-fill")
    if any(s["darkFraction"] >= .5 for s in samples):
        warnings.append("near-black-backdrop")
    mean = np.mean([s["mean"] for s in samples], axis=0)
    light = preset == "light"
    base = np.array([242, 245, 248] if light else [21, 24, 28])
    # Limit colour cast even on saturated sources. Actual local light comes through the fill.
    reflected = 203 + mean * (50 / 255) if light else mean * (52 / max(52, max(mean)))
    rgb = np.rint(base + (reflected - base) * cfg["tint"] / 100)
    peak = np.max([s["peak"] for s in samples], axis=0)

    def white_estimate(transmission):
        # Conservative per-channel high envelope, before blur and colour management.
        composite = rgb + (peak - rgb) * byte(transmission) / 255
        return 1.05 / (.05 + float(luminance(composite)))

    if preset == "adaptive" and "transmission" not in overrides and white_estimate(cfg["transmission"]) < 4.5:
        while cfg["transmission"] and white_estimate(cfg["transmission"]) < 4.5:
            cfg["transmission"] -= 1
        warnings.append("reduced-transmission-for-white-type")
    if white_estimate(cfg["transmission"]) < 4.5:
        warnings.append("review-white-type")
    if not byte(cfg["transmission"]):
        warnings.append("opaque-result")
    n["fill"] = color(rgb, 255 - byte(cfg["transmission"]))
    width = num(n.get("strokeWidth", 1), "strokeWidth", 0)
    if "stroke" not in n or "highlight" in overrides:
        alpha = max(1, byte(cfg["highlight"])) if cfg["highlight"] else 0
        if alpha and width == 0:
            width = 1
        n["stroke"] = color([255] * 3, alpha)
        n["strokeWidth"] = width
        n.setdefault("strokeAlignment", "inner")
    else:
        cfg["highlight"] = None  # Existing brand border preserved.
    alignment = n.get("strokeAlignment", "inner")
    require(alignment in ("inner", "center", "outer")
            and (alignment != "inner" or width < min(n["width"], n["height"])),
            "Invalid stroke at " + key)
    fx = n.get("effect", [])
    if isinstance(fx, dict):
        fx = [fx]
    require(isinstance(fx, list) and all(isinstance(e, dict) and e.get("enabled", True) is True
            and (e.get("type") == "background_blur"
                 or (e.get("type") == "shadow" and e.get("shadowType", "outer") == "outer"))
            for e in fx), "Protect unsupported or disabled effects at " + key)
    effects(n)  # Reject duplicate effects before applying changes.
    blur = next((e for e in fx if e["type"] == "background_blur"), None)
    if blur is None:
        blur = dict(type="background_blur")
        fx.insert(0, blur)
    blur["radius"] = cfg["blur"]
    shadow = next((e for e in fx if e["type"] == "shadow"), None)
    if shadow and "shadow" not in overrides:
        cfg["shadow"] = None  # Existing shadow preserved.
    elif cfg["shadow"]:
        if not shadow:
            shadow = dict(type="shadow", shadowType="outer", offset=dict(x=0, y=6), blur=18, spread=0)
            fx.append(shadow)
        paint_color = paint(shadow.get("color", "#071322"), key)
        shadow["color"] = "#" + paint_color[:6] + f"{byte(cfg['shadow']):02X}"
    elif shadow:
        fx.remove(shadow)
    n["effect"] = fx
    effects(n)
    return dict(id=key, fill=n["fill"], controls=cfg, samples=samples, warnings=warnings,
                whiteContrastEstimate=round(white_estimate(cfg["transmission"]), 2))


def plan(source, board, ids, backgrounds, preset="adaptive", out=None, **controls):
    """Create a sibling copy only on explicit request. No document is executed."""
    require(preset in PRESETS and set(controls) <= set(CONTROLS), "Unknown preset or control")
    overrides = {k: num(v, k, 0, 100) for k, v in controls.items() if v is not None}
    require(preset != "custom" or overrides, "Set at least one custom control")
    path = local(source, ".pen")
    destination = local(out, ".pen") if out is not None else None
    if destination:
        require(destination.parent == path.parent and not destination.exists(), "Choose a new sibling .pen file")
    raw = path.read_bytes()
    doc = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
    check_assets(doc, path.parent)
    size, selected = targets(doc, board, ids)
    evidence = sample(backgrounds, size, selected)
    plates = [dict(design(n, evidence[key], preset, overrides), bounds=box)
              for key, (n, box) in selected.items()]
    body = json.dumps(doc, ensure_ascii=False, allow_nan=False, indent=2)
    if destination:
        require(path.read_bytes() == raw, "Document changed. Save and retry")
        write_new(destination, body)
    return dict(status="written" if destination else "preview", board=board, preset=preset,
                output=destination.name if destination else None, plates=plates,
                review="Estimate only. Check actual foreground contrast and glass motion in Pen and AE.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("source", type=Path)
    parser.add_argument("--board", required=True)
    parser.add_argument("--id", dest="ids", action="append", required=True, help="Repeat for each glass rectangle")
    parser.add_argument("--background", dest="backgrounds", action="append", required=True, type=Path,
                        help="Repeat for aligned 1x PNG backgrounds with UI hidden")
    parser.add_argument("--preset", choices=PRESETS, default="adaptive")
    for key in CONTROLS:
        parser.add_argument("--" + key, type=float, help="0 to 100 px" if key == "blur" else "0 to 100 percent")
    parser.add_argument("--out", type=Path, help="New sibling .pen path. Omit to preview")
    try:
        report = plan(**vars(parser.parse_args(argv)))
    except (ValueError, TypeError, KeyError, OSError, AttributeError, RecursionError, OverflowError,
            Image.DecompressionBombError) as e:
        print(json.dumps(dict(status="error", message=str(e))), file=sys.stderr)
        return 2
    print(json.dumps(report, allow_nan=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
