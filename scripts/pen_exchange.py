"""Three-way AE-to-Pen handoff. A return creates a local copy and a one-version receipt."""

import copy
import hashlib
import json
import math
import re
import secrets

import pen_sync as host
from pen_artwork import index_board
from pen_bridge import load, require, write_new
from pen_materials import enabled
from pen_scene import digest, paint


def same(first, second):
    if type(first) in (float, int) and type(second) in (float, int):
        return math.isclose(first, second, abs_tol=0.001, rel_tol=1e-6)
    if isinstance(first, list) and isinstance(second, list):
        return len(first) == len(second) and all(same(a, b) for a, b in zip(first, second))
    if isinstance(first, dict) and isinstance(second, dict):
        return first.keys() == second.keys() and all(same(v, second[k]) for k, v in first.items())
    return first == second


def flat(tree):
    out = {}

    def add(n):
        if n.get("type") != "page":
            require(n["id"] not in out, "Duplicate document ID: " + n["id"])
            out[n["id"]] = n
        for c in n.get("children", []):
            add(c)

    for n in tree["children"]:
        add(n)
    return out


def rgb(value, alpha="FF"):
    require(
        len(value) in (3, 4) and all(math.isfinite(k) and 0 <= k <= 1.001 for k in value),
        "Expected display RGB",
    )
    h = "".join(f"{min(255, round(k * 255)):02X}" for k in value[:3])
    return "#" + h + (alpha if alpha != "FF" else "")


def replace_colour(source, colour, alpha):
    original = copy.deepcopy(source)
    live = enabled(original)
    require(len(live) == 1, "Return one solid colour at a time")
    entry = live[0]
    if isinstance(entry, dict):
        require(entry.get("type") == "color", "Return only solid fills")
        paint(entry.get("color"), "return")
        entry["color"] = rgb(colour, alpha)
    else:
        paint(entry, "return")
        if isinstance(original, list):
            original[original.index(entry)] = rgb(colour, alpha)
        else:
            original = rgb(colour, alpha)
    return original


def shifts(n, old, current, host_node, patch):
    """Bake static local drag and rotation into layout. Never sample a key at the playhead."""
    delta = [a - b for a, b in zip(current["pos"], old["pos"])]
    reset = []
    angle = current["angle"]
    for prop in ("position", "rotation"):
        motion = current["motion"]
        if prop not in motion:
            continue
        expr, value = motion[prop]
        if expr or isinstance(value, list) and value and isinstance(value[0], list):
            continue
        if prop == "position" and not same(value[:2], [0, 0]):
            a = math.radians(current["angle"])
            delta[0] += value[0] * math.cos(a) - value[1] * math.sin(a)
            delta[1] += value[0] * math.sin(a) + value[1] * math.cos(a)
            reset.append(prop)
        if prop == "rotation" and not same(value, 0):
            angle += value
            reset.append(prop)
    if (
        same(delta, [0, 0])
        and same(angle, old["angle"])
        and not reset
        and not {"width", "height"}.intersection(patch)
    ):
        return {}, []
    require(n["parent"] and host_node, "Do not move the root board in AE")
    b = n["b"]

    def offset(theta, box):
        a = math.radians(theta)
        return (
            box["width"] * math.cos(a) / 2 - box["height"] * math.sin(a) / 2,
            box["width"] * math.sin(a) / 2 + box["height"] * math.cos(a) / 2,
        )

    start, end = offset(old["angle"], b), offset(angle, {**b, **patch})
    values = {k: round(b[k] + delta[j] + start[j] - end[j], 4) for j, k in enumerate(("x", "y"))}
    values = {k: v for k, v in values.items() if not same(v, b[k])}
    if not same(angle, old["angle"]):
        values["rotation"] = -round(angle, 4)
    return values, reset


