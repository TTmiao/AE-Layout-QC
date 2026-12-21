"""Spot contrast risks on matched, opaque, text-free sRGB plates. No compliance verdict."""
import argparse
import json
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image


def opaque_rgba16(stream, width, height):
    """Prove both bytes of alpha are opaque, before Pillow reduces RGB to 8 bits.

    For an opaque row over opaque prior rows, each PNG predictor's alpha residual
    is known. Only the first column and first row have zero-valued neighbors.
    """
    if width * height > 24_000_000:
        raise ValueError("16 位底片最多支持 2400 万像素")
    stream.seek(8)
    decoder = zlib.decompressobj()
    row_size = 1 + 8*width
    row, carry = 0, b""
    opaque = b"\xff" * (width-1)
    zeros = b"\x00" * (width-1)
    half = b"\x80" * (width-1)
    try:
        while True:
            header = stream.read(8)
            if len(header)!=8:
                raise ValueError("PNG 数据不完整")
            size, kind = int.from_bytes(header[:4],"big"), header[4:]
            if kind == b"IEND":
                break
            if kind != b"IDAT":
                stream.seek(size+4, 1)
                continue
            while size:
                chunk = stream.read(min(size, 65536))
                if not chunk:
                    raise ValueError("PNG 数据不完整")
                size -= len(chunk)
                while chunk:
                    part = decoder.decompress(chunk, row_size-len(carry))
                    chunk = decoder.unconsumed_tail
                    carry += part
                    if decoder.unused_data or row >= height and carry:
                        raise ValueError("PNG 像素数据超长")
                    if len(carry) == row_size:
                        f = carry[0]
                        if f > 4:
                            raise ValueError("PNG 过滤方式无效")
                        first = (255,255,0,128,0)[f] if row else 255
                        rest = (opaque,zeros,zeros,zeros,zeros)[f] if row else (opaque,zeros,opaque,half,zeros)[f]
                        expected = bytes([first]) + rest
                        if carry[7::8]!=expected or carry[8::8]!=expected:
                            raise ValueError("16 位底片含透明像素，先与实际背景合成")
                        row += 1
                        carry = b""
            stream.seek(4,1)
    except zlib.error as exc:
        raise ValueError("PNG 压缩数据异常") from exc
    if not decoder.eof or carry or row!=height:
        raise ValueError("PNG 数据不完整")


def read_png(root, name, size, mask=False, allow_16=False):
    rel = Path(name)
    if rel.anchor or ".." in rel.parts or rel.suffix.lower() != ".png":
        raise ValueError("需要 PNG 目录内的相对路径")
    path = (root / rel).resolve()
    if not path.is_relative_to(root):
        raise ValueError("路径越界")
    with path.open("rb") as f:
        header = f.read(29)
        wide = len(header)==29 and header[24]==16
        if wide and allow_16 and not mask:
            if header[25] not in (2,6) or header[26:29]!=bytes(3):
                raise ValueError("请使用非交错 RGB 或 RGBA 16 位底片")
        elif header[24:25] != b"\x08":
            raise ValueError("仅支持 8 位 PNG")
        f.seek(0)
        with Image.open(f) as im:
            if im.format != "PNG" or list(im.size) != size or getattr(im, "is_animated", False):
                raise ValueError("需要与清单同尺寸的 PNG 静帧")
            if mask:
                if im.mode != "L" or "transparency" in im.info:
                    raise ValueError("墨迹蒙版需为无透明通道的灰度图")
                return np.asarray(im)
            if im.mode not in ("RGB", "RGBA") or "transparency" in im.info:
                raise ValueError("底片需为不透明 RGB")
            if wide and im.mode=="RGBA":
                opaque_rgba16(f,*im.size)
                f.seek(0)
            if im.mode == "RGBA" and im.getchannel("A").getextrema() != (255, 255):
                raise ValueError("底片含透明像素，先与实际背景合成")
            info = im.info
            primaries = [.3127, .329, .64, .33, .30, .60, .15, .06]
            if ("icc_profile" in info or abs(info.get("gamma", .45455) - .45455) > .001
                    or not np.allclose(info.get("chromaticity", primaries), primaries, atol=.001)
                    or any(c[0] == b"cICP" for c in getattr(im, "private_chunks", ()))):
                raise ValueError("需先核准并转换为标准 sRGB，不接受未经核实的色彩配置")
            return np.asarray(im)[..., :3]


