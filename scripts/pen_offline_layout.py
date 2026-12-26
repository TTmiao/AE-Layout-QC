"""Local Pen layout. Return parent-relative, unrotated boxes suitable for the AE scene."""
from functools import lru_cache
import math
import os
from pathlib import Path
import re
import unicodedata

from PIL import ImageFont

from pen_bridge import require
from pen_scene import num


_SIZING = re.compile(r"(fit_content|fill_container)(?:\((\d+(?:\.\d+)?)\))?")
_AXES = ("width", "height")
_OFFSETS = ("x", "y")


def _sizing(value, key):
    if isinstance(value, str):
        match = _SIZING.fullmatch(value)
        require(match, "无法识别尺寸 " + key)
        kind, fallback = match.groups()
        return kind, num(float(fallback or 0), key, 0)
    return "fixed", num(value, key, 0)


def _edges(value, key):
    if isinstance(value, dict):
        value = [value.get(side, 0) for side in ("top", "right", "bottom", "left")]
    if not isinstance(value, list):
        value = [value] * 4
    if len(value) == 2:
        value = value * 2
    require(len(value) == 4, "边距须为一个、两个或四个数 " + key)
    return [num(v, key) for v in value]


def _slug(name):
    return re.sub(r"[\s_-]", "", name.casefold())


@lru_cache(maxsize=1)
def _fonts():
    # Only enumerate local OS font directories. Never resolve a path supplied by a document.
    found = {}
    for var, rel in (("WINDIR", "Fonts"), ("LOCALAPPDATA", "Microsoft/Windows/Fonts")):
        base = os.environ.get(var)
        if not base or not Path(base).is_absolute() or base.startswith(("\\\\", "//")):
            continue
        folder = Path(base) / rel
        try:
            if not folder.is_dir() or folder.resolve() != folder:
                continue
            for path in sorted(folder.iterdir()):
                if path.suffix.lower() in (".ttc", ".ttf", ".otf"):
                    found[_slug(path.stem)] = path
        except OSError:
            continue
    return found


@lru_cache(maxsize=48)
def _font(family, weight, pixels):
    bold = weight >= 600
    family = _slug(family)
    alias = {
        "microsoftyahei": "msyhbd" if bold else "msyhl" if weight <= 300 else "msyh",
        "微软雅黑": "msyhbd" if bold else "msyh",
        "arial": "arialbd" if bold else "arial",
        "segoeui": "segoeuib" if bold else "segoeui",
    }
    stems = [alias.get(family), family + ("bold" if bold else "regular"), family + "vf", family]
    file = next((_fonts()[k] for k in stems if k in _fonts()), None)
    if not file:
        return None
    try:
        if file.resolve() != file:
            return None
        face = ImageFont.truetype(str(file), pixels)
        if _slug(file.stem).endswith("vf"):
            axes = face.get_variation_axes()
            face.set_variation_by_axes([
                min(a["maximum"], max(a["minimum"], weight)) if a["name"].lower() == b"weight"
                else a["default"] for a in axes
            ])
        return face
    except (OSError, ValueError, KeyError):
        return None


def _text_width(node, size):
    family = node.get("fontFamily", "")
    require(isinstance(family, str), "字体名格式错误 " + node["id"])
    weight = str(node.get("fontWeight", 400))
    weight = int(weight) if weight.isdecimal() and len(weight) <= 4 else (700 if weight == "bold" else 400)
    pixels = max(1, min(1024, round(size * 8)))
    font = _font(family, weight, pixels)
    if not font:
        node["localFontEstimate"] = True
    spacing = num(node.get("letterSpacing", 0), "字距")

    @lru_cache(maxsize=256)
    def length(text):
        if font:
            width = font.getlength(text) * size / pixels
        else:
            width = sum(0 if unicodedata.combining(c) else 1 if unicodedata.east_asian_width(c) in ("W", "F")
                        else .6 for c in text) * size
        return width + max(0, len(text) - 1) * spacing
    return length


