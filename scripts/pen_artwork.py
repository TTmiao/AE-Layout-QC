"""Use Pen Desktop to measure a private, immutable copy of the saved artboard."""

import hashlib
import json
import math
import time
from contextlib import contextmanager
from pathlib import Path

from pen_bridge import require, valid_revision, write_new
from pen_capture import board_nodes, check_assets, desktop, reference_png, reference_scale
from pen_materials import enabled, fallback, listing, validate
from pen_scene import KEY, asset_path, digest, num
from pen_sync import safe
from PIL import Image

# Never splice content, styles or a path into the execution language.
MEASURE = """Get(%s,(n,c)=>{
const {children,...fields}=n
Print(JSON.stringify([fields,c.parentCtx?.node.id||null,c.bounds,c.problems||null]))
},{resolveVariables:true,resolveInstances:true,includePathGeometry:true})"""


def reject_active(x):
    if isinstance(x, list):
        for v in x:
            reject_active(v)
    elif isinstance(x, dict):
        require(
            x.get("type") not in ("browser", "script", "shader") and not x.get("imports"),
            "Use a local Pen document without browser, scripts, shaders or imports",
        )
        for v in x.values():
            reject_active(v)


def index_board(doc, selected):
    reject_active(doc)
    board, index = board_nodes(doc, selected, instances=True)
    for n in index.values():
        require(KEY.fullmatch(n["id"]), "Unsupported ID in " + board)
    return board, index


def layer_id(origin):
    require(
        isinstance(origin, str)
        and len(origin) <= 1600
        and all(KEY.fullmatch(k) for k in origin.split("/")),
        "Invalid instance ID",
    )
    return "Ref_" + digest(origin)[:32] if "/" in origin else origin


def resolve(raw, index):
    """Use ID paths as identity. Real frames that clip intentionally are allowed."""
    result, seen, clipped = [], set(), set()
    for line in raw.splitlines():
        if not line.strip():
            continue
        source, owner, box, problem = json.loads(line)
        path = source["id"]
        key = layer_id(path)
        parent = layer_id(owner) if owner else None
        require(
            key not in seen and (not parent or parent in seen), "Unexpected or duplicate component path"
        )
        require(
            path in index
            or (
                "/" in path
                and path.split("/")[0] in index
                and index[path.split("/")[0]]["type"] == "ref"
            ),
            "Unexpected node: " + path,
        )
        if path in index:
            saved = index[path]
            require(saved["parent"] == parent, "Unexpected parent: " + path)
            if saved["type"] == "ref":
                require(source.get("type") != "ref", "Unresolved component: " + path)
                source["instance"] = saved["ref"]
            else:
                require(source["type"] == saved["type"], "Unexpected type: " + path)
                for name in ("content", "fontFamily", "fontSize"):
                    v = saved.get(name)
                    if v is not None and not str(v).startswith("$"):
                        require(source.get(name) == v, "Check saved " + name + ": " + path)
        for name in ("x", "y", "width", "height"):
            num(box.get(name), name + " at " + path, 0.001 if name in ("width", "height") else -1e6)
        if problem:
            require(
                problem == "partially clipped" and parent in clipped,
                "Check Pen layout " + path + ": " + str(problem),
            )
        if parent in clipped or source.get("clip"):
            clipped.add(key)
        node = dict(source, id=key, parent=parent, bounds=box, origin=path)
        validate(node, True)
        seen.add(key)
        result.append(node)
    require(seen.issuperset(index) and len(result) <= 4096, "Missing nodes or board exceeds 4096 nodes")
    parents = {n["parent"] for n in result}
    for n in result:
        n["hasChildren"] = n["id"] in parents
    return result


def local_box(node, reference=None):
    """Get() returns a rotated AABB, while AE needs local dimensions and the Pen pivot."""
    raw = node["bounds"]
    angle = -math.radians(num(node.get("rotation", 0), "rotation"))
    if not angle:
        return raw
    sin, cos = math.sin(angle), math.cos(angle)
    s, c = abs(sin), abs(cos)
    det = c * c - s * s
    a, b = raw["width"], raw["height"]
    if abs(det) > 1e-4:
        w, h = (c * a - s * b) / det, (c * b - s * a) / det
    elif reference:
        w, h = reference["width"], reference["height"]
    elif type(node.get("width")) in (int, float) and type(node.get("height")) in (int, float):
        w, h = node["width"], node["height"]
    else:
        return None
    require(
        w > 0 and h > 0 and abs(w * c + h * s - a) < 0.02 and abs(w * s + h * c - b) < 0.02,
        "Cannot resolve the rotated size of " + node["id"],
    )
    return dict(
        width=round(w, 6),
        height=round(h, 6),
        x=round(raw["x"] + (a - w * cos + h * sin) / 2, 6),
        y=round(raw["y"] + (b - w * sin - h * cos) / 2, 6),
    )


