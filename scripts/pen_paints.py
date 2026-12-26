"""Rasterize a single saved Pen paint in memory. No text, children, effects on the backdrop or I/O beyond checked images."""
import hashlib
import io
import math

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from pen_bridge import require
from pen_materials import enabled, validate
from pen_paths import convert
from pen_scene import asset_path, media_index, num, paint
from pen_sync import safe


MAX_PIXELS = 16_777_216
SCALE = 2


def _rgba(value):
    color = paint(value, "local paint")
    require(color, "缺少有效颜色")
    return tuple(bytes.fromhex(color))


def _gradient(size, fill):
    kind = fill.get("gradientType", "linear")
    require(kind in ("linear", "radial", "angular"), "暂不支持此渐变类型")
    stops = fill.get("colors", [])
    require(isinstance(stops, list) and 2 <= len(stops) <= 256, "请检查渐变色标数量")
    positions = [num(s["position"], "stop", 0, 1) for s in stops]
    require(positions == sorted(positions), "渐变色标顺序有误")
    colors = np.asarray([_rgba(s["color"]) for s in stops], dtype=np.float64)
    translucent = np.any(colors[:, 3] != 255)
    if translucent:
        # Pen interpolates premultiplied colour. A transparent end stop must
        # not tint the visible side of an otherwise single-colour fade.
        colors[:, :3] *= colors[:, 3:4] / 255
    center = fill.get("center", {})
    extent = fill.get("size", {})
    cx, cy = (num(center.get(k, .5), "gradient center") for k in ("x", "y"))
    sx = 1 if kind == "linear" else num(extent.get("width", 1), "gradient width", 1e-6)
    sy = num(extent.get("height", 1), "gradient height", 1e-6)
    angle = math.radians(num(fill.get("rotation", 0), "gradient angle"))
    sin, cos = math.sin(angle), math.cos(angle)
    w, h = size
    x = (np.arange(w, dtype=np.float32) + .5) / w - cx
    result = Image.new("RGBA", size)
    # Interpolate in strips to bound working memory even for large boards.
    for start in range(0, h, 128):
        stop = min(h, start + 128)
        y = (np.arange(start, stop, dtype=np.float32)[:, None] + .5) / h - cy
        v = (sin * x + cos * y) / sy
        if kind == "linear":
            t = .5 - v
        else:
            u = (cos * x - sin * y) / sx
            t = 2 * np.hypot(u, v) if kind == "radial" else (np.arctan2(u, -v) / math.tau) % 1
        pixels = np.empty((stop - start, w, 4), dtype=np.uint8)
        for c in range(4):
            pixels[:, :, c] = np.rint(np.interp(t, positions, colors[:, c]))
        if translucent:
            alpha = np.maximum(pixels[:, :, 3:4], 1)
            pixels[:, :, :3] = np.rint(pixels[:, :, :3].astype(np.float32) * 255 / alpha)
        result.paste(Image.fromarray(pixels), (0, start))
    return result


def _crop(image, transform):
    """Normalize a saved image-space affine crop before applying contain/cover/stretch."""
    if transform is None:
        return image
    require(isinstance(transform, list) and len(transform) == 6, "请检查图片裁剪矩阵")
    a, b, c, d, tx, ty = [num(v, "crop matrix") for v in transform]
    if (a, b, c, d, tx, ty) == (1, 0, 0, 1, 0, 0):
        return image
    # Pen maps normalized source to crop. Pillow samples in the opposite direction.
    det = a*d - b*c
    require(abs(det) > 1e-10, "图片裁剪矩阵不可逆")
    ux, uy = d*image.width/det, -b*image.height/det
    vx, vy = -c*image.width/det, a*image.height/det
    x, y = -ux*tx - vx*ty, -uy*tx - vy*ty
    cw, ch = max(1, round(math.hypot(ux, uy))), max(1, round(math.hypot(vx, vy)))
    require(max(cw, ch) <= 32768 and cw*ch <= MAX_PIXELS*4 and max(abs(x), abs(y)) < 1e7,
            "图片裁剪范围超限")
    if b == c == 0 and a > 0 and d > 0 and all(
            abs(v-round(v)) < 1e-8 for v in (x, y, ux, vy)):
        return image.crop((round(x), round(y), round(x)+cw, round(y)+ch))
    matrix = (ux/cw, vx/ch, x, uy/cw, vy/ch, y)
    return image.transform((cw, ch), Image.Transform.AFFINE, matrix, resample=Image.Resampling.BICUBIC)