def _wrap(text, width, length, key):
    """Wrap fixed-width point text on whole words when possible. Never change the saved field."""
    if not text or length(text) <= width:
        return [text]
    result = []
    start = 0
    # Grow the candidate prefix exponentially before bisection to avoid measuring a long
    # remainder repeatedly. Prefer whitespace for Latin runs and legal boundaries for CJK.
    while start < len(text):
        lo, hi = start, start + 1
        while hi <= len(text) and length(text[start:hi]) <= width:
            lo, hi = hi, start + 2 * (hi - start)
        hi = min(hi, len(text) + 1)
        while hi - lo > 1:
            pivot = (lo + hi) // 2
            if length(text[start:pivot]) <= width:
                lo = pivot
            else:
                hi = pivot
        require(lo > start, "文字框比单字窄 " + key)
        if lo < len(text):
            split = lo
            while split > start:
                before, after = text[split - 1], text[split]
                if before.isspace() or after.isspace():
                    break
                if (before not in "（【「『《“" and after not in "，。、：；！？）】」』》”"
                        and (ord(before) > 0x2fff or ord(after) > 0x2fff)):
                    break
                split -= 1
            if split > start:
                lo = split
        result.append(text[start:lo].rstrip())
        start = lo
        while start < len(text) and text[start] == " ":
            start += 1
        require(len(result) <= 4096, "自动换行超过上限 " + key)
    return result


