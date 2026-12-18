"""Original motion-transfer exercise. Local vectors and live type, no linked artwork."""

import argparse
import json
from math import cos, pi, sin
from pathlib import Path

from pen_sync import safe

WHITE = "#FBF9F1"
ORANGE = "#FF8748"
MUTED = "#B2BCC7"


def text(key, content, x, y, size, tone=WHITE, bold=False, **extra):
    return dict(
        type="text",
        id=key,
        name=key,
        content=content,
        x=x,
        y=y,
        fontSize=size,
        fontFamily="Microsoft YaHei" if not content.isascii() else "Arial",
        fontWeight="bold" if bold else "400",
        fill=tone,
        **extra,
    )


def frame(key, x, y, width, height, children, **extra):
    return dict(
        type="frame",
        id=key,
        name=key,
        x=x,
        y=y,
        width=width,
        height=height,
        children=children,
        layout="none",
        **extra,
    )


def rule(key, x, y, length, height=1, color="#DAE5F447", **extra):
    return dict(type="rectangle", id=key, x=x, y=y, width=length, height=height, fill=color, **extra)


def lines(key, d, w, h, color, weight):
    return dict(
        type="path",
        id=key,
        x=0,
        y=0,
        width=w,
        height=h,
        viewBox=[0, 0, w, h],
        geometry=d,
        stroke=color,
        strokeWidth=weight,
        strokeAlignment="center",
        strokeLinecap="round",
        strokeLinejoin="round",
    )


def axis():
    parts = []
    for i in range(144):
        a = i * pi / 72
        end = 315 if i % 12 else 301
        parts.append(
            f"M{348 + 322 * cos(a):.2f} {348 + 322 * sin(a):.2f}L{348 + end * cos(a):.2f} {348 + end * sin(a):.2f}"
        )
    return lines("Degree", " ".join(parts), 696, 696, "#D0DBEA9C", 1.3)


def ribbon(key, index, second):
    """A family of projected loops drawn with cubic Beziers."""
    angle = pi * index / 36 + (0.23 if second else -0.16)

    def point(x, y):
        x, y = x * (268 - 27 * cos(2 * angle)), y * (118 + 48 * sin(3 * angle))
        return (
            f"{348 + x * cos(angle) - y * sin(angle):.2f} {348 + y * cos(angle) + x * sin(angle):.2f}"
        )

    k = 0.55228475
    curve = (
        f"M{point(1, 0)} C{point(1, k)} {point(k, 1)} {point(0, 1)} "
        f"C{point(-k, 1)} {point(-1, k)} {point(-1, 0)} "
        f"C{point(-1, -k)} {point(-k, -1)} {point(0, -1)} "
        f"C{point(k, -1)} {point(1, -k)} {point(1, 0)} Z"
    )
    tone = ("#FFDAB888" if index % 6 == 0 else "#FF884997") if index < 22 else "#B5CBDE77"
    return lines(key, curve, 696, 696, tone, 2.4 if index % 6 == 0 else 1.35)


def gradient(a, b):
    return dict(
        type="gradient",
        gradientType="linear",
        rotation=140,
        colors=[dict(color=a, position=0), dict(color=b, position=1)],
    )


def design(second=False):
    # Same ID moving into a new parent. A redraw uses a new ID on purpose.
    title = text(
        "TitleNew" if second else "Title",
        "轨道形态" if second else "轨道图谱",
        0 if second else 72,
        45 if second else 237,
        96 if second else 106,
        WHITE,
        True,
    )
    title["name"] = "主标题"
    meta = text(
        "Kicker",
        "FIELD STUDY    /    02" if second else "FIELD STUDY    /    01",
        7 if second else 79,
        0 if second else 192,
        19,
        ORANGE,
        True,
        letterSpacing=2,
    )
    sub = text(
        "Caption",
        "交叠轨迹的空间投影" if second else "一条曲线的三十六种投影",
        4 if second else 76,
        203 if second else 402,
        29,
        MUTED,
    )
    copy = [frame("Typeset", 779, 181, 565, 287, [meta, title, sub])] if second else [meta, title, sub]
    head = frame(
        "Brand",
        76,
        60,
        545,
        48,
        [
            lines("Mark", "M4 34L22 4M15 34L33 4M26 34L44 4", 48, 40, ORANGE, 4),
            text("Lab", "ORBIT   /   STUDIO", 64, 3, 23, WHITE, True, letterSpacing=2),
        ],
    )
    art = frame(
        "Plot",
        46 if second else 656,
        101,
        696,
        696,
        [
            axis(),
            *[ribbon("Orbit" + str(i), i, second) for i in range(36)],
            dict(
                type="ellipse",
                id="Sun",
                x=318,
                y=318,
                width=60,
                height=60,
                fill=gradient("#FFFFEC", "#FFA05B"),
            ),
            rule("Node", 348, 17, 14, 14, ORANGE, rotation=-45),
            text("Angle", "45", 551, 107, 14, WHITE, True, rotation=45),
            text("Dot", "+", 340, 326, 28, "#56240D", True),
        ],
    )
    stats = [
        rule("Rail", 0, 0, 492),
        rule("Accent", 0, 0, 76, 3, ORANGE),
        text("Label", "轨道数", 0, 29, 19, MUTED),
        text("Value", "36", 0, 62, 87, WHITE, True),
        text("Unit", "组", 114, 120, 20, MUTED),
    ]
    if second:
        stats.extend(
            [
                text("LabelB", "偏转角", 234, 29, 19, MUTED),
                text("Counter", "13.2", 234, 62, 87, WHITE, True),
                text("DegreeUnit", "°", 404, 65, 48, ORANGE),
            ]
        )
    else:
        stats.append(text("Legend", "PARAMETRIC\nSTUDIES", 248, 81, 24, MUTED, True, lineHeight=1.25))
    info = frame("Data", 784 if second else 78, 514, 524, 192, stats, clip=True, cornerRadius=3)
    foot = frame(
        "Foot",
        76,
        797,
        1288,
        66,
        [
            rule("BaseLine", 0, 0, 1288),
            text("Edition", "OBSERVATION    /    SERIES 06", 0, 27, 17, MUTED, True, letterSpacing=1.2),
            text("Page", "02   /   02" if second else "01   /   02", 1200, 26, 20, WHITE, True),
        ],
    )
    page = frame(
        "Orbit",
        0,
        0,
        1440,
        900,
        [
            head,
            text("Index", "AE LAYOUT QC      /      06", 1104, 67, 18, MUTED, True, letterSpacing=1.1),
            art,
            *copy,
            info,
            foot,
        ],
        fill=gradient("#171E2B", "#070A10"),
        clip=True,
    )
    page["name"] = "Orbit Studio"
    return dict(version="2.28", children=[dict(type="page", id="Sheet", name="Sheet", children=[page])])


def example(directory, stress=False):
    root = safe(Path(directory).absolute())
    root.mkdir(exist_ok=False)
    for index in (0, 1):
        with (root / f"orbit-{index}.pen").open("x", encoding="utf-8") as file:
            json.dump(design(bool(index)), file, indent=2, ensure_ascii=False)
    exercise = Path(__file__).with_name("pen_orbit_motion.jsxinc").read_text(encoding="utf-8")
    with (root / "OrbitMotion.jsx").open("x", encoding="utf-8-sig") as file:
        file.write(exercise.replace("__STRESS__", "true" if stress else "false"))
    return root


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument(
        "--stress", action="store_true", help="Use hold, roving and mixed ease keyframes"
    )
    args = parser.parse_args()
    print(example(args.directory, args.stress))