def correct_angles(nodes, tree, board, work, call):
    pending = []
    for n in nodes:
        box = local_box(n)
        if box:
            n["bounds"] = box
        else:
            pending.append(n)
    if not pending:
        return

    # At a diagonal angle the AABB alone cannot distinguish height and width.
    # Measure an independent unrotated snapshot and validate against the real one.
    def flatten(value):
        if isinstance(value, list):
            return [flatten(v) for v in value]
        if not isinstance(value, dict):
            return value
        return {k: 0 if k == "rotation" else flatten(v) for k, v in value.items()}

    zero = flatten(tree)
    sample = safe(work / "unrotated.pen")
    write_new(sample, json.dumps(zero, ensure_ascii=False))
    with snapshot(call, sample) as run:

        def read():
            raw = run("Measure diagonal layers", MEASURE % json.dumps(board))
            records = [json.loads(line) for line in raw.splitlines() if line.strip()]
            flat = {layer_id(n["id"]): b for n, p, b, _ in records if not n.get("rotation")}
            return [local_box(n, flat.get(n["id"])) for n in pending]

        boxes = wait_for(read)
    for n, box in zip(pending, boxes):
        require(box, "Provide local dimensions at " + n["id"])
        n["bounds"] = box


def material_sheet(nodes):
    """The copy contains only independent paints. Text and subtrees are never exported as skins."""
    exports = []
    for n in nodes:
        why = fallback(n)
        if not why:
            continue
        require(
            n["type"] not in ("group", "text"),
            "Split text or group appearance before export: " + n["id"],
        )
        key = f"Face{len(exports) + 1:04d}"
        b = n["bounds"]
        require(
            1 <= b["width"] <= 16000
            and 1 <= b["height"] <= 16000
            and b["width"] * b["height"] <= 20_000_000,
            "Oversize isolated paint at " + n["id"],
        )
        # Only the artboard shares its bounds with the final AE composition.
        # The clipped wrapper below trims its outer ink without moving the stroke.
        # An identical crop on an internal layer could discard visible artwork.
        board = n is nodes[0] and n["type"] == "frame" and n.get("parent") is None
        alignment = n.get("strokeAlignment", "inner")
        require(
            not n.get("stroke") or alignment == "inner"
            or (board and alignment in ("center", "outer")),
            "局部外观图层 " + n["id"] + " 的描边可能被裁掉，请在 Pen 中改用内描边。",
        )
        style = {
            k: v
            for k, v in n.items()
            if k
            in (
                "fill",
                "stroke",
                "strokeWidth",
                "strokeAlignment",
                "strokeDash",
                "strokeLinecap",
                "strokeLinejoin",
                "geometry",
                "viewBox",
                "fillRule",
                "cornerRadius",
                "innerRadius",
                "startAngle",
                "sweepAngle",
                "polygonCount",
                "library",
                "icon",
                "weight",
            )
        }
        shadow = [
            v
            for v in enabled(n.get("effect"))
            if v["type"] == "shadow" and v.get("shadowType") == "inner"
        ]
        if shadow:
            style["effect"] = shadow
        face = dict(
            style,
            type="rectangle" if n["type"] == "frame" else n["type"],
            id=key,
            x=0,
            y=0,
            width=b["width"],
            height=b["height"],
        )
        frame = dict(
            type="frame",
            id="Art" + key,
            x=0,
            y=len(exports) * 80,
            width=b["width"],
            height=b["height"],
            layout="none",
            clip=True,
            children=[face],
        )
        exports.append((n, why, frame))
    return exports


@contextmanager
def snapshot(call, file):
    uri = file.as_uri()
    payload = file.read_bytes()
    call("open_document", dict(uri=uri))
    try:

        def execute(label, js):
            result = call("execute", dict(uri=uri, description=label, input=js))
            return result.partition("## Print output")[2].strip()

        yield execute
    finally:
        # The original is never opened or closed. Only the new snapshot is ours.
        if file.read_bytes() == payload:
            call("close_document", dict(uri=uri))


def wait_for(read, seconds=12):
    limit = time.monotonic() + seconds
    while True:
        try:
            return read()
        except (ValueError, RuntimeError, OSError, SyntaxError):
            if time.monotonic() >= limit:
                raise
            time.sleep(0.25)


