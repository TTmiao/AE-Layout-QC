"""Reproduce the two self-contained studio diagrams without external resources."""

import argparse
from html import escape

from build_diagrams import (
    ACCENT,
    INK,
    PANEL,
    PAPER,
    ROOT,
    RULE,
    SANS,
    SUB,
    path,
    rect,
    text,
)


def diagram(lang):
    def tr(left, right):
        return left if lang == "zh-CN" else right

    name = "studio-" + lang.lower()
    title = tr("自由画板 · 改设计，保留入场动画", "Free canvas  /  Keep the entrance animation")
    desc = tr(
        "读取已保存的画板。按 ID 将静态定位与动画分开，另存并重开验证，通过后才切换版本。",
        "Read the saved board. Match layers by ID, separate layout and motion, then save and reopen before advancing the version.",
    )
    s = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="840" viewBox="0 0 1280 840" '
        f'role="img" aria-labelledby="{name}-title {name}-desc" lang="{lang}">',
        f'<title id="{name}-title">{escape(title)}</title>',
        f'<desc id="{name}-desc">{escape(desc)}</desc>',
        f'<defs><pattern id="{name}-grid" width="32" height="32" patternUnits="userSpaceOnUse">',
        path("M0 32V0H32", "#202225", 1),
        "</pattern></defs>",
        rect(0, 0, 1280, 840, PAPER),
        rect(0, 0, 1280, 840, f"url(#{name}-grid)"),
        rect(24, 24, 1232, 792, "none", RULE),
        text(64, 79, "PEN  /  AFTER EFFECTS", 17, ACCENT, 600, mono=True, space=2),
        text(1216, 79, "AE LAYOUT QC    ·    0.4.0", 17, SUB, 400, "end", True),
        text(64, 137, title, 38, INK, 700),
        path("M64 174H1216", RULE),
    ]
    rows = [
        ("01", tr("保存设计稿", "Save in Pen"), tr("读取局部坐标与层序", "Measure bounds and order")),
        (
            "02",
            tr("按节点 ID 更新", "Match by node ID"),
            tr("基准位置和动画分层", "Separate layout and motion"),
        ),
        (
            "03",
            tr("另存 AE 工程", "Save a new AEP"),
            tr("保留原图层与关键帧", "Reuse the animated layer"),
        ),
    ]
    for i, (number, head, body) in enumerate(rows):
        x = 64 + i * 400
        s.extend(
            [
                rect(x, 214, 352, 268, PANEL, RULE, 8),
                text(x + 26, 251, number, 18, ACCENT, 600, mono=True),
                text(x + 26, 408, head, 26, INK, 600),
                text(x + 26, 446, body, 20, SUB),
            ]
        )
        if i < 2:
            s.append(path(f"M{x + 360} 346h30m-9-7 9 7-9 7", SUB, 2))
    s.extend(
        [
            rect(144, 257, 192, 104, PAPER, SUB, 3),
            rect(158, 271, 38, 12, ACCENT),
            rect(158, 295, 70, 4, SUB),
            rect(158, 307, 54, 4, SUB),
            rect(245, 272, 77, 74, PANEL, RULE),
            path("M252 328l15-16 14 10 18-30 17 36Z", SUB, 1.5),
            rect(524, 258, 232, 41, PAPER, SUB, 4),
            rect(524, 321, 232, 41, "#32251F", ACCENT, 4),
            text(640, 285, "LAYOUT    X · Y", 18, SUB, 500, "middle", True),
            text(640, 348, "MOTION    0.80 s", 18, ACCENT, 500, "middle", True),
            path("M640 299v22", SUB, 1.5),
            path("M938 251v105h206", SUB, 1.5),
            path("M938 304h204M1040 254v102", RULE, 1),
            path("M946 346C993 346 977 264 1131 264", ACCENT, 3),
            path("M946 339l7 7-7 7-7-7Z M1131 257l7 7-7 7-7-7Z", ACCENT, 1, ACCENT),
            path("M1040 482v47H640v22m-7-8 7 8 7-8", SUB, 2),
            path("M640 560l152 71-152 71-152-71Z", ACCENT, 1.8, "#241E1B"),
            text(640, 627, tr("重开复检", "Reopen"), 23, INK, 600, "middle"),
            text(640, 655, tr("一致吗？", "Match?"), 19, SUB, 400, "middle"),
            path("M488 631H394m8-7-8 7 8 7", SUB, 2),
            path("M792 631H886m-8-7 8 7-8 7", ACCENT, 2),
            text(442, 612, tr("否", "NO"), 16, SUB, 600, "middle"),
            text(839, 612, tr("是", "YES"), 16, ACCENT, 600, "middle"),
            rect(64, 575, 320, 112, PANEL, RULE, 6),
            text(224, 620, tr("保留上次验收版", "Keep the last version"), 22, INK, 600, "middle"),
            text(
                224,
                654,
                tr("查冲突，修正后重试", "Resolve conflicts and retry"),
                19,
                SUB,
                400,
                "middle",
            ),
            rect(896, 575, 320, 112, "#29211D", ACCENT, 6),
            text(1056, 620, tr("切换到新版本", "Advance the version"), 22, INK, 600, "middle"),
            text(1056, 654, tr("再看一遍实际播放", "Review playback"), 19, SUB, 400, "middle"),
            path("M64 744H1216", RULE),
            text(
                64,
                785,
                tr(
                    "验证项    /    图层身份、关键帧时间、曲线、文字和渲染帧",
                    "VERIFY    /    Layer IDs, keyframe times, curves, text and rendered pixels",
                ),
                19,
                SUB,
            ),
            text(1216, 785, "FIG. 04", 17, ACCENT, 500, "end", True),
            "</svg>",
        ]
    )
    return name, title, "\n".join(s)


def build():
    for lang in ("zh-CN", "en"):
        name, title, svg = diagram(lang)
        html = f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} — AE Layout QC</title>
<style>
body {{margin:0;background:{PAPER};color:{INK};font-family:{SANS}}}
main {{max-width:1280px;margin:0 auto}}
figure {{margin:0;overflow-x:auto}}
svg {{display:block;width:100%;min-width:1280px;height:auto}}
h1 {{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}}
</style>
</head>
<body>
<main>
<h1>{escape(title)}</h1>
<figure tabindex="0">{svg}</figure>
</main>
</body>
</html>
"""
        yield name + ".html", html
        yield name + ".svg", svg + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare both editions without writing")
    args = parser.parse_args()
    for filename, content in build():
        dest = ROOT / filename
        if args.check:
            if not dest.is_file() or dest.read_text(encoding="utf-8") != content:
                raise SystemExit(f"Regenerate {filename}")
        else:
            with dest.open("w", encoding="utf-8", newline="\n") as stream:
                stream.write(content)
