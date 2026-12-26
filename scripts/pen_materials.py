"""Translate free-canvas materials. Keep all type and child nodes separate."""

import math

from pen_bridge import require
from pen_paths import convert
from pen_scene import num, paint

SUPPORTED = {"frame", "group", "rectangle", "ellipse", "path", "text", "polygon", "icon"}


def enabled(x):
    items = x if isinstance(x, list) else [x]
    return [t for t in items if t is not None and (not isinstance(t, dict) or t.get("enabled", True))]


def validate(n, expanded=False):
    key = n.get("id", "?")
    require(
        n.get("type") in SUPPORTED or (not expanded and n.get("type") == "ref"),
        "Unsupported node: " + str(key),
    )
    require(
        not any(n.get(k) for k in ("mask", "flipX", "flipY", "rotation3D"))
        and n.get("blendMode", "normal") in ("normal", "pass_through"),
        "Unsupported transform, mask or blending: " + key,
    )
    for item in enabled(n.get("fill")) + enabled(n.get("stroke")) + enabled(n.get("effect")):
        if isinstance(item, dict):
            require(item.get("blendMode", "normal") == "normal", "Isolate blending at " + key)
    if expanded:
        require(
            n["type"] != "text" or isinstance(n.get("content"), str),
            "Keep type editable: split styled runs at " + key,
        )


def ramp(gradient, b, key):
    """Two opaque, vertical linear stops use AE Ramp. Other paints use an isolated skin."""
    stops = gradient.get("colors", [])
    a = gradient.get("rotation", 0) % 360
    if gradient.get("gradientType", "linear") != "linear" or a not in (0, 180) or len(stops) != 2:
        return
    center = gradient.get("center", {}).get("y", 0.5)
    length = gradient.get("size", {}).get("height", 1)
    points = []
    for stop in stops:
        color = paint(stop["color"], key)
        if not color.endswith("FF") or gradient.get("opacity", 1) != 1:
            return
        y = (center - 0.5 + (1 if a == 180 else -1) * length * (stop["position"] - 0.5)) * b["height"]
        points.append([0, num(y, "ramp offset"), color])
    if abs(points[0][1] - points[1][1]) > 0.01:
        return points


def paint_type(fill):
    return fill.get("type") if isinstance(fill, dict) else "color"


def fallback(n):
    typ = n["type"]
    items = enabled(n.get("fill"))
    line = enabled(n.get("stroke"))
    gradient = items[0] if len(items) == 1 and paint_type(items[0]) == "gradient" else None
    if (
        typ in ("polygon", "icon")
        or typ == "ellipse"
        and (n.get("startAngle") or n.get("sweepAngle", 360) != 360 or n.get("innerRadius"))
    ):
        return "outline"
    if isinstance(n.get("cornerRadius"), list) or isinstance(n.get("strokeWidth"), dict):
        return "corners / borders"
    if (
        n.get("strokeDash")
        or n.get("strokeDashPattern")
        or len(line) > 1
        or any(paint_type(v) != "color" for v in line)
    ):
        return "stroke"
    if len(items) > 1:
        return "paint stack"
    if any(e["type"] == "shadow" and e.get("shadowType") == "inner" for e in enabled(n.get("effect"))):
        return "inner shadow"
    if gradient:
        if (
            typ in ("rectangle", "frame", "ellipse", "path")
            and not line
            and ramp(gradient, n.get("bounds", {"height": 100}), n["id"])
        ):
            return None
        return "gradient"
    if items and paint_type(items[0]) == "image":
        if (
            typ not in ("rectangle", "frame")
            or line
            or items[0].get("transform")
            or n.get("hasChildren")
            or items[0].get("mode", "cover") not in ("cover", "contain", "stretch")
        ):
            return "image fill"
    elif items and paint_type(items[0]) != "color":
        return "paint"
    if typ == "path" and line and n.get("strokeAlignment", "center") != "center":
        return "edge alignment"