class _Box:
    def __init__(self, node, owner):
        self.fields = {k: v for k, v in node.items() if k not in ("children", "parent")}
        self.key = node["id"]
        self.owner = owner
        self.children = []
        self.origin = [0, 0]
        self.in_flow = []
        self.position = [num(node.get(k, 0), k) for k in _OFFSETS]
        self.text = node["type"] == "text"
        flow = node.get("layout", "horizontal" if node["type"] == "frame" else "none")
        require(flow in ("horizontal", "vertical", "none"), "不支持此布局 " + self.key)
        self.axis = {"horizontal": 0, "vertical": 1, "none": None}[flow]
        require(node.get("layoutPosition", "auto") in ("auto", "absolute"), "布局定位错误 " + self.key)
        self.hidden = not node.get("enabled", True) or bool(owner and owner.hidden)
        self.active = bool(owner and owner.axis is not None and node.get("layoutPosition") != "absolute"
                           and node.get("enabled", True))
        self.gap = num(node.get("gap", 0), "gap")
        self.justify = node.get("justifyContent", "start")
        self.align = node.get("alignItems", "start")
        require(self.justify in ("start", "center", "end", "space_between", "space_around", "space_evenly")
                and self.align in ("start", "end", "center"), "不支持此对齐方式 " + self.key)
        self.angle = -math.radians(num(node.get("rotation", 0), "rotation"))
        self.padding = _edges(node.get("padding", 0), self.key)
        self.outside = [0] * 4
        if node.get("stroke") and (node.get("layoutIncludeStroke") or
                                    (self.active and owner.fields.get("layoutIncludeStroke"))):
            stroke = _edges(node.get("strokeWidth", 1), self.key)
            alignment = node.get("strokeAlignment", "inner")
            require(alignment in ("inner", "center", "outer"), "不支持此描边位置 " + self.key)
            factor = {"inner": 1, "center": .5, "outer": 0}[alignment]
            if node.get("layoutIncludeStroke"):
                self.padding = [p + s * factor for p, s in zip(self.padding, stroke)]
                self.fields["localStrokeLayout"] = True
            if self.active and owner.fields.get("layoutIncludeStroke"):
                self.outside = [s * (1 - factor) for s in stroke]
        self.kind, self.size = [], []
        for axis, key in enumerate(_AXES):
            spec = node.get(key, "fit_content")
            if self.text:
                growth = node.get("textGrowth", "auto")
                require(growth in ("auto", "fixed-width", "fixed-width-height"), "不支持此文字框 " + self.key)
                if growth == "auto" or axis == 1 and growth == "fixed-width":
                    spec = "fit_content"
            kind, value = _sizing(spec, self.key)
            if kind == "fill_container" and not self.active:
                kind = "fixed"
            elif kind == "fill_container":
                # The fallback is ignored inside a layout. Don't wrap text at that
                # temporary width before the parent has distributed its free space.
                value = 0
            if self.hidden and not value and kind != "fill_container":
                # A hidden node contributes no layout. Keep a valid, disabled AE
                # identity even if its saved fallback size is zero.
                value = 1
            require(not (self.active and kind == "fill_container" and self.angle),
                    "旋转对象请改用固定尺寸 " + self.key)
            self.kind.append(kind)
            self.size.append(value)
        self.fallback = self.size.copy()
        self.last_width = None

    def text_size(self):
        fixed_width = self.kind[0] != "fit_content"
        if fixed_width and self.size[0] <= 0:
            return
        if self.last_width == self.size[0]:
            return
        n = self.fields
        require(isinstance(n.get("content"), str), "请使用纯文本 " + self.key)
        require(len(n["content"]) <= 100000, "文字过长 " + self.key)
        size = num(n.get("fontSize"), "fontSize", .1, 1296)
        default = 1.3 if n.get("fontFamily") == "IBM Plex Mono" else 1.2
        leading = num(n.get("lineHeight") or default, "lineHeight", .1, 12)
        lines = n["content"].replace("\r\n", "\n").replace("\r", "\n").split("\n")
        length = _text_width(n, size)
        if fixed_width and not self.hidden:
            wrapped = [line for part in lines for line in _wrap(part, self.size[0], length, self.key)]
            if wrapped != lines:
                n["localWrappedText"] = "\n".join(wrapped)
            else:
                n.pop("localWrappedText", None)
            lines = wrapped
        elif not fixed_width:
            self.size[0] = max(1, math.ceil(max(map(length, lines))))
        if self.kind[1] == "fit_content":
            self.size[1] = max(1, math.floor(leading * size + .5)) * len(lines)
        self.last_width = self.size[0]

    def outer(self):
        """Return the axis-aligned extent and minimum relative to the unrotated pivot."""
        t, r, b, l = self.outside
        w, h = self.size[0] + l + r, self.size[1] + t + b
        if not self.angle:
            return (w, h), (-l, -t)
        c, s = math.cos(self.angle), math.sin(self.angle)
        x = -l*c + t*s + min(0, w*c) + min(0, -h*s)
        y = -l*s - t*c + min(0, w*s) + min(0, h*c)
        return (round(abs(w*c) + abs(h*s), 8), round(abs(w*s) + abs(h*c), 8)), (x, y)

    def inset(self, axis):
        return self.padding[1-axis] + self.padding[3-axis]

    def gap_total(self, count):
        return 0 if self.justify.startswith("space_") else max(0, count - 1) * self.gap

    def authored(self):
        c, s = math.cos(self.angle), math.sin(self.angle)
        x, y = self.origin
        return [self.position[0] + x*c - y*s, self.position[1] + x*s + y*c]

    def fit(self):
        if self.text:
            self.text_size()
            return
        for axis, kind in enumerate(self.kind):
            if kind != "fit_content":
                continue
            if self.fields["type"] == "group":
                exposed = [child for child in self.children if child.fields.get("enabled", True)]
                if exposed:
                    extents = [(c.authored()[axis] + c.outer()[1][axis], c.outer()[0][axis]) for c in exposed]
                    self.origin[axis] = min(start for start, length in extents)
                    self.size[axis] = max(start + length for start, length in extents) - self.origin[axis]
                continue
            terms = [child.outer()[0][axis] for child in self.in_flow if child.kind[axis] != "fill_container"]
            if terms:
                content = sum(terms) + self.gap_total(len(terms)) if axis == self.axis else max(terms)
                self.size[axis] = content + self.inset(axis)
            else:
                self.size[axis] = self.fallback[axis]

    def distribute(self):
        for axis in (0, 1):
            flexible = [child for child in self.in_flow if child.kind[axis] == "fill_container"]
            if not flexible:
                continue
            room = self.size[axis] - self.inset(axis)
            if axis == self.axis:
                room -= self.gap_total(len(self.in_flow))
                room -= sum(c.outer()[0][axis] for c in self.in_flow if c.kind[axis] != "fill_container")
                room /= len(flexible)
            for child in flexible:
                stroke = child.outside[1-axis] + child.outside[3-axis]
                child.size[axis] = max(1 if child.hidden else 0, room - stroke)

    def place(self):
        for child in self.children:
            if not child.active:
                child.pivot = [p - origin for p, origin in zip(child.authored(), self.origin)]
        if not self.in_flow:
            return
        main = self.axis
        cross = 1 - main
        count = len(self.in_flow)
        remaining = self.size[main] - self.inset(main) - self.gap_total(count)
        remaining -= sum(c.outer()[0][main] for c in self.in_flow)
        step = self.gap
        offset = 0
        if self.justify == "space_between":
            step = remaining / (count - 1) if count > 1 else 0
        elif self.justify == "space_around":
            step = remaining / count
            offset = step / 2
        elif self.justify == "space_evenly":
            offset = step = remaining / (count + 1)
        elif self.justify == "center":
            offset = remaining / 2
        elif self.justify == "end":
            offset = remaining
        cursor = self.padding[3 if main == 0 else 0] + offset
        for child in self.in_flow:
            extent, low = child.outer()
            free = self.size[cross] - self.inset(cross) - extent[cross]
            shift = free * {"start": 0, "center": .5, "end": 1}[self.align]
            child.pivot = [0, 0]
            child.pivot[main] = cursor - low[main]
            child.pivot[cross] = self.padding[3 if cross == 0 else 0] + shift - low[cross]
            cursor += extent[main] + step


