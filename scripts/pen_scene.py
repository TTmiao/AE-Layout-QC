"""Translate Pen's measured local bounds to independent, editable AE nodes.

This module is portable. It never launches an application or evaluates a document.
"""

import json
import math
import re
from collections import defaultdict
from hashlib import sha256
from pathlib import PureWindowsPath

from pen_bridge import require

KEY = re.compile(r"[A-Za-z0-9_-]{1,128}")
CONTAINERS = {"frame", "group"}
PRIMITIVES = {"rectangle", "ellipse"}
EFFECT_FIELDS = ("effect", "flipX", "flipY", "strokeDashPattern", "rotation3D")
WEIGHTS = {
    100: "Thin",
    200: "ExtraLight",
    300: "Light",
    400: "Regular",
    500: "Medium",
    600: "SemiBold",
    700: "Bold",
    800: "ExtraBold",
    900: "Black",
}


def digest(value):
    return sha256(
        json.dumps(
            value, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


def num(value, label, low=-1e6, high=1e6):
    require(
        type(value) in (int, float) and math.isfinite(value) and low <= value <= high,
        f"Invalid {label}: {str(value)[:48]}",
    )
    return value


def paint(value, label):
    opacity = 1
    if isinstance(value, list):
        enabled = [item for item in value if not isinstance(item, dict) or item.get("enabled", True)]
        require(len(enabled) <= 1, "Multiple paints at " + label)
        value = enabled[0] if enabled else None
    if isinstance(value, dict):
        if value.get("enabled", True) is False:
            return None
        require(
            value.get("blendMode", "normal") == "normal" and value.get("type") == "color",
            "Unsupported fill at " + label,
        )
        opacity = num(value.get("opacity", 1), "paint opacity", 0, 1)
        value = value.get("color")
    if value is None:
        return None
    require(
        isinstance(value, str)
        and re.fullmatch(r"#[0-9a-fA-F]{3,8}", value)
        and len(value) in (4, 5, 7, 9),
        "Use a resolved solid colour at " + label,
    )
    s = value[1:]
    if len(s) < 5:
        s = "".join(c * 2 for c in s)
    rgba = (s + "ff" if len(s) == 6 else s).upper()
    return rgba[:6] + "%02X" % round(int(rgba[6:], 16) * opacity)


def face(family, weight):
    weight = {"normal": 400, "bold": 700}.get(weight, weight)
    require(re.fullmatch(r"[0-9]{1,4}", str(weight)) and 1 <= int(weight) <= 1000,
            "Unsupported font weight")
    requested = int(weight)
    weight = min(WEIGHTS, key=lambda w: (abs(w - requested), w))
    name = WEIGHTS[weight]
    require(isinstance(family, str) and family and not family.startswith("$"), "Specify fontFamily")
    exact = {
        "Microsoft YaHei": {
            300: "MicrosoftYaHeiLight",
            400: "MicrosoftYaHei",
            700: "MicrosoftYaHei-Bold",
        },
        "Arial": {400: "ArialMT", 700: "Arial-BoldMT"},
        "Segoe UI": {400: "SegoeUI", 600: "SegoeUI-Semibold", 700: "SegoeUI-Bold"},
    }
    result = exact.get(family, {}).get(weight) or family.replace(" ", "") + "-" + name
    info = dict(post=result, family=family, style=name)
    if requested != weight:
        info["requestedWeight"] = requested
    return info


# A choice only applies to one family/style, not the whole project.
FONT_OPTIONS = {"inter": "Inter", "arial": "Arial", "yahei": "Microsoft YaHei"}


def font_key(info):
    return digest([info["family"], info["style"]])[:16]


def replacement(info, option):
    weight = next(w for w, style in WEIGHTS.items() if style == info["style"])
    if option != "inter":
        weight = 700 if weight >= 600 else 400
    return face(FONT_OPTIONS[option], weight)


def font_choices(value):
    if not value:
        return {}
    choices = {}
    for pair in value.split(","):
        key, _, option = pair.partition("=")
        require(re.fullmatch("[0-9a-f]{16}", key) and option in FONT_OPTIONS
                and key not in choices, "Invalid font mapping")
        choices[key] = option
    return choices


def apply_fonts(scene, choices):
    used = set()
    for node in scene["nodes"]:
        if node["kind"] != "text":
            continue
        original = node["face"]
        key = font_key(original)
        if key in choices:
            node["originalFace"] = original
            node["face"] = replacement(original, choices[key])
            used.add(key)
    require(used == set(choices), "字体清单已改变，请重新同步并核对字体。")


def font_notes(nodes):
    notes = []
    for n in nodes:
        if n["kind"] != "text":
            continue
        chosen = n["face"]
        src = n.get("originalFace", chosen)
        if src == chosen and "requestedWeight" not in src:
            continue
        note = (f"{src['family']} {src.get('requestedWeight', src['style'])} → "
                f"{chosen['family']} {chosen['style']}")
        if note not in notes:
            notes.append(note)
    return notes


def asset_path(url):
    require(
        isinstance(url, str) and url and not re.search(r"[:%?#\x00-\x1f]", url),
        "Choose a relative local PNG or JPEG",
    )
    path = PureWindowsPath(url)
    require(
        not path.anchor and ".." not in path.parts and path.suffix.lower() in (".png", ".jpg", ".jpeg"),
        "Unsupported image path",
    )
    return path.as_posix()


def media_index(assets):
    """Pen removes leading ./ and normalizes separators when resolving a file."""
    result = {}
    for url, checksum in assets.items():
        key = asset_path(url).casefold()
        require(key not in result or result[key] == checksum, "Ambiguous image alias: " + url)
        result[key] = checksum
    return result


def center(bounds, angle, parent=None):
    """Pen rotates counterclockwise about top left, AE clockwise about a pivot."""
    x, y = bounds["x"], bounds["y"]
    w, h = bounds["width"] / 2, bounds["height"] / 2
    if not parent:
        return [w, h]
    a = math.radians(angle)
    return [
        x + w * math.cos(a) - h * math.sin(a) - parent["width"] / 2,
        y + w * math.sin(a) + h * math.cos(a) - parent["height"] / 2,
    ]


def item(n, parent, assets):
    typ, key, b = n["type"], n["id"], n["bounds"]
    require(isinstance(key, str) and KEY.fullmatch(key), "Invalid layer ID")
    require(typ in CONTAINERS | PRIMITIVES | {"text"}, f"Unsupported {typ} at {key}")
    require(
        not any(n.get(k) for k in EFFECT_FIELDS)
        and n.get("blendMode", "normal") in ("normal", "pass_through"),
        "Unsupported appearance at " + key,
    )
    require(not n.get("clip") or parent is None, "Nested clipping at " + key)
    for k in ("x", "y", "width", "height"):
        num(b[k], k + " at " + key, 0.001 if k in ("width", "height") else -1e6)
    angle = -num(n.get("rotation", 0), "rotation")
    require(parent or not angle, "The top-level board cannot be rotated")
    alpha = num(n.get("opacity", 1), "opacity", 0, 1)
    require(type(n.get("enabled", True)) is bool, "Resolve visibility at " + key)
    out = dict(
        id=key,
        title=str(n.get("name") or key)[:120],
        parent=n["parent"],
        kind="group" if typ in CONTAINERS else typ,
        visible=n.get("enabled", True),
        b=b,
        pos=center(b, angle, parent),
        angle=angle,
        opacity=alpha * 100,
    )
    fill = n.get("fill")
    if isinstance(fill, list) and len(fill) == 1:
        fill = fill[0]
    image = isinstance(fill, dict) and fill.get("type") == "image" and fill.get("enabled", True)
    if image:
        require(
            typ in {"rectangle", "frame"}
            and not n.get("stroke")
            and not n.get("hasChildren")
            and not fill.get("transform")
            and fill.get("blendMode", "normal") == "normal",
            "Complex image at " + key,
        )
        url = asset_path(fill["url"])
        require(url.casefold() in assets, "Missing image at " + key)
        mode = fill.get("mode", "cover")
        require(mode in ("cover", "contain", "stretch"), "Image sizing at " + key)
        out.update(
            kind="image",
            url=url,
            checksum=assets[url.casefold()],
            fit=mode,
            radius=num(n.get("cornerRadius", 0), "image corner", 0),
        )
        out["opacity"] *= num(fill.get("opacity", 1), "image opacity", 0, 1)
        return out
    color = paint(fill, key)
    stroke = paint(n.get("stroke"), key)
    if typ == "text":
        text = n.get("localWrappedText", n.get("content"))
        require(
            isinstance(text, str) and text.strip() and "\0" not in text and color and not stroke,
            "Use plain, nonempty text at " + key,
        )
        require(
            not any(n.get(k) for k in ("underline", "strikethrough", "italic"))
            and n.get("fontStyle", "normal") == "normal",
            "Unsupported text style at " + key,
        )
        out.update(
            text=text.replace("\r\n", "\n").replace("\r", "\n"),
            face=face(n.get("fontFamily"), n.get("fontWeight", 400)),
            size=num(n["fontSize"], "fontSize", 0.1, 1296),
            spacing=num(n.get("letterSpacing", 0), "tracking"),
            leading=num(n.get("lineHeight", 1.2) or 1.2, "lineHeight", 0.1, 12),
            align=n.get("textAlign", "left"),
            vertical=n.get("textAlignVertical", "top"),
            flow=n.get("textGrowth", "auto"),
            fill=color,
        )
        require(
            out["align"] in ("left", "center", "right")
            and out["vertical"] in ("top", "middle", "bottom"),
            "Text alignment at " + key,
        )
        out["opacity"] *= int(color[6:], 16) / 255
        return out
    require(
        not n.get("innerRadius") and not n.get("startAngle") and n.get("sweepAngle", 360) == 360,
        "Partial ellipse at " + key,
    )
    width = num(n.get("strokeWidth", 1), "strokeWidth", 0) if stroke else 0
    alignment = n.get("strokeAlignment", "inner")
    require(alignment in ("inner", "center", "outer"), "Stroke alignment at " + key)
    inset = width * {"inner": 1, "center": 0, "outer": -1}[alignment]
    require(inset < min(b["width"], b["height"]), "Invalid stroke at " + key)
    radius = num(n.get("cornerRadius", 0), "cornerRadius", 0)
    out.update(fill=color, stroke=stroke, sw=width, inset=inset, radius=radius)
    return out


def compile_scene(data):
    """Build a back-to-front paint order and parent-relative geometry."""
    from pen_materials import prepare

    nodes = data.get("resolved", data["nodes"])
    keys = {n["id"] for n in nodes}
    root = data["board"]
    require(
        nodes
        and len(keys) == len(nodes)
        and nodes[0]["id"] == root
        and nodes[0]["type"] == "frame"
        and not nodes[0]["parent"],
        "Invalid root or duplicate ID",
    )
    groups = defaultdict(list)
    for n in nodes[1:]:
        groups[n["parent"]].append(n)
    by_id, result = {}, []
    media = media_index(data["assets"])

    def walk(n, depth):
        key = n["id"]
        require(depth <= 32, "Nesting exceeds 32 levels")
        source, extra = prepare(dict(n, hasChildren=bool(groups[key])))
        node = item(
            source,
            by_id[n["parent"]]["b"] if depth else None,
            media,
        )
        node.update(extra)
        if depth:
            parent = by_id[n["parent"]]
            node["clips"] = parent.get("clips", []) + (
                [
                    dict(
                        id=parent["id"],
                        w=parent["b"]["width"],
                        h=parent["b"]["height"],
                        r=parent["radius"],
                    )
                ]
                # Comp bounds already clip square roots, but not rounded roots.
                if parent.get("clip") and (parent["parent"] or parent["radius"] > 0)
                else []
            )
        require(not groups[key] or node["kind"] == "group", "Invalid children at " + key)
        by_id[key] = node
        if depth:
            node["visible"] &= by_id[n["parent"]]["visible"]
        result.append(node)
        children = groups[key]
        if n.get("layoutIncludeStroke") and n.get("stroke") and not n.get("localStrokeLayout"):
            require(not children, "Check stroke-dependent layout at " + key)
        for child in reversed(children) if n.get("layoutReversed") else children:
            walk(child, depth + 1)

    walk(nodes[0], 0)
    require(len(keys) == len(result), "Disconnected or cyclic layers")
    bounds = result[0]["b"]
    width, height = bounds["width"], bounds["height"]
    require(all(int(v) == v and 4 <= v <= 30000 for v in (width, height)), "Invalid artboard size")
    return dict(
        board=root,
        revision=data["revision"],
        source=data["source"],
        width=int(width),
        height=int(height),
        nodes=result,
        appearance=data.get("appearance", {}),
    )


def changes(before, after):
    """Summarise by stable identity, not layer name or text."""

    def index(nodes):
        slots, result = defaultdict(int), {}
        for node in nodes:
            parent = node["parent"]
            value = {k: v for k, v in node.items() if k not in ("bounds", "parent", "children")}
            result[node["id"]] = (parent, slots[parent], value)
            slots[parent] += 1
        return result

    a, b = index(before), index(after)
    return dict(
        added=[k for k in b if k not in a],
        removed=[k for k in a if k not in b],
        moved=[k for k in b if k in a and b[k][:2] != a[k][:2]],
        changed=[k for k in b if k in a and a[k][2] != b[k][2]],
    )


def pairs(entries):
    """Explicit old=new pairs. Do not infer identity from a title or position."""
    result = []
    for entry in entries or ():
        require(isinstance(entry, str) and entry.count("=") == 1, "Use oldID=newID for each mapping")
        a, b = (part.strip() for part in entry.split("="))
        require(KEY.fullmatch(a) and KEY.fullmatch(b) and a != b, "Invalid layer mapping")
        result.append([a, b])
    return result


def revision_plan(scene, prior=None, archive=(), bind=(), reuse=(), follow=False):
    active = {n["id"]: n for n in scene["nodes"]}
    former = {n["id"]: n for n in (prior or {}).get("nodes", [])}
    parked = {n["id"]: n for n in archive}
    require(not (former.keys() & parked.keys()), "Duplicate archived layer")
    previous = {**parked, **former}
    bindings, copies = pairs(bind), pairs(reuse)
    both = bindings + copies
    require(
        len({k for k, v in bindings}) == len(bindings) and len({v for k, v in both}) == len(both),
        "Each binding and new target must be unique",
    )
    rename = dict(bindings)
    for source, dest in both:
        require(
            source in previous and dest in active and dest not in previous,
            "Map an earlier layer to a new ID: " + source + "=" + dest,
        )
        require(
            source != scene.get("board") and dest != scene.get("board"), "Cannot rebind an artboard"
        )
        if source in rename:
            require(
                source not in active
                and rename[source] == dest
                and previous[source]["kind"] == active[dest]["kind"],
                "Rebind a missing ID of the same type: " + source,
            )
        else:
            require(source in former and source in active, "Reuse an active motion layer: " + source)

    def remap(n):
        row = dict(n, id=rename.get(n["id"], n["id"]), parent=rename.get(n["parent"], n["parent"]))
        if row.get("clips"):
            row["clips"] = [dict(c, id=rename.get(c["id"], c["id"])) for c in row["clips"]]
        return row

    earlier = {rename.get(k, k): remap(n) for k, n in previous.items()}
    cross = []
    for key, n in active.items():
        old = earlier.get(key)
        if not old:
            continue
        require(n["kind"] == old["kind"], "Node type changed at " + key)
        if n["parent"] != old["parent"]:
            cross.append(key)
    archived = {rename.get(i, i) for i in parked}
    plan = dict(
        restore=[k for k in active if k in archived],
        added=[k for k in active if k not in earlier],
        parked=[n for k, n in earlier.items() if k not in active],
    )
    if cross or both:
        plan.update(cross=cross, bindings=bindings, copies=copies, follow=bool(follow))
    return plan
