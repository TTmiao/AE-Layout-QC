"""Regenerate both editions of the two figures with the Python standard library."""
from pathlib import Path
from html import escape
from math import sqrt
import argparse

PAPER, PANEL, INK, SUB, RULE, ACCENT = "#111214", "#1b1d20", "#f4f4f2", "#bdc1c5", "#45484c", "#ff9055"
SANS = "Arial, 'Microsoft YaHei', 'PingFang SC', 'Noto Sans CJK SC', sans-serif"
MONO = "Consolas, 'Liberation Mono', monospace"
ROOT = Path(__file__).resolve().parents[1] / "docs" / "diagrams"


def text(x, y, label, size=20, color=INK, weight=400, anchor="start", mono=False, space=0):
    family = MONO if mono else SANS
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="{family}" '
            f'font-size="{size}" font-weight="{weight}" letter-spacing="{space}" '
            f'fill="{color}">{escape(label)}</text>')


def path(d, stroke=SUB, width=1.3, fill="none", attrs=""):
    return (f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{width}" '
            f'stroke-linecap="round" stroke-linejoin="round" {attrs}/>')


def rect(x, y, w, h, fill, stroke="none", radius=0, sw=1.2):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')


def frame(name, idx, title, desc, foot, lang):
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 1280 720" '
           f'role="img" aria-labelledby="{name}-title {name}-desc" lang="{lang}" style="min-width:1280px">',
           f'<title id="{name}-title">{escape(title)}</title>',
           f'<desc id="{name}-desc">{escape(desc)}</desc>', '<defs>',
           f'<pattern id="{name}-grid" width="32" height="32" patternUnits="userSpaceOnUse">',
           path("M 0 32 V 0 H 32", "#202225", 1), '</pattern>']
    for mark, hue in [('arrow', SUB), ('accent', ACCENT), ('soft', '#989da3')]:
        svg.append(f'<marker id="{name}-{mark}" viewBox="0 0 10 10" refX="9" refY="5" '
                   f'markerWidth="8" markerHeight="8" orient="auto-start-reverse">'
                   f'<path d="M0 0 L10 5 L0 10 Z" fill="{hue}"/></marker>')
    svg.extend(['</defs>', rect(0, 0, 1280, 720, PAPER), rect(0, 0, 1280, 720, f'url(#{name}-grid)'),
                rect(24, 24, 1232, 672, "none", RULE, sw=1), path("M24 85 H1256 M24 642 H1256", RULE, 1)])
    for x in (24, 1256):
        for y in (24, 696):
            svg.append(path(f"M{x-7} {y} h14 M{x} {y-7} v14", "#a1a4a7", 1))
    svg.extend([text(55, 63, f"FIG. 0{idx}", 19, SUB, 500, mono=True, space=1),
                text(191, 65, title, 28, INK, 600),
                text(1224, 62, "AE LAYOUT QC", 18, SUB, 500, "end", True, 2),
                text(55, 676, foot, 18, SUB),
                text(1225, 676, f"0{idx} / 02", 17, SUB, 500, "end", True, 1)])
    return svg


def iso(x, y, z):
    return f"{286 + x-y:g} {576 + (x+y)/2-z:g}"


def tile(x, y, w, d, z, radius, color, border="none", thickness=1):
    p, r = lambda a, b: iso(x+a, y+b, z), radius
    arc = f"A{r*sqrt(2):.2f} {r/sqrt(2):.2f} 0 0 1 "
    shape = (f"M{p(r,0)} L{p(w-r,0)} {arc}{p(w,r)} L{p(w,d-r)} {arc}{p(w-r,d)} "
             f"L{p(r,d)} {arc}{p(0,d-r)} L{p(0,r)} {arc}{p(r,0)} Z")
    return path(shape, border, thickness, color)