def styles(n, prev, live):
    """Extract only reversible style edits. Any other managed graphics change is a conflict."""
    result = {}
    key = n["id"]
    if "text" in prev:
        a, b = {"align": n.get("align", "left"), **prev["text"]}, live["text"]
        require(0.1 <= b["size"] <= 1296, "Check text style at " + key)
        require(not b.get("animated"), "Animated source text at " + key)
        require(
            b.get("align", "left") in ("left", "center", "right"), "Unsupported justification at " + key
        )
        require(not b.get("autoLeading"), "Use explicit leading in AE: " + key)
        require(a["post"] == b["post"], "Set the font family and weight in Pen: " + key)
        for src, dest in (("content", "content"), ("size", "fontSize"), ("align", "textAlign")):
            if src in a and src in b and not same(a[src], b[src]):
                result[dest] = b[src]
        if "content" in result:
            require(
                result["content"].strip() and "\x00" not in result["content"], "Empty text at " + key
            )
        if not same(a["color"], b["color"]):
            result["rgb"] = b["color"]
        resized = not same(a["size"], b["size"])
        if not same(a["tracking"], b["tracking"]) or (resized and b["tracking"]):
            result["letterSpacing"] = round(b["tracking"] * b["size"] / 1000, 4)
        if resized or not same(a["leading"], b["leading"]):
            require(0.1 <= b["leading"] / b["size"] <= 12, "Check line height at " + key)
            result["lineHeight"] = round(b["leading"] / b["size"], 5)
    old = copy.deepcopy(prev.get("graphics"))
    actual = live.get("graphics")
    if old is not None and not same(old, actual):
        require(
            not n.get("art")
            and not n.get("ramp")
            and n.get("kind") in ("group", "rectangle", "ellipse", "path"),
            "Return only supported managed fills: " + key,
        )
        slot = 1 if n["kind"] == "group" else 0
        require(
            old[slot] and actual[slot] and len(old[slot]) == len(actual[slot]),
            "Changed vector structure at " + key,
        )
        for j, attr in enumerate(old[slot]):
            if not isinstance(attr, list) or len(attr) != 4 or same(attr, actual[slot][j]):
                continue
            field = attr[0]
            token = {
                "ADBE Vector Fill Color": "rgb",
                "ADBE Vector Rect Roundness": "cornerRadius",
                "ADBE Vector Rect Size": "size",
                "ADBE Vector Ellipse Size": "size",
            }.get(field)
            value = actual[slot][j]
            require(
                token
                and isinstance(value, list)
                and len(value) == 4
                and value[0] == field
                and value[2:] == [0, ""],
                "Unsupported vector edit: " + key + " / " + field,
            )
            if token == "rgb":
                require(n.get("fill"), "Set a fill in Pen first: " + key)
                result[token] = value[1]
            elif token == "size":
                require(n["kind"] in ("rectangle", "ellipse"), "Resize containers in Pen: " + key)
                require(min(value[1]) > 0, "Empty shape at " + key)
                result.update(
                    width=round(value[1][0] + n["inset"], 4), height=round(value[1][1] + n["inset"], 4)
                )
            else:
                result[token] = round(value[1] + n["inset"] / 2, 4)
            attr[1] = value[1]
        require(same(old, actual), "Unsupported mask, material or path edit: " + key)
    if not same(prev["opacity"], live["opacity"]):
        factor = int(n["fill"][6:], 16) / 255 if n["kind"] == "text" else 1
        require(
            factor and n["kind"] != "image" and 0 <= live["opacity"] <= factor * 100 + 0.001,
            "Opacity outside supported range at " + key,
        )
        result["opacity"] = round(live["opacity"] / 100 / factor, 6)
    return result


