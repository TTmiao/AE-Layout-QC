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
    title = tr("复杂外观 · 拆开组件，保留可编辑图层", "Materials  /  Keep the layers editable")
    desc = tr(
        "在已保存的快照中展开组件，把基础路径和效果交给 AE，只为复杂的单个填充输出透明图。",
        "Expand component overrides from a snapshot. Keep paths, clips and type native. Export individual complex fills only.",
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
        text(1216, 79, "AE LAYOUT QC    ·    0.5.0", 17, SUB, 400, "end", True),
        text(64, 137, title, 38, INK, 700),
        path("M64 174H1216", RULE),
    ]
    rows = [
        ("01", tr("展开组件", "Resolve instances"), tr("读取实测坐标和覆盖文字", "Read bounds and overrides")),
        (
            "02",
            tr("分离外观", "Split the artwork"),
            tr("只为复杂填充输出透明图", "Isolate complex paints"),
        ),
        (
            "03",
            tr("重建 AE 图层", "Build in AE"),
            tr("曲线、文字、遮罩可编辑", "Edit paths, type and masks"),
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
            rect(133, 264, 212, 92, PAPER, SUB, 5),
            rect(151, 283, 79, 53, PANEL, RULE, 3),
            rect(247, 283, 79, 53, PANEL, RULE, 3),
            path("M161 299h32m-32 9h51m-51 9h39M257 299h49m-49 9h31m-31 9h52", SUB, 2),
            path("M185 277l6-6 6 6-6 6Z M280 277l6-6 6 6-6 6Z", ACCENT, 1, ACCENT),
            rect(532, 313, 217, 45, PAPER, SUB, 3),
            path("M534 350L570 332 600 343 645 324 687 340 747 318V356H534Z", ACCENT, 1, "#432B21"),
            rect(532, 258, 217, 43, "#202326", RULE, 3),
            text(640, 285, "Aa    /    12.80 MHz", 17, INK, 600, "middle", True),
            path("M938 260v96h206 M938 308h206 M1040 260v96", RULE, 1.5),
            path("M948 333L982 303 1011 317 1047 278 1096 330 1134 281", ACCENT, 3),
            rect(1034, 271, 92, 66, "#192328", SUB, 10),
            path("M1036 292l11-13 49 51 27-36", "#966246", 4),
            text(1080, 308, "6.40", 21, INK, 600, "middle", True),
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
                tr("定位冲突节点，再同步", "Fix the conflicting node"),
                19,
                SUB,
                400,
                "middle",
            ),
            rect(896, 575, 320, 112, "#29211D", ACCENT, 6),
            text(1056, 620, tr("切换到新版本", "Advance the version"), 22, INK, 600, "middle"),
            text(1056, 654, tr("对比毛玻璃和投影", "Review glass and shadows"), 19, SUB, 400, "middle"),
            path("M64 744H1216", RULE),
            text(
                64,
                785,
                tr(
                    "检查项    /    实例路径、遮罩边缘、动效曲线、局部图片与保存前后画面",
                    "CHECK    /    Instance paths, clip edges, animation, local art and reopened pixels",
                ),
                19,
                SUB,
            ),
            text(1216, 785, "FIG. 05", 17, ACCENT, 500, "end", True),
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