def _picture(size, fill, root, assets):
    url = asset_path(fill["url"])
    expected = media_index(assets).get(url.casefold())
    require(root is not None and expected, "找不到已核验的图片")
    path = safe(root / url)
    require(path.is_file() and path.stat().st_size <= 128 * 1024**2, "图片过大或不存在")
    buf = path.read_bytes()
    require(hashlib.sha256(buf).hexdigest() == expected, "图片已改变，请重新读取")
    mode = fill.get("mode", "cover")
    require(mode in ("cover", "contain", "stretch"), "暂不支持此图片填充方式")
    with Image.open(io.BytesIO(buf), formats=["PNG", "JPEG"]) as im:
        require(im.width * im.height <= 4 * MAX_PIXELS and not im.is_animated, "图片尺寸超限或为动画")
        image = ImageOps.exif_transpose(im).convert("RGBA")
    image = _crop(image, fill.get("transform"))
    method = Image.Resampling.LANCZOS
    if mode == "cover":
        return ImageOps.fit(image, size, method)
    if mode == "contain":
        return ImageOps.pad(image, size, method, color=(0, 0, 0, 0))
    return image.resize(size, method)


def _stack(image, mask, items, root, assets):
    for fill in items:
        kind, opacity = "color", 1
        if isinstance(fill, dict):
            kind = fill.get("type")
            require(kind == "image" or not fill.get("transform"), "暂不支持此填充变换")
            if kind != "color":  # pen_scene.paint folds solid opacity into alpha.
                opacity = num(fill.get("opacity", 1), "paint opacity", 0, 1)
        if kind == "color":
            layer = Image.new("RGBA", image.size, _rgba(fill))
        elif kind == "gradient":
            layer = _gradient(image.size, fill)
        elif kind == "image":
            layer = _picture(image.size, fill, root, assets)
        else:
            raise ValueError("暂不支持此填充类型")
        alpha = ImageChops.multiply(layer.getchannel("A"), mask)
        layer.putalpha(alpha.point(lambda x: round(x * opacity)) if opacity != 1 else alpha)
        image.alpha_composite(layer)


def _arc(cx, cy, rx, ry, a, b, steps=None):
    count = steps or max(1, math.ceil(abs(b - a) * math.sqrt(max(rx, ry) + 1)))
    return [(cx + rx * math.cos(t), cy + ry * math.sin(t))
            for t in (a + (b - a) * i / count for i in range(count + 1))]


def _radii(node, size):
    radius = node.get("cornerRadius", 0)
    radii = radius if isinstance(radius, list) else [radius] * 4
    require(len(radii) == 4, "请检查四个独立圆角")
    return [min(num(r, "corner", 0) * SCALE, min(size) / 2) for r in radii]


def _rounded(size, radii):
    w, h = size
    points = []
    for i, (r, x, y) in enumerate(zip(radii, [0, w, w, 0], [0, 0, h, h])):
        a = math.pi + i * math.pi / 2
        points.extend(_arc(x - r if x else r, y - r if y else r, r, r, a, a + math.pi / 2))
    return points


def _paths(node, size):
    w, h = size
    paths = convert(node["geometry"], node.get("viewBox"), w, h)
    result = []
    for path in paths:
        vertices = np.array(path["vertices"]) + [w/2, h/2]
        ins = vertices + path["inTangents"]
        outs = vertices + path["outTangents"]
        points = [tuple(vertices[0])]
        for i in range(len(vertices) - (not path["closed"])):
            j = (i + 1) % len(vertices)
            a, b, c, d = vertices[i], outs[i], ins[j], vertices[j]
            curvature = max(np.max(np.abs(a - 2*b + c)), np.max(np.abs(b - 2*c + d)))
            if not np.array_equal(a, b) or not np.array_equal(c, d):
                count = min(512, max(2, math.ceil(math.sqrt(3 * curvature))))
                t = np.arange(1, count)[:, None] / count
                q = 1 - t
                points.extend(map(tuple, q**3*a + 3*q*q*t*b + 3*q*t*t*c + t**3*d))
            points.append(tuple(d))
            require(len(points) <= 100_000, "曲线细分超限")
        result.append((points, path["closed"]))
    return result