def effects(n):
    key = n["id"]
    values = {}
    for e in enabled(n.get("effect")):
        role = e["type"]
        if role == "glass":
            require(
                "background_blur" not in values
                and n["type"] in ("frame", "rectangle", "ellipse")
                and not isinstance(n.get("cornerRadius"), list),
                "Unsupported glass bounds: " + key,
            )
            values["background_blur"] = num(e.get("blur", 12), "glass blur", 0, 1000)
            values["glassTint"] = paint(e.get("tint", "#ffffff16"), key)
            continue
        if role == "shadow" and e.get("shadowType") == "inner":
            continue
        require(
            role not in values and role in ("shadow", "blur", "background_blur"),
            "Unsupported or duplicate effect: " + key + " / " + role,
        )
        if role == "shadow":
            offset = e.get("offset", {})
            x, y = num(offset.get("x", 0), "shadow x"), num(offset.get("y", 0), "shadow y")
            values[role] = dict(
                distance=num(math.hypot(x, y), "shadow distance", 0, 1000),
                angle=math.degrees(math.atan2(x, -y)) % 360,
                color=paint(e.get("color", "#00000080"), key),
                softness=num(e.get("blur", 0), "shadow blur", 0, 1000),
            )
        else:
            if role == "background_blur":
                require(
                    n["type"] in ("frame", "rectangle", "ellipse")
                    and not isinstance(n.get("cornerRadius"), list),
                    "Use a rounded rectangle or ellipse for a backdrop: " + key,
                )
            values[role] = num(e.get("radius", 0), "blur radius", 0, 1000)
    require(not (n.get("hasChildren") and "blur" in values), "Isolate blurred contents: " + key)
    if n["type"] in ("frame", "group") and "shadow" in values:
        require(n.get("fill") or n.get("stroke"), "Give the shadow a container shape: " + key)
    return values


def listing(nodes):
    preview = {
        "instances": [],
        "localPNG": [],
        "masks": [],
        "materials": [],
        "paths": [],
        "approximate": [],
    }
    for n in nodes:
        validate(n)
        key = n.get("origin", n["id"])
        if n["type"] == "ref" or n.get("instance"):
            preview["instances"].append(key)
        if n["type"] == "path":
            preview["paths"].append(key)
        if (
            n.get("clip")
            and n.get("parent")
            or n.get("cornerRadius")
            and any(paint_type(p) == "image" for p in enabled(n.get("fill")))
        ):
            preview["masks"].append(key)
        if enabled(n.get("effect")):
            preview["materials"].append(key)
            if any(
                e.get("type") in ("glass", "shadow", "background_blur", "blur")
                for e in enabled(n.get("effect"))
                if isinstance(e, dict)
            ):
                preview["approximate"].append(key)
        if n.get("art") or fallback(n):
            preview["localPNG"].append(key)
    return preview


def summary(value):
    out = "组件 %d · 路径 %d · 遮罩 %d · 效果 %d · 局部 PNG %d" % tuple(
        len(value[k]) for k in ("instances", "paths", "masks", "materials", "localPNG")
    )
    if value["localPNG"]:
        out += "\n局部外观图层  " + "、".join(value["localPNG"])[:260]
    if value.get("approximate"):
        out += "\n近似效果  " + "、".join(value["approximate"])[:230]
    return out


def prepare(n):
    """Return conservative native inputs plus separately owned appearance channels."""
    validate(n, True)
    kind = n["type"]
    b = n["bounds"]
    extra = dict(origin=n.get("origin", n["id"]), fx=effects(n))
    clean = {k: v for k, v in n.items() if k not in ("effect", "clip", "art")}
    reason = fallback(n)
    if n.get("clip"):
        require(
            kind == "frame" and not isinstance(n.get("cornerRadius"), list),
            "Only uniform frame corners can clip children: " + n["id"],
        )
        extra["clip"] = True
    if reason:
        require(
            kind not in ("text", "group") and n.get("art"),
            "Cannot rasterize text or missing isolated art: " + n["id"],
        )
        extra["art"] = n["art"]
        clean.update(
            fill=None, stroke=None, innerRadius=0, startAngle=0, sweepAngle=360, strokeDashPattern=None
        )
        if isinstance(clean.get("cornerRadius"), list):
            clean["cornerRadius"] = 0
        if kind in ("polygon", "icon"):
            clean["type"] = "rectangle"
    else:
        fills = enabled(n.get("fill"))
        if len(fills) == 1 and paint_type(fills[0]) == "gradient":
            extra["ramp"] = ramp(fills[0], b, n["id"])
            clean["fill"] = "#FFFFFF"
    if kind == "path":
        clean["type"] = "rectangle"
        clean["strokeAlignment"] = "center"
        extra.update(
            kind="path",
            paths=convert(n["geometry"], n.get("viewBox"), b["width"], b["height"]),
            rule=2 if n.get("fillRule") == "evenodd" else 1,
            cap={"round": 2, "square": 3}.get(n.get("strokeLinecap"), 1),
            join={"round": 2, "bevel": 3}.get(n.get("strokeLinejoin"), 1),
        )
    if extra["fx"].get("glassTint") and not clean.get("fill") and not reason:
        clean["fill"] = "#" + extra["fx"]["glassTint"]
    return clean, extra
