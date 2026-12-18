"""Create two original, local Pen posters for a non-template round trip."""

import argparse
import json
from math import cos, exp, sin
from pathlib import Path

from pen_sync import safe
from PIL import Image, ImageDraw


def signal(path, variant):
    # A stack of sampled voltage traces. Both files use the same aspect ratio.
    w, h = 1024, 832
    img = Image.new("RGB", (w * 2, h * 2), "#10171D")
    draw = ImageDraw.Draw(img)
    for y in range(48, h, 64):
        for x in range(32, w, 64):
            draw.line([2 * x - 3, 2 * y, 2 * x + 3, 2 * y], "#43545C", 1)
            draw.line([2 * x, 2 * y - 3, 2 * x, 2 * y + 3], "#43545C", 1)
    for k in range(96):
        v = k / 95
        pts = []
        for j in range(512):
            u = j / 511
            x = 110 + 785 * u + 95 * (v - 0.5)
            t = u - 0.45 - 0.10 * cos(v * 5 + variant)
            y = 235 + 450 * v - 170 * u + 190 * exp(-t * t * 13) * sin(10 * t + v * 4 + variant)
            pts.append((x * 2, y * 2))
        hue = tuple(round(a * (1 - v) + b * v) for a, b in zip((227, 249, 239), (49, 165, 204)))
        draw.line(pts, "#FF8053" if 43 <= k <= 45 else hue, width=5 if k == 44 else 2)
    with path.open("xb") as stream:
        img.resize((w, h), Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else 1).save(
            stream, "PNG"
        )


def poster(variant):
    ink, muted, coral = "#F2F0E9", "#ACC2C6", "#FF8053"

    def label(key, x, y, size, value, color=ink, bold=False):
        return dict(
            type="text",
            id=key,
            name=value,
            content=value,
            x=x,
            y=y,
            fontFamily="Microsoft YaHei",
            fontWeight="bold" if bold else "400",
            fontSize=size,
            lineHeight=1.22,
            fill=color,
        )

    def rect(key, x, y, w, h, fill):
        return dict(type="rectangle", id=key, name=key, x=x, y=y, width=w, height=h, fill=fill)

    def frame(key, x, y, w, h, kids):
        return dict(
            type="frame", id=key, name=key, x=x, y=y, width=w, height=h, layout="none", children=kids
        )

    copy_x, image_x = (912, 48) if variant else (68, 624)
    art = rect(
        "Field", image_x, 134, 768, 624, dict(type="image", url=f"signal-{variant}.png", mode="contain")
    )
    legend = frame(
        "Legend",
        copy_x,
        656,
        432,
        58,
        [
            dict(type="ellipse", id="Dot", name="Emitter", x=0, y=13, width=14, height=14, fill=coral),
            label("Sample", 31, 4, 21, "48 000 Hz    /    96 traces", muted),
        ],
    )
    title = (
        label("Headline", copy_x, 456, 96, "波形图谱", ink, True)
        if variant
        else label("Headline", copy_x, 260, 80, "波形", ink, True)
    )
    index = label("Index", copy_x, 212 if not variant else 253, 22, "01     SIGNAL ATLAS", coral, True)
    sub = label("Subtitle", copy_x, 375 if not variant else 316, 30, "A study of sound", muted)
    body = (
        [art, legend, sub, index, title, rect("Tick", copy_x, 596, 78, 5, coral)]
        if variant
        else [title, index, sub, rect("Mark", copy_x, 463, 126, 5, coral), art, legend]
    )
    root = frame(
        "Waveform",
        0,
        0,
        1440,
        900,
        [
            label("Brand", 66, 48, 26, "STUDIO     /     24", ink, True),
            label("Series", 1100, 53, 19, "VISUAL RESEARCH    001", muted),
            rect("TopRule", 66, 110, 1308, 1, "#506269"),
            *body,
            rect("BottomRule", 66, 795, 1308, 1, "#506269"),
            label("Foot", 66, 825, 20, "声学档案      /      FREQUENCY", muted),
            label("Number", 1260, 825, 20, "02   /   02" if variant else "01   /   02", ink),
        ],
    )
    root.update(fill="#10171D", name="Signal Atlas")
    return dict(
        version="2.28", children=[dict(type="page", id="Sound", name="Signal", children=[root])]
    )


def example(directory):
    target = safe(Path(directory).absolute())
    target.mkdir(exist_ok=False)
    for variant in range(2):
        signal(target / f"signal-{variant}.png", variant)
        with (target / f"poster-{variant}.pen").open("x", encoding="utf8") as f:
            json.dump(poster(variant), f, ensure_ascii=False, indent=2)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(example(parser.parse_args().directory))
