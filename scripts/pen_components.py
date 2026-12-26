"""Expand saved, same-document Pen components and variables without executing document code."""
import math

from pen_artwork import index_board
from pen_bridge import require
from pen_scene import KEY, asset_path


_RESERVED = {"art", "instance", "bounds", "parent", "origin", "hasChildren", "localWrappedText",
             "localStrokeLayout", "media", "checksum", "localDirect", "localProof"}
_REF_FIELDS = {"type", "id", "ref", "variant", "descendants", "reusable", "theme"}


def _children(node):
    children = node.get("children", [])
    require(isinstance(children, list) and all(isinstance(n, dict) for n in children), "组件子节点格式错误")
    return children


def _axis_values(value):
    require(isinstance(value, dict) and all(isinstance(v, str) for v in value.values()), "主题或变体格式错误")
    return value


def _variable(name, variables, theme, chain=()):
    key = name[1:]
    require(key not in chain and len(chain) < 64, "变量循环或过深 " + name)
    entry = variables.get(key)
    require(isinstance(entry, dict), "找不到本地变量 " + name)
    kind, value = entry.get("type"), entry.get("value")
    if isinstance(value, list):
        # Theme entries are ordered. A later matching entry replaces an earlier default.
        chosen = None
        for row in value:
            require(isinstance(row, dict) and "value" in row, "变量缺少值 " + name)
            selector = _axis_values(row.get("theme", {}))
            if all(theme.get(axis) == v for axis, v in selector.items()):
                chosen = row["value"]
        value = chosen
    if isinstance(value, str) and value.startswith("$"):
        value, inherited = _variable(value, variables, theme, chain + (key,))
        require(kind == inherited, "变量别名类型不一致 " + name)
    valid = ((kind in ("color", "string") and isinstance(value, str))
             or (kind == "boolean" and type(value) is bool)
             or (kind == "number" and type(value) in (int, float) and math.isfinite(value)))
    require(valid, "变量类型或主题值不正确 " + name)
    return value, kind


def _resolve(value, variables, theme, field):
    if isinstance(value, dict):
        return {k: _resolve(v, variables, theme, k) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve(v, variables, theme, field) for v in value]
    if isinstance(value, str) and value.startswith("$") and field != "name":
        value, kind = _variable(value, variables, theme)
        if field in ("innerRadius", "opacity") and kind == "number":
            require(0 <= value <= 100, "百分比变量超出范围")
            value /= 100
    if field == "url":
        asset_path(value)
    return value


def _merge(base, overlay):
    """A typed override replaces the target. A properties-only override keeps the target ID."""
    require(isinstance(overlay, dict) and not _RESERVED.intersection(overlay), "无效的组件属性覆盖")
    if "type" in overlay:
        return dict(overlay, id=base["id"])
    require("id" not in overlay, "覆盖不能改写组件 ID")
    merged = {**base, **overlay}
    if "descendants" in overlay and "descendants" in base:
        inner, outer = base["descendants"], overlay["descendants"]
        require(isinstance(inner, dict) and isinstance(outer, dict), "嵌套组件覆盖格式错误")
        combined = dict(inner)
        for key, patch in outer.items():
            require(isinstance(patch, dict) and isinstance(inner.get(key, {}), dict), "嵌套覆盖需要属性对象")
            combined[key] = patch if "type" in patch else {**inner.get(key, {}), **patch}
        merged["descendants"] = combined
    return merged


def _variant(master, selection, sets):
    group = master if master["type"] == "variants" else sets.get(master["id"])
    if group is None:
        require(not selection, "组件没有可选变体 " + master["id"])
        return master
    if master is not group and not selection:
        return master
    dimensions = group.get("reusable", {})
    if isinstance(dimensions, dict):
        defaults = {}
        for key, choices in dimensions.items():
            require(isinstance(choices, list) and choices and all(isinstance(v, str) for v in choices),
                    "变体轴缺少默认值 " + key)
            require(key not in selection or selection[key] in choices, "变体轴没有匹配值 " + key)
            defaults[key] = choices[0]
        selection = {**defaults, **selection}
    for choice in _children(group):
        axes = _axis_values(choice.get("reusable"))
        if all(axes.get(k) == v for k, v in selection.items()):
            return choice
    raise ValueError("找不到相符的组件变体 " + group["id"])