def _outlines(node, size):
    kind = node["type"]
    x, y = size[0]/2, size[1]/2
    if kind in ("frame", "rectangle"):
        return [(_rounded(size, _radii(node, size)), True)]
    if kind == "ellipse":
        a = -math.radians(num(node.get("startAngle", 0), "start angle"))
        span = num(node.get("sweepAngle", 360), "sweep angle", -360, 360)
        ratio = num(node.get("innerRadius", 0), "inner radius", 0, 1)
        require(span != 0, "椭圆弧度为零")
        b = a - math.radians(span)
        points = _arc(x, y, x, y, a, b)
        if ratio:
            inner = _arc(x, y, x * ratio, y * ratio, b, a)
            if abs(span) == 360:
                return [(points, True), (inner, True)]
            points.extend(inner)
        elif abs(span) != 360:
            points.append((x, y))
        return [(points, True)]
    if kind == "polygon":
        count = node.get("polygonCount", 3)
        require(type(count) is int and 3 <= count <= 4096 and not node.get("cornerRadius"),
                "请使用无圆角的常规多边形")
        return [(_arc(x, y, x, y, -math.pi/2, 1.5*math.pi, count)[:-1], True)]
    if kind == "path":
        return _paths(node, size)
    raise ValueError("暂不支持将此类节点单独转为局部外观")


def _mask(node, size, paths):
    w, h = size
    canvas = Image.new("L", size)
    draw = ImageDraw.Draw(canvas)
    rect = (0, 0, w - 1, h - 1)
    if node["type"] in ("rectangle", "frame") and not isinstance(node.get("cornerRadius"), list):
        draw.rounded_rectangle(rect, radius=_radii(node, size)[0], fill=255)
    elif node["type"] == "ellipse" and abs(node.get("sweepAngle", 360)) == 360 and len(paths) == 1:
        draw.ellipse(rect, fill=255)
    elif len(paths) == 1:
        draw.polygon(paths[0][0], fill=255)
    else:
        require(len(paths) * w * h <= 128 * 1024**2, "复合路径面积超限")
        count = np.zeros((h, w), dtype=np.int16)
        for pts, _ in paths:
            area = sum(x*v - y*u for (x,y), (u,v) in zip(pts, pts[1:] + pts[:1]))
            draw.rectangle(rect, fill=0)
            draw.polygon(pts, fill=1)
            count += np.asarray(canvas, dtype=np.int16) * (1 if area >= 0 else -1)
        active = count % 2 if node.get("fillRule") == "evenodd" else count != 0
        canvas = Image.fromarray(active.astype(np.uint8) * 255)
    return canvas


def _dash(draw, points, pattern, width):
    idx, left = 0, pattern[0]
    budget = 100_000
    for (x, y), (u, v) in zip(points, points[1:]):
        distance = math.hypot(u - x, v - y)
        pos = 0
        while pos < distance:
            budget -= 1
            require(budget >= 0, "虚线过密")
            end = min(distance, pos + left)
            if idx % 2 == 0:
                draw.line([(x + (u-x)*t/distance, y + (v-y)*t/distance) for t in (pos, end)], 255, width)
            left -= end - pos
            if left < 1e-6:
                idx = (idx + 1) % len(pattern)
                left = pattern[idx]
            pos = end


