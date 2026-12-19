"""Project both README illustrations on parallel axes. No font installation needed.

Run with --check to verify the SVGs. Add --png to also render or verify the
optional PNGs (resvg-py==0.5.0). No arguments refreshes only the SVGs.
"""
import argparse
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "docs" / "assets"
ACCENT, LIGHT, MUTED = "#ff863e", "#ececef", "#85858b"
SHEET, STEEL = "#101113", "#1c1d20"
WIDTH = 1920


def path(d, stroke=LIGHT, weight=2, fill="none", extra=""):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{weight}"{extra}/>'


def rect(x, y, w, h, fill, stroke="none", weight=2, radius=0, role=""):
    tag = f' data-part="{role}"' if role else ""
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{weight}"{tag}/>')


def group(name, transform, parts):
    return (f'<g id="{name}" transform="{transform}">\n'
            + "\n".join(parts) + '\n</g>')


def sheet(title, description, height, parts, defs=""):
    # The drafting grid stays in screen space, independent of the board projection.
    marks = [path(f"M{x-20} {y}h40M{x} {y-20}v40", "#cdd0d5")
             for x in (52, WIDTH - 52) for y in (52, height - 52)]
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" '
        f'viewBox="0 0 {WIDTH} {height}" stroke-linejoin="round" role="img">',
        f"<title>{title}</title>", f"<desc>{description}</desc>", "<defs>",
        '<pattern id="paper" width="36" height="36" patternUnits="userSpaceOnUse">',
        path("M0 36V0H36", "#2e3036", 2), "</pattern>",
        defs, "</defs>", rect(0, 0, WIDTH, height, SHEET),
        '<g opacity=".43">', rect(0, 0, WIDTH, height, "url(#paper)"), "</g>",
        rect(22, 22, WIDTH - 44, height - 44, "none", "#989aa0", 1.6),
        *marks, *parts, "</svg>", "",
    ])


def icons():
    # Editable brand marks, including the metallic nib. No embedded bitmaps.
    ae = [
        rect(0, 0, 160, 160, "#00005b", "#5454a1", 2, 34),
        path("M12 117L40 42H61L90 117H68L64 104H37L32 117Z"
             "M41.5 88H59L50 60Z", "none", 0, "#9999ff", ' fill-rule="evenodd"'),
        path("M108 95Q110 103 124 103Q135 103 142 99V114Q135 119 122 119"
             "C101 119 89 108 89 89C89 71 101 60 119 60C139 60 148 73 145 95Z"
             "M108 83H127Q126 75 118 75Q110 75 108 83Z",
             "none", 0, "#9999ff", ' fill-rule="evenodd"'),
    ]
    pen = [
        rect(0, 0, 160, 160, "#fafaf9", "#e6e6e6", 2, 34),
        path("M31 20Q31 17 34 17H126Q129 17 129 20V96L80 145L31 96Z",
             "#47484a", 1.4, "url(#metal)"),
        path("M33 20H127M36 22V98M124 22V98", "#ffffff", 1.5),
        path("M80 88V144", "#444547", 2),
        '<circle cx="80" cy="78" r="11" fill="url(#cut)" stroke="#ababab"/>',
    ]
    return [group("ae", "translate(84 166)", ae),
            path("M278 233L304 259M304 233L278 259", "#96979c", 3.2),
            group("pen", "translate(338 166)", pen)]


def stack(prefix, origin, axes, w, h, pitch, surfaces, accent=1):
    """Translate identical footprints along one axis. Coordinates are exact dyadics."""
    x, y = origin
    u, v, s, t = axes
    corners = [(x + u*i + s*j, y + v*i + t*j) for i in (0, w) for j in (0, h)]
    span = pitch*(len(surfaces)-1)
    parts = [path(f"M{i} {j}v{span}", MUTED, 1.7, extra=' stroke-dasharray="8 7"')
             for i, j in corners]

    for index, (label, content) in reversed(list(enumerate(surfaces))):
        hot = index == accent
        ink, face = (ACCENT, "#362318") if hot else ("#d9dade", STEEL)
        matrix = f"matrix({u} {v} {s} {t} {x} {y+index*pitch})"
        # Extrude only the visible three edges. Reuse the exact projection.
        points = sorted(corners)
        edge = [points[0], points[2 if s < 0 else 1], points[3]]
        dy = index*pitch
        outline = edge + [(i, j+8) for i, j in reversed(edge)]
        parts.extend([
            path("M"+"L".join(f"{i} {j+dy}" for i, j in outline)+"Z", ink, 1.6,
                 "#482819" if hot else "#27282b"),
            path(f"M{edge[1][0]} {edge[1][1]+dy}v8", ink, 1.6),
            group(prefix+"-"+label, matrix, [
                rect(0, 0, w, h, face, role="plate"), *content,
                rect(0, 0, w, h, "none", ink, 1.8, role="rim"),
            ]),
        ])
    return parts