def reconcile(doc, layout, scene, evidence, actual, snapshot=None):
    """Merge AE edits against the saved Pen source. Keep independent Pen edits."""
    require(
        evidence["board"] == actual["board"] and scene["revision"] == actual["revision"],
        "Unrelated AE composition",
    )
    merged = copy.deepcopy(doc)
    _, now = index_board(merged, scene["board"])
    source = flat(merged)
    masters = flat(snapshot) if snapshot else {}
    original = {n["id"]: n for n in layout["nodes"]}
    originals = {n["id"]: n for n in layout.get("resolved", layout["nodes"])}
    items = {n["id"]: n for n in scene["nodes"]}
    old = {x["id"]: x for x in evidence["layers"]}
    live = {x["id"]: x for x in actual["layers"]}
    require(len(live) == len(actual["layers"]) and old.keys() == live.keys(), "Unmatched AE layers")
    conflicts = []
    edits = []
    accepted = []
    for key, n in items.items():
        prev, row = old[key], live[key]
        require(
            all(
                same(prev[k], row[k]) for k in ("layer", "base", "parent", "anchor", "enabled", "skin")
            ),
            "Check protected AE identity or anchor: " + key,
        )
        patch = styles(n, prev, row)
        geo, reset = shifts(n, prev, row, items.get(n["parent"]), patch)
        patch.update(geo)
        if not patch and not reset:
            continue
        path = n.get("origin", key)
        main, _, leaf = path.partition("/")
        if (
            main not in now
            or now[main]["parent"] != original[main]["parent"]
            or now[main]["type"] != original[main]["type"]
        ):
            conflicts.append(path + " · parent or deletion")
            continue
        before = original[main]
        after = source[main]
        if leaf:
            require(
                after.get("ref") == before.get("ref") and before.get("type") == "ref",
                "Component changed: " + path,
            )
            require(
                set(patch) <= {"content", "fontSize", "rgb", "textAlign", "letterSpacing", "lineHeight"}
                and n["kind"] == "text",
                "Move instances or edit component geometry in Pen: " + path,
            )
            if snapshot:
                for ref in [before["ref"], *leaf.split("/")]:
                    if ref in masters:
                        require(
                            same(masters[ref], source.get(ref)), "Component master changed: " + path
                        )
            before = before.get("descendants", {}).get(leaf, {})
            after = after.setdefault("descendants", {}).setdefault(leaf, {})
            require("type" not in after, "Replaced instance content at " + path)
        if geo:
            parent = originals.get(n["parent"], {})
            if n["parent"] in original:
                require(
                    original[n["parent"]].get("layout") == now[n["parent"]].get("layout"),
                    "Changed parent layout at " + path,
                )
            require(
                (
                    parent.get("layout") == "none"
                    or parent.get("type") == "group"
                    or originals[key].get("layoutPosition") == "absolute"
                )
                and not leaf,
                "Move auto-layout children in Pen: " + path,
            )
        if "rgb" in patch:
            colour = before.get("fill", originals[key].get("fill"))
            patch["fill"] = replace_colour(colour, patch.pop("rgb"), n["fill"][6:])
        for field, value in patch.items():
            first, second = before.get(field), after.get(field)
            if (
                (isinstance(originals[key].get(field), str) and originals[key][field].startswith("$"))
                or str(first).startswith("$")
                or not same(first, second)
                and not same(value, second)
            ):
                conflicts.append(path + "." + field)
            else:
                after[field] = value
        edits.append(dict(id=key, origin=path, fields=list(patch), consume=reset))
        accepted.append(row)
    require(not conflicts, "Pen 与 AE 同时修改 · " + ", ".join(conflicts[:16]))
    return merged, edits, accepted


def receipt_path(path):
    return host.safe(path.parent / "核验" / ("return-" + digest(path.name)[:24] + ".json"))


def _checked_value(value, scope=None):
    """Ignore JSON number formatting, but preserve subpixels and variable dependencies."""
    if isinstance(value, dict):
        return {k: _checked_value(v, scope) for k, v in value.items()}
    if isinstance(value, list):
        return [_checked_value(v, scope) for v in value]
    if scope and isinstance(value, str) and value.startswith("$"):
        return [value, scope]
    return int(value) if isinstance(value, float) and value.is_integer() else value


