"""Generate the bilingual Pen bridge figure. Run with --check to verify without writing."""
import argparse
from html import escape

from build_diagrams import ACCENT, INK, PANEL, PAPER, ROOT, RULE, SANS, SUB, path, rect, text


def diagram(lang):
    cn = lang == "zh-CN"

    def tr(left, right):
        return left if cn else right

    name = "pen-bridge-" + lang.lower()
    title = tr("Pen → AE　/　改稿后保留动效", "Pen → AE  /  Preserve motion across revisions")
    desc = tr("按实际字形判断是否换行，按节点 ID 更新图层，重开工程复检排版与动效。",
              "Measure the ink before wrapping, update layers by node ID, then reopen to verify layout and motion.")
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="1000" viewBox="0 0 1280 1000" '
         f'role="img" aria-labelledby="{name}-title {name}-desc" lang="{lang}" style="min-width:1280px">',
         f'<title id="{name}-title">{escape(title)}</title>',
         f'<desc id="{name}-desc">{escape(desc)}</desc>',
         '<defs>', f'<pattern id="{name}-grid" width="32" height="32" patternUnits="userSpaceOnUse">',
         path("M0 32 V0 H32", "#202225", 1), '</pattern>',
         f'<marker id="{name}-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
         f'markerHeight="7" orient="auto"><path d="M0 0 L10 5 L0 10 Z" fill="{SUB}"/></marker>',
         '</defs>', rect(0, 0, 1280, 1000, PAPER), rect(0, 0, 1280, 1000, f'url(#{name}-grid)'),
         rect(24, 24, 1232, 952, "none", RULE, sw=1), path("M24 88 H1256 M24 920 H1256", RULE, 1),
         text(56, 63, "FIG. 03", 19, SUB, 500, mono=True, space=1),
         text(192, 65, title, 28, INK, 600),
         text(1224, 62, "AE LAYOUT QC", 18, SUB, 500, "end", True, 2)]
    for x in (24, 1256):
        for y in (24, 976):
            s.append(path(f"M{x-7} {y} h14 M{x} {y-7} v14", "#a1a4a7", 1))

    def center(x, y, label, size=18, color=SUB, weight=400):
        return text(x, y, label, size, color, weight, "middle")

    def arrow(d, retry=False):
        attrs = f'marker-end="url(#{name}-arrow)"'
        if retry:
            attrs += ' stroke-dasharray="6 5"'
        s.append(path(d, SUB, 2, attrs=attrs))

    def node(x, y, head, detail, pill=False, w=320):
        s.extend([rect(x-w//2, y-48, w, 96, PANEL, "#83898f", 48 if pill else 6, 1.5),
                  center(x, y-4, head, 24 if cn else 22, INK, 600),
                  center(x, y+25, detail, 18 if cn else 17)])

    def decision(y, head, detail, focus=False):
        hue = ACCENT if focus else INK
        s.extend([path(f"M660 {y-96} l180 96 -180 96 -180 -96 Z", ACCENT if focus else "#969ca2",
                       1.8, "#38261d" if focus else PANEL),
                  center(660, y-4, head, 23, hue, 600), center(660, y+25, detail, 17, hue if focus else SUB)])
        for x, label in [(446, tr("否", "NO")), (874, tr("是", "YES"))]:
            s.extend([rect(x-24, y-36, 48, 28, PAPER),
                      text(x, y-16, label, 17, SUB, 600, "middle", not cn, 0.5)])

    # Only the paths with arrows represent control flow. The left route retries the full check.
    arrow("M412 176 H480")
    arrow("M660 224 V280")
    for y in (376, 804):
        arrow(f"M480 {y} H412")
        arrow(f"M840 {y} H908")
    s.extend([path("M252 424 V492 Q252 500 260 500 H660", SUB, 2),
              path("M1068 424 V492 Q1068 500 1060 500 H660", SUB, 2),
              '<circle cx="660" cy="500" r="5" fill="' + SUB + '"/>'])
    arrow("M660 500 V536")
    arrow("M660 672 V708")
    arrow("M92 804 H64 Q56 804 56 796 V184 Q56 176 64 176 H92", retry=True)

    node(252, 176, tr("保存 Pen 画板", "Save the Pen board"),
         tr("保留节点 ID 和层级", "Keep node IDs and hierarchy"), pill=True)
    node(660, 176, tr("用 Pen MCP 采集快照", "Capture via Pen MCP"),
         tr("记录实际边界和 1× 参考图", "Resolved bounds and a 1× render"), w=360)

    # Dimension marks link the width check to the formula below.
    s.extend([path("M928 136 H1208 M928 128 V144 M1208 128 V144", SUB, 1.4),
              rect(1004, 120, 128, 28, PAPER),
              text(1068, 142, "INK WIDTH", 16, SUB, 500, "middle", True, 1.4),
              center(1068, 180, tr("保留指定断行", "Keep intentional breaks"), 20, INK, 600),
              center(1068, 210, tr("其余按原样式试排，缺测时暂停", "Pause if ink width is unknown"), 18)])

    decision(376, tr("单行能放下吗？", "Fits on one line?"),
             tr("按字形边界判断", "Use the same style"), True)
    node(252, 376, tr("保留必要换行", "Keep the wrap"),
         tr("按语义断行，保留完整型号和单位", "Keep model codes and units intact"))
    node(1068, 376, tr("合并为单行", "Join the lines"),
         tr("保持字号，重新垂直居中", "Keep size and center vertically"))

    # Separate static layout from keyed animation in the layer hierarchy.
    s.extend([rect(436, 536, 448, 136, PANEL, "#83898f", 6, 1.5),
              center(660, 572, tr("按节点 ID 对应 AE 图层", "Match AE layers by node ID"), 23, INK, 600),
              path("M460 588 H860", RULE, 1)])
    for y, label, detail in [
        (619, tr("导入", "IMPORT"), tr("创建原生文字、形状和图片层", "Native text, shapes and images")),
        (649, tr("改版", "REVISE"), tr("在原层上更新文案和位置", "Edit copy and position in place")),
    ]:
        s.extend([text(460, y, label, 17, INK, 600, mono=not cn, space=1),
                  text(546, y, detail, 18, SUB)])
    s.extend([path("M108 572 H120 M114 566 V608 Q114 616 122 616 H138", SUB, 1.6),
              text(132, 578, tr("父层  ·  定位", "Parent  /  layout"), 18, INK, 600),
              text(152, 622, tr("子层  ·  动效", "Child  /  motion"), 18, SUB),
              rect(304, 565, 88, 14, "#676d74", radius=2), path("M304 616 H392", SUB, 1.5)])
    for x in (316, 380):
        s.append(path(f"M{x} 609 l7 7 -7 7 -7 -7 Z", INK, 1, INK))
    s.extend([path("M936 552 H924 V648 H936 M1200 552 H1212 V648 H1200", "#80868c", 1.5),
              center(1068, 590, tr("结构有冲突", "Structure conflict"), 20, INK, 600),
              center(1068, 620, tr("停止同步，保留原图层", "Stop and keep existing layers"), 18)])

    decision(804, tr("重开后符合预期？", "Pass on reopen?"), tr("排版、画面、动效", "Layout and motion"))
    node(252, 804, tr("修正后重新采集", "Fix and recapture"),
         tr("逐项核对字形、渲染帧与关键帧", "Check ink, renders and keyframes"))
    node(1068, 804, tr("交付验证版本", "Deliver the revision"),
         tr("附上工程、参考图与核查结果", "Include the project and report"), pill=True)
    s.extend([text(56, 956, tr("单行判据", "FIT RULE"), 17, INK, 600, mono=not cn, space=1),
              text(196, 956, tr("字形最右端 ≤ 行框右边界 − 预留右边距", "Rightmost ink ≤ right edge of row − right padding"), 19, SUB),
              text(1224, 956, "PEN  /  AE", 17, SUB, 500, "end", True, 1), "</svg>"])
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