def measure(tree):
    """Measure an expanded tree, emitting fields/owner/bounds/problem in source order.

    Intrinsic size flows up the tree. Remaining space flows down. A constrained text
    width can change its height, so repeat to a stable layout with a strict pass cap.
    """
    boxes, known = [], set()

    def collect(node, owner, depth):
        require(isinstance(node, dict) and isinstance(node.get("id"), str), "画板节点缺少 ID")
        require(depth <= 32 and len(boxes) < 4096 and node["id"] not in known, "层级或节点数量超限，或 ID 重复")
        require(not any(k in node for k in ("localStrokeLayout", "localWrappedText", "localFontEstimate")),
                "画板包含保留字段 " + node["id"])
        known.add(node["id"])
        box = _Box(node, owner)
        boxes.append(box)
        for child in node.get("children", []):
            nested = collect(child, box, depth + 1)
            box.children.append(nested)
            if nested.active:
                box.in_flow.append(nested)
        return box

    root = collect(tree, None, 0)
    require(not root.angle, "顶层画板不能旋转 " + root.key)
    for _ in range(68):
        previous = [tuple(b.size) for b in boxes]
        for box in reversed(boxes):
            box.fit()
        for box in boxes:
            box.distribute()
        if all(tuple(box.size) == before for box, before in zip(boxes, previous)):
            break
    else:
        raise ValueError("画板尺寸反复变化，请为相互依赖的容器指定固定尺寸")
    root.pivot = root.authored()
    rows = []
    for box in boxes:
        require(min(box.size) > 0, "缺少可用尺寸，请为节点指定宽高或回退值 " + box.key)
        box.place()
        bounds = dict(x=round(box.pivot[0], 8), y=round(box.pivot[1], 8),
                      width=box.size[0], height=box.size[1])
        rows.append((box.fields, box.owner.key if box.owner else None, bounds, None))
    return rows