def _return_checks(doc, board, edits):
    """Bind the returned fields to their source nodes, including local transform space."""
    _, nodes = index_board(doc, board)
    checks = {}
    geometry = ("x", "y", "width", "height", "rotation")
    space = geometry + (
        "layout", "layoutPosition", "padding", "gap", "alignItems", "justifyContent", "theme"
    )
    # Aliases may depend on other variables. Include the full scope only for variable-backed fields.
    scope = digest(_checked_value([doc.get("variables"), doc.get("themes")]))
    for edit in edits:
        origin = edit["origin"]
        main, _, leaf = origin.partition("/")
        require(main in nodes, "回传节点已移除，请重新回传 · " + origin)
        node = nodes[main]
        values = node
        if leaf:
            values = node.get("descendants", {}).get(leaf, {})
            require("type" not in values, "回传实例已替换，请重新回传 · " + origin)
        patch = {field: values.get(field) for field in edit["fields"]}
        moved = edit["consume"] or set(geometry).intersection(patch)
        chain = []
        while node:
            identity = [node["id"], node["type"], node.get("ref")]
            if moved:
                identity.append({k: node[k] for k in space if k in node})
            chain.append(identity)
            node = nodes.get(node["parent"])
        checks[edit["id"]] = digest(_checked_value([edit, patch, chain], scope))
    return checks


def write_copy(path, raw, merged, edits, accepted, scene, evidence):
    root = path.parent
    tag = scene["revision"]
    require(path.read_bytes() == raw, "Save the changed Pen document and retry")
    if not edits:
        return None
    key = secrets.token_hex(4)
    dest = host.safe(root / ("Pen-from-AE-" + tag + "-" + key + ".pen"))
    record = receipt_path(dest)
    text = json.dumps(merged, indent=2, ensure_ascii=False, allow_nan=False)
    payload = dict(
        board=scene["board"],
        previous=tag,
        target=dest.name,
        origin=hashlib.sha256(raw).hexdigest(),
        returned=hashlib.sha256(text.encode()).hexdigest(),
        checks=_return_checks(merged, scene["board"], edits),
        evidence=digest(evidence),
        edits=edits,
        layers=accepted,
    )
    require(not dest.exists() and not record.exists(), "Return destination exists")
    write_new(record, json.dumps(payload, ensure_ascii=False, indent=1, allow_nan=False))
    write_new(dest, text)
    return dest


def receipt(path, scene, proof, history, selected_board=None, *, raw=None):
    target = receipt_path(path)
    if not target.exists():
        require(
            not re.fullmatch(r"Pen-from-AE-V[0-9]{2}-[a-f0-9]{8}\.pen", path.name, re.IGNORECASE),
            "Missing handback receipt. Keep the original filename and its 核验 folder.",
        )
        return None
    record = load(target)
    # A handback contains the entire document. Its motion belongs to one board only.
    if selected_board and record["board"] != selected_board:
        require(record["target"] == path.name, "Unrelated return copy")
        return None
    require(
        scene and record["target"] == path.name and record["board"] == scene["board"],
        "Unrelated return copy",
    )
    cursor = scene["revision"]
    seen = set()
    while cursor:
        require(cursor not in seen and cursor in history, "Damaged revision lineage")
        seen.add(cursor)
        if history[cursor].get("accepted") == path.name:
            return None
        cursor = history[cursor]["previous"]
    require(
        record["previous"] == scene["revision"] and record["evidence"] == digest(proof),
        "The AE revision changed. Make a fresh return copy.",
    )
    # Validate the same snapshot that the caller will capture, only on first adoption.
    if raw is None:
        raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != record.get("returned"):
        expected = record.get("checks")
        require(expected, "回传副本已修改，旧版回执无法核对字段。请重新从 AE 回传。")
        actual = _return_checks(json.loads(raw), scene["board"], record["edits"])
        changed = [e["origin"] for e in record["edits"] if actual[e["id"]] != expected.get(e["id"])]
        require(
            actual == expected,
            "回传字段或坐标已变，请保留现有改稿并重新从 AE 回传 · " + ", ".join(changed[:16]),
        )
    return record
