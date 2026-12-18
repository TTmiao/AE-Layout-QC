"""Two editable, non-client telemetry boards for exercising the appearance pipeline."""

import argparse
import json
from math import cos, sin
from pathlib import Path

from pen_studio_demo import signal
from pen_sync import safe


def lab(second=False):
    paper = "#F0F8F7"
    muted = "#A2B9C9"
    fresh = "#73E5CC"
    orange = "#FF925C"

    def frame(key, x, y, w, h, children, **style):
        return dict(
            type="frame",
            id=key,
            name=key,
            x=x,
            y=y,
            width=w,
            height=h,
            children=children,
            layout="none",
            **style,
        )

    def rect(key, x, y, w, h, fill, **style):
        return dict(type="rectangle", id=key, x=x, y=y, width=w, height=h, fill=fill, **style)

    def label(key, x, y, value, size, fill=paper, bold=False, western=False):
        return dict(
            type="text",
            id=key,
            name=value,
            content=value,
            x=x,
            y=y,
            fontFamily="Arial" if western else "Microsoft YaHei",
            fontWeight="bold" if bold else "400",
            fontSize=size,
            fill=fill,
        )

    def gradient(*colors):
        return dict(
            type="gradient",
            gradientType="linear",
            rotation=180,
            colors=[dict(color=c, position=i / (len(colors) - 1)) for i, c in enumerate(colors)],
        )

    def stroke(key, data, w, h, tone, width=2, **style):
        return dict(
            type="path",
            id=key,
            x=0,
            y=0,
            width=w,
            height=h,
            geometry=data,
            viewBox=[0, 0, w, h],
            stroke=tone,
            strokeWidth=width,
            strokeAlignment="center",
            strokeLinecap="round",
            strokeLinejoin="round",
            **style,
        )

    # A local component. The two instances override both content and accent colour.
    meter = frame(
        "Meter",
        -460,
        100,
        425,
        100,
        [
            rect("Pipe", 0, 5, 5, 75, fresh, cornerRadius=2),
            label("Band", 24, 1, "低频", 20, muted),
            label("Read", 22, 30, "42.3", 46, paper, True, True),
            label("Unit", 136, 51, "dB", 18, muted, False, True),
        ],
        reusable=True,
    )

    def reading(key, x, band, value, fill):
        return dict(
            type="ref",
            ref="Meter",
            id=key,
            x=x,
            y=749,
            name=band,
            descendants={"Band": {"content": band}, "Pipe": {"fill": fill}, "Read": {"content": value}},
        )

    w, h = 1304, 392
    grid = (
        " ".join(f"M {x} 0 V {h}" for x in range(8, w, 108))
        + " "
        + " ".join(f"M 0 {y} H {w}" for y in range(38, h, 65))
    )

    def wave(layer, offset=0):
        coords = []
        for j in range(91):
            x = -57 + j * 16
            u = x / 92 + int(second) * 0.55 + offset
            y = (
                191
                + layer * 26
                + 54 * sin(u * 1.9)
                + 29 * cos(4.5 * u + 0.6)
                + 13 * sin(12 * u)
                - 93 * cos(0.49 * u + 1.7)
            )
            coords.append(f"{x} {y:.2f}")
        return "M" + " L".join(coords)

    line = wave(0)
    area = dict(
        type="path",
        id="Volume",
        x=0,
        y=0,
        width=w,
        height=h,
        viewBox=[0, 0, w, h],
        geometry=line + f" L1383 {h} L-57 {h} Z",
        fill=gradient("#5AEECD66", "#59CABC26", "#55BFE600"),
    )
    chart = frame(
        "Graph",
        68,
        268,
        w,
        h,
        [
            stroke("Lines", grid, w, h, "#A9DDE326", 1),
            area,
            stroke("Reference", wave(1, 0.62), w, h, orange, 3),
            stroke("Trace", line, w, h, fresh, 4),
        ],
        clip=True,
        cornerRadius=16,
        fill="#071A2A",
    )
    lens = frame(
        "Lens",
        935 if second else 984,
        235,
        362,
        333,
        [
            label("Module", 30, 22, "采样窗口", 24, paper, True),
            label("ModuleID", 269, 30, "A / 02" if second else "A / 01", 16, fresh, False, True),
            rect("Rule", 30, 73, 302, 1, "#D6F8FF54"),
            rect(
                "Signal",
                30,
                98,
                110,
                98,
                dict(type="image", url=f"signal-{int(second)}.png", mode="cover"),
                cornerRadius=12,
            ),
            label("Active", 162, 103, "当前频率", 17, muted),
            label("Value", 159, 133, "8.64" if second else "6.40", 43, paper, True, True),
            label("MHz", 259, 155, "MHz", 16, fresh, False, True),
            rect("Rule2", 30, 224, 302, 1, "#D6F8FF54"),
            label("Take", 30, 253, "12 800 samples", 23, paper, True, True),
            label("Mode", 30, 289, "HANN    /    FFT    4096", 15, muted, False, True),
        ],
        fill="#153549AD",
        stroke="#AFF0F66B",
        strokeWidth=1,
        cornerRadius=26,
        effect=[
            dict(type="background_blur", radius=23),
            dict(type="shadow", shadowType="outer", color="#00061677", offset=dict(x=0, y=12), blur=28),
        ],
    )
    mark = frame(
        "Brand", 69, 54, 46, 32, [stroke("Scope", "M2 17h8l5 -13 8 24 6 -16 4 5h10", 46, 32, fresh, 3)]
    )
    board = frame(
        "Spectrum",
        0,
        0,
        1440,
        900,
        [
            mark,
            label("Edition", 132, 58, "SIGNAL   /   OBSERVATORY", 21, paper, True, True),
            label(
                "Sequence",
                1154,
                60,
                "02   —   FREQUENCY" if second else "01   —   FREQUENCY",
                19,
                muted,
                False,
                True,
            ),
            label("Headline", 64, 116, "频谱观测  ·  复测" if second else "频谱观测", 62, paper, True),
            label(
                "Capture",
                70,
                209,
                "连续采样    /    12 秒窗口" if second else "连续采样    /    10 秒窗口",
                20,
                muted,
            ),
            chart,
            lens,
            label("T0", 68, 675, "0 s", 17, muted, False, True),
            label("T1", 690, 675, "6 s" if second else "5 s", 17, muted, False, True),
            label("T2", 1330, 675, "12 s" if second else "10 s", 17, muted, False, True),
            reading("Band01", 70, "低频通道", "43.1" if second else "42.3", fresh),
            reading("Band02", 508, "高频通道", "35.8" if second else "37.5", orange),
            label("Footer", 1051, 789, "SYNTHETIC DATA    /    LAB 05", 18, muted, False, True),
            *(
                [rect("Live", 1019, 795, 11, 11, fresh, cornerRadius=5)]
                if second
                else [rect("Pulse", 1019, 795, 11, 11, orange, cornerRadius=5)]
            ),
        ],
        fill=gradient("#112C41", "#060F1E"),
        clip=True,
    )
    board["name"] = "Spectrum Lab"
    return dict(
        version="2.28", children=[dict(type="page", id="Lab", name="Lab", children=[meter, board])]
    )


def example(directory):
    root = safe(Path(directory).absolute())
    root.mkdir(exist_ok=False)
    for v in range(2):
        signal(root / f"signal-{v}.png", v)
        with (root / f"spectrum-{v}.pen").open("x", encoding="utf8") as f:
            json.dump(lab(bool(v)), f, ensure_ascii=False, indent=2)
    return root


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(example(parser.parse_args().directory))