def plate(level):
    z, size, r = level*124+16, 144, 10
    focus = level == 1
    stroke, line, face, bright = ((ACCENT, "#bf7149", "#412a20", "#ffa46d") if focus
                                  else ("#dadcdd", "#868b8e", "#2a2d30", "#efefed"))
    result = [f'<g id="part-{4-level}">']
    # Two solid side walls underneath a rounded top. Projection is 2:1 throughout.
    result.append(tile(-72, -72, size, size, z, r, "#17191c", stroke, 1.4))
    # Fill the space between the two silhouettes without overlaying their edges.
    y, x0, x1 = 576-z, 286-(124+10*sqrt(2)), 286+(124+10*sqrt(2))
    result.append(path(f"M{x0:.2f} {y} v-12 H{x1:.2f} v12", stroke, 1.2, "#1b1d1f"))
    result.append(path(f"M{x0:.2f} {y} v-12 L286 {y+54} L{x1:.2f} {y-12} v12 L286 {y+66} Z", "none", 0, "#1b1d1f"))
    result.append(path(f"M{iso(67,67,z)} V{576+67-z-12}", line, 1))
    z += 12
    result.append(tile(-72, -72, size, size, z, r, face, stroke, 1.7))
    result.append(tile(-62, -62, 124, 124, z, 5, "none", line, .8))

    def bar(x, y, w, h, ink):
        result.append(tile(x, y, w, h, z+.1, 1.5, ink))

    if level == 3:  # brief
        for j, width in enumerate([86, 65, 76]):
            bar(-48, -41+13*j, width, 5, bright if j == 0 else line)
        bar(-48, 6, 25, 33, "#55595d")
        bar(-15, 6, 61, 33, "#43464a")
        bar(-8, 12, 36, 4, line)
        bar(-8, 22, 22, 4, line)
    elif level == 2:  # aligned content
        for j, length in enumerate([62, 48, 58]):
            y = -48 + j*34
            bar(-50, y, 22, 22, "#898d90")
            bar(-18, y+3, length, 5, bright)
            bar(-18, y+14, length-13, 3, line)
    elif level == 1:  # literal ink and frame inset
        for j in range(2):
            y = -44 + 47*j
            result.append(tile(-52, y, 104, 39, z, 4, "#281e19", line, 1))
            bar(-46, y+6, 26, 26, bright if not j else "#76462f")
            bar(-12, y+12, 52, 5, bright)
            bar(-12, y+23, 39, 3, line)
        for x in (-18, 45):
            result.append(path(f"M{iso(x,-56,z)} L{iso(x,57,z)}", ACCENT, .9,
                               attrs='stroke-dasharray="3 3"'))
    else:  # motion and review
        for j in range(4):
            y = -42+23*j
            bar(-50, y, 100, 10, "#414448")
            bar(-49+j*10, y, 53-j*4, 10, "#a1a6a9")
        result.append(path(f"M{iso(24,-56,z)} L{iso(24,57,z)}", bright, 2))
    return result + ["</g>"]


def workflow(name, zh):
    title = "从需求到交付" if zh else "From brief to delivery"
    desc = ("按观看条件定版式，用难例试排，核查工程数据和渲染结果，再回看成片。" if zh else
            "Choose the viewing conditions, prototype dense content, measure the layout and review the final sequence.")
    foot = "每次修改后，重新采集同一组画面，避免拿旧数据验收新版。" if zh else "After a change, capture fresh evidence from the same set of compositions."
    rows = [
        ("确认观看条件", "Define the viewing conditions", "锁定画幅、屏缝和阅读顺序，列出不能改的内容。",
         "Set frame size, seams, reading order and style.", "BRIEF"),
        ("先排最难的一行", "Start with the longest label", "用最长型号和最密一板定字号，再铺到同级内容。",
         "Fit the densest panel, then reuse its type scale.", "LAYOUT"),
        ("交叉核对工程与定帧", "Check geometry against the render", "逐行量字框、图窗与间距，在 PNG 中复核居中和裁切。",
         "Measure each gap and compare rendered ink with its frame.", "AUDIT"),
        ("回看完整换场", "Review the full transition", "从最后一行停稳开始计时，看遮挡、拼缝和阅读余量。",
         "Look for occlusion and time the full reading window.", "REVIEW")]
    s = frame(name, 1, title, desc, foot, "zh-CN" if zh else "en")
    for x in (148,424):
        s.append(path(f"M{x} 176 V560", "#797e82", 1, attrs='stroke-dasharray="4 5"'))
    for j in range(4):
        s += plate(j)
    for j, row in enumerate(rows):
        y = 176+j*124
        c = ACCENT if j == 2 else SUB
        s += [path(f"M424 {y} H520", "#b2653a" if j == 2 else "#65696e", 1.2),
              f'<circle cx="424" cy="{y}" r="3" fill="{c}"/>',
              text(549, y-27, f"0{j+1}  ·  {row[4]}", 16, c, 600, mono=True, space=1.5),
              text(548, y+8, row[0 if zh else 1], 29, ACCENT if j == 2 else INK, 600),
              text(549, y+41, row[2 if zh else 3], 21 if zh else 20, SUB)]
    return title, s


