"""Read-only bilingual README checks. Run with Python 3.10+ from any directory."""
import math
from pathlib import Path
import re
import subprocess
import sys
import unicodedata
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
EDITIONS = {"zh-cn": "README.md", "en": "README.en.md"}
BUILDERS = ("build_artwork", "build_diagrams", "build_pen_diagrams", "build_studio_diagrams")
DIAGRAMS = ("workflow", "studio", "validation", "pen-bridge")
SVG = "{http://www.w3.org/2000/svg}"
FENCE = re.compile(r"^```([^\n]*)\n(.*?)^```[ \t]*$", re.M | re.S)
LINK = re.compile(r"(!?)\[([^\]\n]*)\]\(([^)\n]+)\)")
TAG = re.compile(r"\bv(\d+\.\d+\.\d+)\b")


def anchors(source):
    """GitHub-style anchors for the ATX headings and explicit IDs used in our docs."""
    source = FENCE.sub("", source)
    ids = set(re.findall(r'<(?:a|h[1-6])\s+(?:name|id)="([^"]+)"', source))
    for line in re.findall(r"^#{1,6}\s+(.+?)\s*$", source, re.M):
        title = LINK.sub(r"\2", line).lower()
        slug = "".join(c for c in title if c in "-_ " or c.isalnum()
                       or unicodedata.category(c).startswith("M")).replace(" ", "-")
        candidate, suffix = slug, 0
        while candidate in ids:
            suffix += 1
            candidate = f"{slug}-{suffix}"
        ids.add(candidate)
    return ids


def local_link(root, page, ref):
    """Check exact case even on Windows. Do not resolve links outside the checkout."""
    url = urlsplit(ref)
    if url.scheme in ("https", "http") and url.netloc:
        return
    name = unquote(url.path) or page
    if url.scheme or url.netloc or name.startswith("/") or "\\" in name or ":" in name:
        raise ValueError("unsupported link")
    path = root
    for part in Path(name).parts:
        if part == ".." or not path.is_dir() or part not in {p.name for p in path.iterdir()}:
            raise ValueError("missing or mis-cased path")
        path = path / part
        if not path.resolve().is_relative_to(root):
            raise ValueError("external file")
    if url.fragment and path.suffix == ".md":
        if unquote(url.fragment) not in anchors(path.read_text("utf-8")):
            raise ValueError("missing anchor")


def readme(root, page, lang, version, issues):
    try:
        source = (root / page).read_text("utf-8-sig")
    except (OSError, UnicodeError) as exc:
        issues.append(f"{page}: {exc}")
        return []
    prompt = FENCE.search(source)
    if (not prompt or prompt[1].strip() != "text" or
            "github.com/TTmiao/ae-layout-qc" not in prompt[2] or "pen_install.py" not in prompt[2]):
        issues.append(f"{page}: first code block must be a copyable installation prompt")
    else:
        required = ("--agent", "--with-pen", "--launch-pen", "--smoke-dir", "verify", "Skill")
        for token in required:
            if token not in prompt[2]:
                issues.append(f"{page}: missing installation step {token}")
        for line in prompt[2].splitlines():
            columns = sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in line)
            if columns > 47:
                issues.append(f"{page}: reflow the mobile installation prompt ({columns} columns)")
    if set(TAG.findall(source)) != {version}:
        issues.append(f"{page}: missing or stale release tag (expected v{version})")
    visible = FENCE.sub(lambda m: "\n" * m[0].count("\n"), source)
    headings = [len(x) for x in re.findall(r"^(#{1,6})[ \t]+\S", visible, re.M)]
    if headings.count(1) != 1 or any(b > a+1 for a, b in zip([0]+headings, headings)):
        issues.append(f"{page}: expected one title and a continuous heading hierarchy")
    images = []
    for m in LINK.finditer(visible):
        image, label, target = m.groups()
        location = f"{page}:{visible.count(chr(10), 0, m.start())+1}"
        try:
            local_link(root, page, target)
        except (OSError, ValueError, RuntimeError) as exc:
            issues.append(f"{location}: {target} ({exc})")
        if image:
            if not label.strip():
                issues.append(f"{location}: missing alt text for {target}")
            images.append(target)
    cover, bridge = ("docs/assets/" + k + ".svg" for k in ("cover", "pen-bridge"))
    expected = [cover, bridge] + [f"docs/diagrams/{k}-{lang}.svg" for k in DIAGRAMS[:3]]
    if images[:1] != [cover] or sorted(images) != sorted(expected):
        issues.append(f"{page}: expected cover first and five SVGs, found {images}")
    return [name.replace(f"-{lang}.svg", ".svg") for name in images]