def luminance(rgb):
    v = np.asarray(rgb, dtype=np.float64) / 255
    return np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4) @ [.2126, .7152, .0722]


def ints(v, n, lo, hi):
    return isinstance(v, list) and len(v) == n and all(type(x) is int and lo <= x <= hi for x in v)


def measure(s, size, threshold, read):
    if not ints(s["rgb"], 3, 0, 255) or not ints(s["inkBox"], 4, 0, max(size)):
        raise ValueError("需要 8 位 RGB 和整数墨迹框")
    l, t, r, b = s["inkBox"]
    if not (l < r <= size[0] and t < b <= size[1]):
        raise ValueError("墨迹框越界或为空")
    bg = read(s["plate"], size, False)[t:b, l:r]
    use = np.ones((b-t, r-l), dtype=bool)
    if "mask" in s:
        use = read(s["mask"], size, True)[t:b, l:r] >= 128
        if not use.any():
            raise ValueError("指定范围内没有墨迹蒙版像素")
    fg, back = luminance(s["rgb"]), luminance(bg[use])
    ratios = (np.maximum(fg, back) + .05) / (np.minimum(fg, back) + .05)
    idx = np.argmin(ratios)
    y, x = np.unravel_index(np.flatnonzero(use)[idx], use.shape)
    p05, p50, p95 = np.percentile(ratios, [5, 50, 95])
    below = int((ratios < threshold).sum())
    return dict(at=s["id"], mode="mask" if "mask" in s else "box", pixels=len(ratios),
                minimum=float(ratios[idx]), worstXY=[l+int(x), t+int(y)],
                p05=float(p05), p50=float(p50), p95=float(p95), belowCount=below,
                belowFraction=below / len(ratios))


def audit(d, read):
    if not isinstance(d, dict) or d.get("version") != 1 or not ints(d.get("size"), 2, 1, 100000):
        raise ValueError("需要 version 1 清单和定帧尺寸")
    samples, limit = d["samples"], d["threshold"]
    if type(limit) not in (int, float) or not 1 <= limit <= 21:
        raise ValueError("清单必须指定 1 到 21 的参考阈值")
    if not isinstance(samples, list) or not samples or any(
            not isinstance(s, dict) or not isinstance(s.get("id"), str) or not s["id"] for s in samples
    ) or len({s["id"] for s in samples}) != len(samples):
        raise ValueError("samples 必须非空，id 需为唯一字符串")
    result = dict(threshold=limit, measurements=[], issues=[], unverified=[], samples=len(samples))
    for s in samples:
        try:
            if d.get("colorSpace") != "sRGB" or d.get("plateConfirmed") is not True or d.get("opaqueText") is not True:
                raise ValueError("未确认 sRGB、同帧无字底片和不透明纯色字")
            m = measure(s, d["size"], limit, read)
            result["measurements"].append(m)
            if m["belowCount"]:
                result["issues"].append(dict(at=s["id"], code="contrastRisk", belowFraction=m["belowFraction"]))
        except (KeyError, TypeError, ValueError, OSError, Image.DecompressionBombError) as e:
            result["unverified"].append(dict(at=s["id"], message=str(e)))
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
        d = json.loads(args.input.read_text(encoding="utf-8-sig"))
        report = audit(d, lambda *a: read_png(root, *a))
    except (ValueError, TypeError, KeyError, OSError) as e:
        report = dict(status="invalid", error=str(e))
    js = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    if args.out:
        try:
            with args.out.open("x", encoding="utf-8") as f:
                f.write(js + "\n")
        except OSError as e:
            print(e, file=sys.stderr)
            return 2
        print(report["status"], report.get("error", ""))
    else:
        print(js)
    return {"pass": 0, "issues": 1, "incomplete": 2, "invalid": 2}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