def _border(node, mask, paths, clipped):
    size = w, h = mask.size
    alignment = node.get("strokeAlignment", "center" if node["type"] == "path" else "inner")
    require(alignment in ("inner", "center", "outer"), "描边位置有误")
    root = node["type"] == "frame" and node.get("parent") is None
    require(root or clipped is True or alignment == "inner" or node["type"] == "path" and alignment == "center",
            "外观描边可能超出边界，请改用内描边")
    result = Image.new("L", size)
    draw = ImageDraw.Draw(result)
    sw = node.get("strokeWidth", 1)
    dash = node.get("strokeDashPattern") or node.get("strokeDash") or []
    require(isinstance(dash, list) and len(dash) <= 128, "虚线格式无效")
    if isinstance(sw, dict):
        require(node["type"] in ("rectangle", "frame") and not dash and alignment == "inner"
                and set(sw) <= {"top", "right", "bottom", "left"}, "暂不支持此类独立描边")
        top, right, bottom, left = [round(num(sw.get(k, 0), k, 0) * SCALE)
                                    for k in ("top", "right", "bottom", "left")]
        result = mask.copy()
        if w - right > left and h - bottom > top:
            hole = Image.new("L", size)
            radii = [max(0, r - max(a, b)) for r, a, b in zip(_radii(node, size),
                     [top, top, bottom, bottom], [left, right, right, left])]
            pts = _rounded((w-left-right, h-top-bottom), radii)
            ImageDraw.Draw(hole).polygon([(x+left,y+top) for x,y in pts], fill=255)
            result = ImageChops.subtract(mask, hole)
        return result
    width = num(sw, "stroke width", 0, max(size)) * SCALE
    if not width or alignment == "outer":
        return result
    if not dash and node["type"] in ("frame", "rectangle") and not isinstance(node.get("cornerRadius"), list):
        draw.rounded_rectangle((0, 0, w-1, h-1), radius=_radii(node, size)[0], outline=255,
                               width=max(1, round(width * (.5 if alignment == "center" else 1))))
        return result
    pattern = [num(v, "dash", .01) * SCALE for v in dash]
    if len(pattern) % 2:
        pattern *= 2
    line = max(1, round(width * (2 if alignment == "inner" else 1)))
    for pts, closed in paths:
        if alignment == "center" and not root and not clipped:
            require(all(min(x, y, w-x, h-y) >= width / 2 for x,y in pts),
                    "居中路径描边可能被裁剪，请在路径周围保留空间")
        pts = pts + [pts[0]] if closed else pts
        if pattern:
            _dash(draw, pts, pattern, line)
        else:
            draw.line(pts, 255, line, joint="curve")
    return result if alignment == "center" else ImageChops.multiply(result, mask)


def _spread(mask, amount):
    """Separable square erosion/dilation on a mask padded beyond the spread radius."""
    combine = ImageChops.darker if amount > 0 else ImageChops.lighter
    for dx, dy in ((1, 0), (0, 1)):
        distance, left = 1, abs(amount)
        while left:
            step = min(distance, left)
            # The transparent border is wider than the sum of all steps, so
            # offset's wrap-around never moves ink into the opposite edge.
            a = ImageChops.offset(mask, step*dx, step*dy)
            b = ImageChops.offset(mask, -step*dx, -step*dy)
            mask = combine(mask, combine(a, b))
            left -= step
            distance *= 2
    return mask


def _shadow(image, mask, effect):
    offset = effect.get("offset", {})
    dx, dy = (num(offset.get(k, 0), "shadow offset", -1000, 1000)*SCALE for k in ("x","y"))
    blur = num(effect.get("blur", 0), "shadow blur", 0, 1000) * SCALE / 2
    spread = round(num(effect.get("spread", 0), "inner shadow spread", -64, 64) * SCALE)
    w, h = image.size
    pad = math.ceil(3*blur + abs(spread) + 1)
    require((w+2*pad)*(h+2*pad) <= MAX_PIXELS * 2, "内阴影尺寸超限")
    padded = ImageOps.expand(mask, pad)
    if spread:
        padded = _spread(padded, spread)
    if blur:
        padded = padded.filter(ImageFilter.GaussianBlur(blur))
    clear = padded.transform(image.size, Image.Transform.AFFINE, (1,0,pad-dx,0,1,pad-dy),
                             resample=Image.Resampling.BILINEAR)
    color = _rgba(effect.get("color", "#000000"))
    overlay = Image.new("RGBA", image.size, color)
    alpha = ImageChops.multiply(mask, ImageOps.invert(clear))
    overlay.putalpha(alpha.point(lambda x: round(x*color[3]/255)))
    image.alpha_composite(overlay)


def render(node, root, assets, *, clipped=False):
    """Return PNG bytes for isolated paint. Keep AE text, children and outer effects separate."""
    validate(node, True)
    size = tuple(round(num(node["bounds"][k], k, .001, 8192) * SCALE) for k in ("width", "height"))
    require(min(size) >= 1 and size[0]*size[1] <= MAX_PIXELS, "局部外观尺寸超限")
    fills, strokes, effects = [enabled(node.get(k)) for k in ("fill", "stroke", "effect")]
    require(len(fills) + len(strokes) + len(effects) <= 64, "外观层数过多")
    paths = _outlines(node, size)
    mask = _mask(node, size, paths)
    image = Image.new("RGBA", size)
    _stack(image, mask, fills, root, assets)
    for effect in effects:
        if effect["type"] == "shadow" and effect.get("shadowType") == "inner":
            _shadow(image, mask, effect)
    if strokes:
        _stack(image, _border(node, mask, paths, clipped), strokes, root, assets)
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()