def connector(d, width, height):
    """Absolute orthogonal segments with optional quadratic corners in these flowcharts."""
    if not re.fullmatch(r"[MHVQ0-9.\- ]+", d):
        raise ValueError(f"unsupported connector {d}")
    end = None
    for command, args in re.findall(r"([MHVQ])([0-9.\- ]+)", d):
        values = list(map(float, args.split()))
        if len(values) != {"M": 2, "H": 1, "V": 1, "Q": 4}[command] or (end is None) != (command == "M"):
            raise ValueError(f"malformed connector {d}")
        if command == "H":
            values.append(end[1])
        if command == "V":
            values.insert(0, end[0])
        for x, y in zip(values[::2], values[1::2]):
            if not (0 <= x <= width and 0 <= y <= height) or (x, y) == end:
                raise ValueError(f"zero-length or out-of-bounds connector {d}")
            end = x, y
    if not end or d.count("M") != 1 or not re.search("[HV]", d):
        raise ValueError(f"incomplete connector {d}")


def equal_row(row):
    row = sorted(row)
    if len(row) != 3 or len({box[1:] for box in row}) != 1:
        raise ValueError(f"expected three equal, aligned cards: {row}")
    a, b, c = (r[0] for r in row)
    if b-a != c-b or b-a <= row[0][2]:
        raise ValueError(f"unequal or nonpositive card gaps: {row}")
    return row


def label_fits(node, text, x, size, width):
    # Flag obvious spill only. Exact glyph extents still need a rendered mobile/desktop check.
    anchor = node.get("text-anchor", "start")
    if anchor not in ("middle", "end", "start"):
        raise ValueError(f"invalid text-anchor {anchor}")
    em = sum(.92 if unicodedata.east_asian_width(c) in "WF" else .20 if c.isspace() else .32
             for c in text)
    span = em * size + max(0, len(text)-1) * float(node.get("letter-spacing", "0"))
    start = x - span * {"middle": .5, "end": 1, "start": 0}[anchor]
    return 0 <= start < start+span <= width