def decision(name, zh):
    def tr(cn, en):
        return cn if zh else en

    title = tr("自检、修正与复测", "Check, fix and verify")
    desc = tr("先确认取证完整，再比对实际画面，修正后返回检查，缺少的证据须单独列出。",
              "Validate coverage, inspect the composition, retest fixes and report any unverified items.")
    foot = tr("退出码　 0  已测通过　 /　 1  发现问题　 /　 2  证据不足或输入无效",
              "Exit codes　 0  Checked rules passed　 /　 1  Issues found　 /　 2  Incomplete or invalid")
    s = frame(name, 2, title, desc, foot, "zh-CN" if zh else "en")

    def arrow(d, mark="arrow"):
        s.append(path(d, SUB, 2, attrs=f'marker-end="url(#{name}-{mark})"'))

    def label(x, y, caption):
        s.extend([rect(x-40 if len(caption)>3 else x-27, y-13, 80 if len(caption)>3 else 54, 26, PAPER), text(x, y+6, caption, 18, SUB, 600, "middle", not zh)])

    def action(x, y, head, detail, pill=False):
        w = 300 if pill else 324
        s.extend([rect(x-w//2, y-44, w, 88, PANEL, "#888e94", 44 if pill else 6, 1.45),
                  text(x, y-4, head, 24 if zh else 22, INK, 600, "middle"),
                  text(x, y+24, detail, 18 if zh else 17, SUB, 400, "middle")])

    def diamond(x, y, a, b, focus=False):
        c = ACCENT if focus else INK
        s.extend([path(f"M{x} {y-93} l156 93 -156 93 -156 -93 Z", c if focus else "#93999e", 1.7,
                       "#3c281e" if focus else PANEL),
                  text(x, y-5, a, 23, c, 600, "middle"),
                  text(x, y+24, b, 18, c if focus else SUB, 500, "middle")])

    # Geometry is intentionally explicit. Connectors are painted before their targets.
    arrow("M234 202 V257")
    arrow("M390 352 H476")
    arrow("M802 352 H900")
    arrow("M234 445 V500")
    arrow("M72 546 H62 Q54 546 54 538 V166 Q54 158 62 158 H82")
    arrow("M1058 259 V204")
    arrow("M896 158 H386")
    arrow("M1058 445 V500")
    arrow("M396 546 H488", "soft")
    label(433, 331, tr("是", "YES"))
    label(269, 472, tr("否", "NO"))
    label(1093, 231, tr("是", "YES"))
    label(1093, 472, tr("否", "NO"))
    label(442, 525, tr("受阻", "BLOCKED"))
    s += [rect(559, 133, 166, 26, PAPER), text(642, 151, tr("重新检查", "RECHECK"), 17, SUB, 600, "middle", not zh, 1)]
    action(234, 158, tr("读取检查报告", "Read the report"), tr("工程 · 像素 · 动效", "Layout / pixels / motion"), True)
    action(1058, 158, tr("修正并重新采集", "Fix and recapture"), tr("仅修改获准的范围", "Only edit approved layers"))
    diamond(234, 352, tr("证据齐全？", "Full coverage?"), tr("核对范围与数量", "Scope and counts"))
    action(640, 352, tr("复看实际成片", "Inspect the master"), tr("裁切 · 遮挡 · 留读时间", "Clipping / overlap / timing"))
    diamond(1058, 352, tr("发现问题？", "Any defects?"), tr("数据与画面", "Report and render"), True)
    action(234, 546, tr("补采证据", "Collect missing data"), tr("核对图层映射与采样帧", "Check mapped layers and frames"))
    action(640, 546, tr("标明未测项", "Report open checks"), tr("取证受阻时，保留原因", "If blocked, explain the gap"), True)
    action(1058, 546, tr("提交复核结果", "Share verified results"), tr("列出检查范围与改动", "List coverage and changes"), True)
    return title, s


def build():
    for key, render in [("workflow", workflow), ("validation", decision)]:
        for lang in ("zh-CN", "en"):
            name = key + "-" + lang.lower()
            title, lines = render(name, lang == "zh-CN")
            svg = "\n".join(lines + ["</svg>", ""])
            html = f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} — AE Layout QC</title>
<style>
body {{background:{PAPER};color:{INK};margin:0;font-family:{SANS}}}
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
            yield name+".svg", svg
            yield name+".html", html


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check committed diagrams without writing")
    args = parser.parse_args()
    if not args.check:
        ROOT.mkdir(parents=True, exist_ok=True)
    for filename, result in build():
        dest = ROOT / filename
        if args.check:
            if not dest.is_file() or dest.read_text(encoding="utf-8") != result:
                raise SystemExit(f"Regenerate {filename}")
        else:
            with dest.open("w", encoding="utf-8", newline="\n") as stream:
                stream.write(result)