def read_paint(path, box, scale):
    with Image.open(safe(path), formats=["PNG"]) as im:
        require(
            abs(im.width - box["width"] * scale) <= 1 and abs(im.height - box["height"] * scale) <= 1,
            "Paint export size mismatch",
        )
        im.verify()
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export_materials(tree, nodes, root, work, call):
    items = material_sheet(nodes)
    if not items:
        return
    sheets = dict(
        version=tree["version"],
        children=[dict(type="page", id="Paints", children=[v[2] for v in items])],
    )
    sheet = safe(work / "paints.pen")
    write_new(sheet, json.dumps(sheets, ensure_ascii=False))
    target = safe(work / ("art-" + digest(tree)[:10]))
    target.mkdir()
    with snapshot(call, sheet) as run:
        for start in range(0, len(items), 10):
            batch = items[start : start + 10]
            ids = [v[2]["id"] for v in batch]
            scale = (
                2
                if all(
                    max(frame["width"], frame["height"]) <= 4096
                    and frame["width"] * frame["height"] <= 4_000_000
                    for _, _, frame in batch
                )
                else 1
            )
            wait_for(
                lambda: run(
                    "Export isolated paints",
                    'Export(%s,"png","./%s",{scale:%d})' % (json.dumps(ids), target.name, scale),
                )
            )
            for n, why, frame in batch:
                file = target / (frame["id"] + ".png")
                checksum = wait_for(lambda: read_paint(file, n["bounds"], scale))
                n["art"] = dict(
                    url=file.relative_to(root).as_posix(), checksum=checksum, fit="stretch", reason=why
                )


def capture(path, revision, board, server=None):
    """Measure only saved bytes. A stale tab cannot change the generated layout."""
    valid_revision(revision)
    path = safe(Path(path).absolute())
    require(path.suffix.lower() == ".pen", "Expected a local .pen")
    raw = path.read_bytes()
    tree = json.loads(raw)
    board, index = index_board(tree, board)
    root = path.parent
    assets = {}
    check_assets(tree, root, assets)
    work = safe(root / "work" / revision / "pen")
    out = safe(root / "核验")
    layout = safe(out / (revision + "_layout.json"))
    png = safe(out / (revision + "_Pen.png"))
    require(not layout.exists() and not png.exists() and not work.parent.exists(), "Use a new revision")
    work.mkdir(parents=True)
    doc = work / "input.pen"
    with doc.open("xb") as f:
        f.write(raw)
    for url, checksum in assets.items():
        link = asset_path(url)
        target = safe(work / link)
        target.parent.mkdir(parents=True, exist_ok=True)
        buf = safe(root / link).read_bytes()
        require(hashlib.sha256(buf).hexdigest() == checksum, "Linked file changed")
        if target.exists():
            require(target.read_bytes() == buf, "Conflicting image names")
        else:
            with target.open("xb") as f:
                f.write(buf)
    preview = work / ("preview-" + digest(tree)[:10])
    preview.mkdir()
    with desktop(server) as (tools, call):
        require(
            "open_document" in tools and "close_document" in tools, "Update Pen desktop for snapshots"
        )
        with snapshot(call, doc) as run:

            def get():
                s = run("Resolve saved artboard", MEASURE % json.dumps(board))
                if not s:
                    raise RuntimeError("Pen could not read the snapshot")
                return s

            nodes = resolve(wait_for(get), index)
            require(nodes[0]["id"] == board, "Unexpected artboard")
            root_node = nodes[0]
            scale = reference_scale(root_node)
            run(
                "Export saved board",
                'Export([%s],"png","./%s",{scale:%d})' % (json.dumps(board), preview.name, scale),
            )
            exported = preview / (board + ".png")
            bounds = root_node["bounds"]
            image = wait_for(lambda: reference_png(exported, bounds, root_node, scale=scale))
            # Only infer a default on resolved nodes with proven stroke overhang.
            with Image.open(exported, formats=["PNG"]) as check:
                if check.width != bounds["width"] * scale:
                    root_node.setdefault("strokeAlignment", "center")
        correct_angles(nodes, tree, board, work, call)
        export_materials(tree, nodes, root, work, call)
    current = {}
    check_assets(tree, root, current)
    require(
        path.read_bytes() == raw and doc.read_bytes() == raw and current == assets,
        "Source changed during capture",
    )
    data = dict(
        revision=revision,
        board=board,
        assets=assets,
        source=hashlib.sha256(raw).hexdigest(),
        nodes=list(index.values()),
        resolved=nodes,
        appearance=listing(nodes),
    )
    out.mkdir(exist_ok=True)
    with png.open("xb") as f:
        f.write(image)
    write_new(layout, json.dumps(data, ensure_ascii=False, indent=1, allow_nan=False))
    return layout
