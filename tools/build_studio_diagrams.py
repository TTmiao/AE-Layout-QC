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
    title = tr("改版保留动效，静态修改回到 Pen", "Revise the layout. Keep the motion.")
    desc = tr(
        "从左上顺时针阅读。先核对节点，再同步并复核动效。将 AE 静态修改合并到 Pen 副本，冲突时保留双方文件。",
        "Read clockwise. Match IDs, sync and review motion. Return static edits to a Pen copy. A conflict preserves both files.",
    )
    s = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="868" viewBox="0 0 1280 868" '
        f'role="img" aria-labelledby="{name}-title {name}-desc" lang="{lang}">',
        f'<title id="{name}-title">{escape(title)}</title>',
        f'<desc id="{name}-desc">{escape(desc)}</desc>',
        f'<defs><pattern id="{name}-grid" width="32" height="32" patternUnits="userSpaceOnUse">',
        path("M0 32V0H32", "#202225", 1),
        "</pattern></defs>",
        rect(0, 0, 1280, 868, PAPER),
        rect(0, 0, 1280, 868, f"url(#{name}-grid)"),
        rect(24, 24, 1232, 820, "none", RULE),
        text(68, 72, "PEN     /     AFTER EFFECTS", 17, ACCENT, 600, mono=True, space=2),
        text(1212, 72, "AE LAYOUT QC    /    STUDIO", 17, SUB, 400, "end", True),
        text(68, 126, title, 38, INK, 700),
        text(1212, 123, "FIG. 06    /    ROUND TRIP", 17, SUB, 400, "end", True),
        path("M68 157H1212 M68 770H1212", RULE),
    ]
    for px in (24, 1256):
        for py in (24, 844):
            s.append(path(f"M{px - 6} {py}h12M{px} {py - 6}v12", SUB, 1))
    rows = [
        (
            "01   PEN",
            tr("保存设计稿", "Save the design"),
            tr("选画板，查看新增与改动", "Select a board and review edits"),
        ),
        (
            "02   ID",
            tr("核对图层关系", "Match layers"),
            tr("同 ID 保留，重画后手动重连", "Keep IDs or reconnect redraws"),
        ),
        (
            "03   AE",
            tr("同步并复检", "Sync and reopen"),
            tr("验图层、关键帧与第 3 秒画面", "Verify keys, layers and pixels"),
        ),
        (
            "04   AE",
            tr("校对和修改", "Review in AE"),
            tr("拖动对照，改字后保存工程", "Wipe, edit type and save"),
        ),
        (
            "05   DIFF",
            tr("核对两端改动", "Compare edits"),
            tr("逐字段对照上次同步的快照", "Check fields against the snapshot"),
        ),
        (
            "06   PEN",
            tr("回传到独立副本", "Return a copy"),
            tr("保留原稿，以副本原名再同步", "Sync the copy under its new name"),
        ),
    ]
    for i, (top, head, body) in enumerate(rows):
        x = 68 + (i if i < 3 else 5 - i) * 400
        y = 188 if i < 3 else 510
        s.extend(
            [
                rect(x, y, 344, 228, PANEL, RULE, 8),
                text(x + 22, y + 33, top, 17, ACCENT, 600, mono=True, space=1),
                text(x + 22, y + 166, head, 25, INK, 600),
                text(x + 22, y + 200, body, 18, SUB),
            ]
        )
    for x in (422, 822):
        s.extend(
            [
                path(f"M{x} 302h35m-9-7 9 7-9 7", ACCENT, 2),
                path(f"M{x + 35} 624h-35m9-7-9 7 9 7", ACCENT, 2),
            ]
        )
    s.extend(
        [
            path("M1040 426v73m-7-10 7 10 7-10", ACCENT, 2),
            path("M68 624H46V302h14", SUB, 1.4, attrs='stroke-dasharray="5 6"'),
            path("M53 296l7 6-7 6", SUB, 1.6),
            path("M92 463h23 M103.5 452v22", ACCENT, 2),
            text(133, 470, tr("字段冲突", "CONFLICT"), 18, ACCENT, 700),
            text(
                273,
                470,
                tr(
                    "暂停回传，检查冲突字段。原稿和 AE 工程都保留。",
                    "Pause the return. Resolve the field and keep both files.",
                ),
                18,
                SUB,
            ),
            rect(147, 238, 186, 82, PAPER, SUB, 4),
            path("M235 254h75m-75 12h41 M235 295h61m-61 9h41", SUB, 2),
            path("M235 277h27", ACCENT, 3),
        ]
    )
    for angle in range(0, 180, 15):
        stroke = ACCENT if angle < 90 else "#a8b9c5"
        s.append(
            f'<path d="M161 279a31 12 0 1 0 62 0a31 12 0 1 0 -62 0Z" fill="none" stroke="{stroke}" '
            f'stroke-width="1" transform="rotate({angle} 192 279)" />'
        )
    s.extend(
        [
            rect(503, 244, 98, 28, PAPER, RULE, 4),
            rect(679, 244, 98, 28, "#30221C", ACCENT, 4),
            rect(503, 288, 98, 28, PAPER, RULE, 4),
            rect(679, 288, 98, 28, PAPER, SUB, 4),
            text(552, 264, "Title", 16, INK, 400, "middle", True),
            text(728, 264, "TitleNew", 16, INK, 400, "middle", True),
            text(552, 308, "Value", 16, INK, 400, "middle", True),
            text(728, 308, "Counter", 16, INK, 400, "middle", True),
            path("M608 258h62m-7-5 7 5-7 5", ACCENT, 1.6),
            path("M608 302h62", SUB, 1.6, attrs='stroke-dasharray="4 6"'),
            path("M663 297l7 5-7 5", SUB, 1.6),
            path("M932 245v70h216 M932 280h216 M1036 245v70", RULE, 1),
            path("M945 303h62 M1035 253h99", SUB, 1),
            path("M945 303C1007 303 1035 253 1134 253", ACCENT, 2.7),
            path("M945 296l7 7-7 7-7-7Z M1134 246l7 7-7 7-7-7Z", ACCENT, 1, ACCENT),
            path("M1039 239v81 M1034 239h10l-5 8Z", INK, 1.3),
            rect(945, 560, 190, 82, PAPER, SUB, 4),
            rect(1040, 562, 93, 78, "#2c211c"),
            path("M961 578h61m-61 15h32m-32 16h51M1055 578h62m-62 15h35m-35 16h54", SUB, 2),
            rect(1086, 600, 25, 20, "#804629", ACCENT, 1),
            path("M1040 553V649", INK, 2),
            path("M1027 594l-6 7 6 7m26-14 6 7-6 7", ACCENT, 1.7),
            rect(507, 560, 84, 30, PAPER, SUB, 4),
            rect(507, 611, 84, 30, PAPER, SUB, 4),
            rect(687, 585, 86, 31, "#30221C", ACCENT, 4),
            text(549, 581, "PEN", 16, INK, 500, "middle", True),
            text(549, 632, "AE", 16, INK, 500, "middle", True),
            text(730, 606, "COPY", 16, INK, 500, "middle", True),
            path("M592 575H612L638 600 M592 626H612L638 600", SUB, 1.6),
            path("M638 600H679m-7-5 7 5-7 5", ACCENT, 1.6),
            path("M639 593l7 7-7 7-7-7Z", ACCENT, 1, ACCENT),
            rect(155, 561, 139, 67, PAPER, RULE, 4),
            rect(173, 575, 139, 67, "#252326", SUB, 4),
            path("M193 591h39 M193 615h97m-97 10h63", SUB, 2),
            path("M271 593l6 6 12-14", ACCENT, 2.5),
            text(
                68,
                813,
                tr(
                    "留在 AE    /    关键帧、效果、自建层",
                    "STAY IN AE    /    Keys, effects, custom layers",
                ),
                18,
                SUB,
            ),
            text(
                1212,
                813,
                tr(
                    "回到 Pen    /    文字、实色和支持的静态位置",
                    "TO PEN    /    Text, solid colors, static offsets",
                ),
                18,
                INK,
                500,
                "end",
            ),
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
svg {{display:block;width:100%;min-width:920px;height:auto}}
figure:focus-visible {{outline:2px solid {ACCENT};outline-offset:-2px}}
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
