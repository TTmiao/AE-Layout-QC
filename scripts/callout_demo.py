"""Build two original, editable optical-instrument diagrams for the callout exercise."""
import argparse
import json
from pathlib import Path

from pen_sync import safe


def diagram(second=False):
    def frame(key, x, y, w, h, children, **opts):
        return dict(type="frame", id=key, name=key, x=x, y=y, width=w, height=h,
                    layout="none", children=children, **opts)

    def rect(key, x, y, w, h, color, radius=0):
        return dict(type="rectangle", id=key, name=key, x=x, y=y, width=w, height=h,
                    fill=color, cornerRadius=radius)

    def disc(key, x, y, r, color, name=None):
        return dict(type="ellipse", id=key, name=name or key, x=x-r, y=y-r,
                    width=r*2, height=r*2, fill=color)

    def gradient(top, bottom):
        return dict(type="gradient", gradientType="linear", rotation=180,
                    colors=[dict(color=top, position=0), dict(color=bottom, position=1)])

    def text(key, x, y, size, s, color, role="label"):
        return dict(type="text", id=key, name=role+" / "+key, content=s, x=x, y=y,
                    fontFamily="Microsoft YaHei", fontWeight="700" if role=="title" else "400",
                    fontSize=size, textGrowth="auto", lineHeight=1.25, fill=color)

    ink, gold, frost, muted = "#F0F8FA", "#FFAF70", "#86DDE4", "#8CAEBF"
    alloy = gradient("#91B8CC", "#31546F")
    dark = gradient("#203A53", "#0E1D32")
    lens = gradient("#50CED7", "#113452")
    module = [
        rect("Shade", 11, 41, 420, 636, "#071321", 46),
        rect("Shell", 0, 24, 420, 630, alloy, 40),
        rect("Face", 6, 28, 408, 617, dark, 38),
        rect("Cap", 83, 0, 254, 58, alloy, 16),
        rect("CapEdge", 86, 35, 248, 17, "#2E516D", 6),
        *[rect("Vent"+str(i), 106+i*22, 8, 10, 26, "#173046", 4) for i in range(10)],
        rect("Module", 36, 77, 348, 372, "#081725", 32),
        rect("Rim", 43, 84, 334, 358, alloy, 27),
        rect("Inner", 49, 90, 322, 346, "#152C42", 25),
        disc("Barrel", 210, 257, 148, "#081929"),
        disc("Ring", 210, 257, 139, alloy),
        disc("BarrelInside", 210, 257, 125, "#0B1C2A"),
        disc("FocusWheel", 210, 257, 112, "#305E74"),
        disc("Aperture", 210, 257, 106, dark),
        disc("Film", 210, 257, 88, lens),
        disc("Crystal", 210, 257, 79, "#0A2E42"),
        disc("Glass", 210, 257, 71, gradient("#0B2035", "#32637C")),
        disc("Lens", 210, 257, 51, "#071A2B", "光学镜组"),
        disc("Flare", 188, 229, 15, "#9AE8EE"),
        disc("Reflection", 219, 280, 6, "#497F92"),
        rect("Bus", 36, 473, 348, 125, "#0A1828", 18),
        rect("Port", 64, 496, 151, 77, alloy, 12),
        rect("Channel", 70, 501, 139, 65, "#091725", 8),
        *[rect("Contact"+str(i), 84+i*17, 517, 8, 31, gold, 2) for i in range(7)],
        disc("Coupler", 321, 534, 46, alloy),
        disc("Socket", 321, 534, 37, "#0B1926"),
        disc("Power", 321, 534, 25, gold, "供电接口"),
        disc("Pin", 321, 534, 9, "#80441D"),
        disc("Pilot", 356, 108, 9, frost, "状态指示灯"),
        *[disc("Bolt"+str(i), x, y, 6, muted) for i, (x,y) in
          enumerate([(26,61), (394,61), (26,613), (394,613)])],
        rect("Seal", 119, 623, 182, 4, "#487087", 2),
    ]
    for part in module:
        if part["id"] == "Channel":
            part["name"] = "数据接口"
    board = [
        rect("Top", 95, 109, 70, 4, gold),
        rect("Guide", 186, 110, 1650, 1, "#355067"),
        text("Index", 98, 160, 24, "AURORA    /    OPTICS LAB", gold),
        text("Headline", 90, 313, 88, "光谱观测仪", ink, "title"),
        text("Subhead", 96, 448, 33, "模块结构与数据接口" if second else "光学与供电模块", muted, "body"),
        text("Reading", 96, 614, 47, "AX–04" if second else "AX–03", frost, "product"),
        text("Caption", 98, 690, 23, "IMAGING SPECTROMETER", muted),
        rect("Bottom", 94, 932, 1740, 1, "#355067"),
        text("Foot", 96, 957, 20, "仪器示意图     /     CONCEPT STUDY", muted),
        frame("Instrument", 1055 if second else 1010, 198, 431, 678, module),
    ]
    if second:
        board.insert(1, rect("Revision", 1770, 95, 65, 6, frost))
    return dict(version="2.28", children=[
        frame("Studio", 0, 0, 1920, 1080, board, fill=gradient("#122A40", "#061220"))
    ])


def example(directory):
    root = safe(Path(directory).absolute())
    root.mkdir(exist_ok=False)
    for n in range(2):
        with (root / f"instrument-{n+1}.pen").open("x", encoding="utf-8") as stream:
            json.dump(diagram(bool(n)), stream, ensure_ascii=False, indent=2)
    return root


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(example(parser.parse_args().directory))