def diagram(root, kind, version):
    x0, y0, width, height = map(float, root.get("viewBox", "").split())
    if not (x0 == y0 == 0 and width > 0 and height > 0 and math.isfinite(width+height)):
        raise ValueError("invalid viewBox")
    ids = {e.get("id") for e in root.iter() if e.get("id")}
    links, rects, labels, weights = [], [], [], []
    for node in root:
        if node.tag == SVG+"rect":
            x, y, w, h = box = tuple(float(node.get(k, "0")) for k in ("x", "y", "width", "height"))
            if not (0 <= x < x+w <= width and 0 <= y < y+h <= height):
                raise ValueError(f"rectangle outside viewBox {box}")
            rects.append(box)
        if node.tag == SVG+"text":
            x, y, size = (float(node.get(k, "0")) for k in ("x", "y", "font-size"))
            text = "".join(node.itertext())
            if not (0 < x < width and 16 <= size <= y <= height-size*.15 and text.strip()
                    and label_fits(node, text, x, size, width)):
                raise ValueError(f"invalid text anchor, size or baseline at ({x},{y}) {text}")
            if any(v != version for v in re.findall(r"\bv?(\d+\.\d+\.\d+)\b", text)):
                raise ValueError(f"stale diagram version {text}")
            weight = node.get("font-weight")
            if weight not in {"400", "500", "600", "700"}:
                raise ValueError(f"invalid text weight {weight}")
            weights.append(weight)
            labels.append((x, y, size))
        if node.get("marker-end"):
            marker = re.fullmatch(r"url\(#([\w.-]+)\)", node.get("marker-end"))
            if not marker or marker[1] not in ids:
                raise ValueError(f"missing marker {node.get('marker-end')}")
            route = node.get("d", "")
            connector(route, width, height)
            links.append(route)
    if not labels:
        raise ValueError("no text labels")
    if kind == "validation":
        cards = [b for b in rects if b[3] == 88]
        bottom = equal_row([b for b in cards if b[1] == max(r[1] for r in cards)])
        first = None
        for x, y, w, h in bottom:
            group = [(px-x, py-y, size) for px, py, size in labels if x < px < x+w and y < py < y+h]
            if first is None:
                first = group
            if len(group) != 2 or any(px != w/2 for px, _, _ in group) or group != first:
                raise ValueError(f"inconsistent card labels at x={x}")
        if len(links) != 9 or not {"M384 352 H476", "M802 352 H894"} <= set(links):
            raise ValueError("expected two equal 92-unit middle arrows and nine total routes")
    if kind == "studio":
        for y in (188, 510):
            equal_row([b for b in rects if b[1] == y and b[3] == 228])
    return width, height, links, weights


def audit(root=ROOT):
    root = root.resolve()
    issues = []
    try:
        installer = (root / "scripts/pen_install.py").read_text("utf-8")
    except (OSError, UnicodeError) as exc:
        return [f"scripts/pen_install.py: {exc}"]
    version = re.search(r'^VERSION = "(\d+\.\d+\.\d+)"', installer, re.M)
    if not version:
        return ["scripts/pen_install.py: missing VERSION"]
    # Check the version actually displayed to users, including the desktop client.
    markers = {
        "scripts/pen_panel.jsxinc": r'var version="([0-9.]+)"',
        "scripts/pen_capture.py": r'clientInfo=dict\(name="ae-layout-qc", version="([0-9.]+)"',
        "references/updates.md": r'^## v([0-9.]+) ',
    }
    for path, pattern in markers.items():
        try:
            marker = re.search(pattern, (root / path).read_text("utf-8"), re.M)
        except (OSError, UnicodeError) as exc:
            issues.append(f"{path}: {exc}")
            continue
        if not marker or marker[1] != version[1]:
            issues.append(f"{path}: expected release v{version[1]}")
    pages = [readme(root, page, lang, version[1], issues) for lang, page in EDITIONS.items()]
    if pages[0] != pages[1]:
        issues.append("README.en.md: bilingual image order differs from README.md")
    for kind in DIAGRAMS:
        signatures = []
        for lang in EDITIONS:
            path = f"docs/diagrams/{kind}-{lang}.svg"
            try:
                signatures.append(diagram(ET.parse(root/path).getroot(), kind, version[1]))
            except (ET.ParseError, OSError, ValueError) as exc:
                issues.append(f"{path}: {exc}")
        if len(signatures) == 2 and signatures[0] != signatures[1]:
            issues.append(f"docs/diagrams/{kind}: bilingual size, routes or text hierarchy differ")
    for name in BUILDERS:
        path = f"tools/{name}.py"
        run = subprocess.run([sys.executable, "-B", "-X", "utf8", str(root/path), "--check"], cwd=root,
                             capture_output=True, encoding="utf-8", errors="replace")
        if run.returncode:
            issues.append(f"{path} --check: {(run.stderr or run.stdout).strip()}")
    return issues


if __name__ == "__main__":
    errors = audit()
    for error in errors:
        print(error, file=sys.stderr)
    if not errors:
        print("README (zh/en), local links, SVG geometry and generated figures OK")
    sys.exit(int(bool(errors)))