def expand(doc, board_id):
    """Return a fresh tree. Only an instance introduces a namespace in Pen's ID paths."""
    board, _ = index_board(doc, board_id)
    themes, variables = doc.get("themes", {}), doc.get("variables", {})
    require(isinstance(themes, dict) and isinstance(variables, dict), "设计稿变量或主题格式错误")
    defaults = {}
    for axis, values in themes.items():
        require(isinstance(values, list) and values and all(isinstance(v, str) for v in values),
                "主题需要有效的默认值 " + axis)
        defaults[axis] = values[0]

    def scoped(theme, node):
        overrides = _axis_values(node.get("theme", {}))
        require(all(v in themes.get(k, []) for k, v in overrides.items()), "无法识别节点主题")
        return {**theme, **overrides}

    masters, sets = {}, {}

    def register(node, owner=None, depth=0):
        require(depth <= 64, "组件库嵌套过深")
        key = node.get("id")
        if node.get("type") == "variants" or node.get("reusable") is True or isinstance(node.get("reusable"), dict):
            require(isinstance(key, str) and KEY.fullmatch(key) and key not in masters,
                    "组件 ID 错误或重复")
            masters[key] = node
            if owner is not None and owner.get("type") == "variants":
                sets[key] = owner
        for child in _children(node):
            register(child, node, depth + 1)

    register(doc)
    root = None
    for top in _children(doc):
        page = top.get("type") == "page"
        for child in (_children(top) if page else [top]):
            if child.get("id") == board and child.get("type") == "frame":
                root = child
                theme = scoped(scoped(defaults, doc), top) if page else scoped(defaults, doc)
    require(root is not None, "未找到所选画板")
    seen, patches = set(), {}

    def visit(node, prefix, theme, stack, depth):
        key = node.get("id")
        require(isinstance(key, str) and KEY.fullmatch(key), "无效的组件子节点 ID")
        path = prefix + key
        require(path not in seen and len(path) <= 1600, "组件路径重复或过长 " + path)
        require(depth <= 32 and len(seen) < 4096, "组件展开后超过图层或层级限制")
        seen.add(path)
        if path in patches:
            node = _merge(node, patches.pop(path))
        child_prefix = prefix
        while node.get("type") == "ref":
            target = node.get("ref")
            require(isinstance(target, str) and target in masters, "未找到本文件中的主组件 " + path)
            require(target not in stack and len(stack) < 32, "组件循环或嵌套过深 " + path)
            stack = stack + (target,)
            require(not _RESERVED.intersection(node), "实例包含保留字段 " + path)
            selection = _axis_values(_resolve(node.get("variant", {}), variables, scoped(theme, node), "variant"))
            master = _variant(masters[target], selection, sets)
            overrides = node.get("descendants", {})
            require(isinstance(overrides, dict), "组件覆盖格式错误 " + path)
            for leaf, fields in overrides.items():
                require(len(leaf) <= 1600 and all(KEY.fullmatch(k) for k in leaf.split("/")) and isinstance(fields, dict),
                        "无效的组件覆盖 " + path)
                address = path + "/" + leaf
                # Outer overrides were registered first and win over nested defaults.
                outer = patches.get(address, {})
                patches[address] = outer if "type" in outer else {**fields, **outer}
            require(len(patches) <= 4096, "组件覆盖数量过多")
            props = {k: v for k, v in node.items() if k not in _REF_FIELDS}
            # A master's canvas coordinates are unrelated to the instance's position.
            node = {**master, **props, "id": key, "x": props.get("x", 0), "y": props.get("y", 0),
                    "theme": {**_axis_values(master.get("theme", {})), **_axis_values(node.get("theme", {}))}}
            node.pop("reusable", None)
            if "children" not in props:
                child_prefix = path + "/"
        require(not _RESERVED.intersection(node), "节点包含保留字段 " + path)
        require(not any(k in node for k in ("ref", "descendants")), "组件属性没有对应的实例 " + path)
        require(node.get("type") in ("frame", "group", "rectangle", "ellipse", "text", "path", "icon", "polygon"),
                "不支持的本地组件类型 " + path)
        theme = scoped(theme, node)
        result = {k: _resolve(v, variables, theme, k) for k, v in node.items()
                  if k not in ("id", "children", "metadata", "slot", "theme", "reusable")}
        result["id"] = path
        if result.get("type") == "text":
            result.setdefault("fontWeight", "normal")
        if "children" in node:
            result["children"] = [visit(n, child_prefix, theme, stack, depth + 1) for n in _children(node)]
        return result

    result = visit(root, "", theme, (), 0)
    require(not patches, "组件覆盖目标不存在 " + next(iter(patches), ""))
    return result