def cover():
    w, h = 672, 144
    left, right = 24, w - 24
    title, measures, frames = [], [], []
    for y in (12, 54, 96):
        # Both text bars terminate on fixed local columns in all three rows.
        title.extend([
            rect(left, y, 96, 36, "#242529", "#e3e4e8", 1.5, role="thumbnail"),
            path(f"M31 {y+31}l23 -21 15 14 12 -9 25 16Z", "none", 0, "#c5c7cc"),
            f'<circle cx="99" cy="{y+9}" r="5" fill="{LIGHT}"/>',
            rect(144, y+3, right-144, 12, "#e1e2e4", role="title"),
            rect(144, y+23, 324, 10, MUTED, role="subhead"),
        ])
        frames.extend([
            rect(left, y, right-left, 36, "#232427", "#afb0b6", 1.6, 9, role="row"),
            rect(36, y+6, 68, 24, "#bbbcc1", radius=5, role="icon"),
            rect(128, y+12, right-144, 12, "#85868c", role="label"),
        ])
    measures.extend([
        path("M48 28H624M48 22V34M624 22V34M24 44V100M18 44H30M18 100H30"
             "M648 44V100M642 44H654M642 100H654", ACCENT, 2.4),
        rect(48, 44, 576, 56, "#42281a", ACCENT, 2, role="dimension"),
        path("".join(f"M{x} 44V100" for x in range(72, 624, 24)), ACCENT, 2.3),
        path("M48 116H624M48 110V122M624 110V122", ACCENT, 2.4),
    ])
    grid = [path(f"M{x} 0V{h}", "#797a81", 1.2) for x in range(48, w, 48)]
    grid.extend(path(f"M0 {y}H{w}", "#797a81", 1.2) for y in range(24, h, 24))
    # Paths from the project's existing cover keep the same title on every platform.
    wordmark = (HERE / "wordmark.svg").read_text("utf-8").splitlines()[1:-1]
    parts = icons() + [group("title-block", "translate(2 90)", wordmark)]
    parts += stack("cover", (1128, 62), (1, 0, -1.125, 1), w, h, 174,
                   [("content", title), ("dimensions", measures),
                    ("frames", frames), ("grid", grid)])
    metal = """<linearGradient id="metal">
<stop offset="0" stop-color="#141517"/><stop offset=".05" stop-color="#818285"/>
<stop offset=".12" stop-color="#45474a"/><stop offset=".39" stop-color="#b4b6b9"/>
<stop offset=".76" stop-color="#ededef"/><stop offset=".91" stop-color="#959799"/>
<stop offset=".99" stop-color="#252729"/></linearGradient>
<linearGradient id="cut" x2=".45" y2="1">
<stop offset="0" stop-color="#16171a"/><stop offset="1" stop-color="#f9f9fa"/></linearGradient>"""
    return sheet("AE Layout QC", "After Effects and Pen. Exploded projection of "
                 "content, measurements, row frames and grid.", 800, parts, metal)


def upright(name, x, items):
    return group(name, f"matrix(1 -0.25 0 1 {x} 336)", [
        rect(-10, -5, 432, 336, "#2b2d32", MUTED, radius=12),
        rect(0, 0, 432, 336, STEEL, "#d0d1d5", 2.4, 12, role="screen"),
        *items,
        *(f'<circle cx="{cx}" cy="{cy}" r="4" fill="{SHEET}" stroke="{MUTED}" stroke-width="2"/>'
          for cx in (20, 412) for cy in (20, 316)),
    ])


def bridge():
    panels, tracks, labels, measures, rows = [], [], [], [], []
    for idx, y in enumerate((84, 168, 252)):
        panels.extend([
            rect(48, y-32, 96, 64, "#505157", "#c3c4c8", 2, 5, "thumbnail"),
            path(f"M56 {y+24}l28 -35 21 24 10 -9 20 20Z", "none", 0, "#d3d4d7"),
            f'<circle cx="121" cy="{y-14}" r="7" fill="#d3d4d7"/>',
            rect(168, y-20, 216, 16, "#dddddf", role="title"),
            rect(168, y+7, 156, 12, MUTED, role="subhead"),
        ])
        # Three equal rails. Animation timing may vary, but the spine never tilts.
        tracks.append(rect(42, y-1.5, 348, 3, "#cdcdd0", role="rail"))
        for x in (72+56*idx, 140+56*idx, 254+56*idx):
            tracks.append(path(f"M{x} {y-12}l12 12 -12 12 -12 -12Z", "none", 0, ACCENT))
    tracks.extend([path("M222 43V296", LIGHT, 2.5),
                   path("M210 31H234V43L222 55L210 43Z", "none", 0, LIGHT)])

    for y in (12, 54, 96):
        labels.extend([
            rect(24, y+3, 432, 12, "#ededee", role="title"),
            rect(24, y+23, 288, 10, "#93949b", role="subhead"),
        ])
        measures.extend([
            rect(24, y, 72, 36, "#42281a", ACCENT, 2, role="measure"),
            path("".join(f"M{x} {y}v36" for x in range(42, 96, 18)), ACCENT, 2),
            rect(114, y+3, 342, 12, "none", ACCENT, 2, role="label"),
            rect(114, y+23, 216, 10, "none", ACCENT, 2, role="subhead"),
        ])
        rows.extend([
            rect(24, y, 432, 36, "#2d2e34", "#d0d0d5", 2, 8, "row"),
            rect(32, y+5, 62, 26, "#aaabb0", radius=4, role="thumbnail"),
        ])
    parts = [upright("pen-board", 108, panels), upright("ae-timeline", 1380, tracks)]
    parts.extend(stack("layers", (648, 200), (1, -0.25, 1, 0.75), 480, 144, 252,
                       [("text", labels), ("dimensions", measures), ("frames", rows)]))
    for x in (560, 1292):
        parts.extend([path(f"M{x} 450h66", ACCENT, 3, extra=' stroke-dasharray="6 6"'),
                      path(f"M{x+54} 438l12 12 -12 12", ACCENT, 3)])
    return sheet("Pen to After Effects", "A Pen board separates into text, layout and "
                 "frame layers. The AE timeline preserves motion keys.", 900, parts)


def verify(source):
    """Check actual emitted coordinates, not just input parameters."""
    ns = "{http://www.w3.org/2000/svg}"
    root = ET.fromstring(source)

    def require(ok, detail):
        if not ok:
            raise ValueError(detail)

    def boxes(g, role):
        return [tuple(float(r.get(k)) for k in ("x", "y", "width", "height"))
                for r in g.findall(f"{ns}rect[@data-part='{role}']")]

    def axis(g):
        return tuple(float(x) for x in g.get("transform")[7:-1].split())

    panel = root.find("./*[@id='ae-timeline']")
    if panel is not None:
        board = root.find("./*[@id='pen-board']")
        require(board is not None and axis(panel)[:4] == axis(board)[:4]
                and axis(panel)[5] == axis(board)[5],
                "Different side-panel projections")
        require(boxes(panel, "screen") == boxes(board, "screen"), "Side-panel size mismatch")
        require(boxes(panel, "rail") == [(42, y-1.5, 348, 3) for y in (84, 168, 252)],
                "Misaligned timeline rails")
    planes = [g for g in root.findall(ns+"g") if boxes(g, "plate")]
    require(len(planes) == (3 if panel is not None else 4), "Unexpected number of layers")
    pitch = axis(planes[0])[5] - axis(planes[1])[5]
    require(pitch == (252 if panel is not None else 174), "Unexpected layer pitch")
    for i, g in enumerate(planes):
        require(axis(g)[:5] == axis(planes[0])[:5], "Different axes or shifted layer")
        require(axis(g)[5] == axis(planes[0])[5] - pitch*i and pitch > 0, "Unequal rise")
        require(boxes(g, "plate") == boxes(planes[0], "plate") == boxes(g, "rim"),
                "Layer outline mismatch")
        if panel is not None:
            require(axis(g)[:2] == axis(panel)[:2], "Panel and layer directions differ")
    for g in root.findall(ns+"g"):
        for role in ("title", "subhead", "label", "row", "thumbnail", "measure", "icon"):
            rows = boxes(g, role)
            if rows:
                require(len(rows) == 3, "Unexpected row count")
                x, y, w, h = rows[0]
                step = 84 if boxes(g, "screen") else 42
                _, _, width, height = (boxes(g, "plate") or boxes(g, "screen"))[0]
                require(0 < x < x+w < width and 0 < y < y+2*step+h < height,
                        f"{role} extends beyond {g.get('id')}")
                require(rows == [(x, y + i*step, w, h) for i in range(3)],
                        f"Misaligned {role} in {g.get('id')}")


def render(source, width):
    import resvg_py
    return resvg_py.svg_to_bytes(svg_string=source, width=width, skip_system_fonts=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify without writing files")
    parser.add_argument("--png", action="store_true", help="Also render PNGs with resvg-py 0.5.0")
    args = parser.parse_args()
    for stem, source in (("cover", cover()), ("pen-bridge", bridge())):
        verify(source)
        outputs = {"svg": source.encode("utf-8")}
        if args.png:
            outputs["png"] = render(source, 2880)
        for ext, data in outputs.items():
            output = ASSETS / f"{stem}.{ext}"
            if args.check:
                if not output.exists() or output.read_bytes() != data:
                    raise SystemExit(f"Stale artwork: {output.name}")
            else:
                output.write_bytes(data)
            print(f"{output.name} OK")


if __name__ == "__main__":
    main()
