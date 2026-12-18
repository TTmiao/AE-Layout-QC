"""Convert bounded SVG path data to editable cubic contours in layer space."""

import math
import re

from pen_bridge import require

SVG_LEXEME = re.compile(r"[AaCcHhLlMmQqSsTtVvZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
ARITY = dict(M=2, L=2, H=1, V=1, C=6, S=4, Q=4, T=2, A=7)


def arc(p, dest, rx, ry, angle, large, sweep):
    """SVG endpoint parameterization. Split at quarter turns or smaller."""
    require(large in (0, 1) and sweep in (0, 1), "Invalid arc flags")
    if p == dest:
        return
    if rx == 0 or ry == 0:
        yield p, dest, dest
        return
    rx, ry = abs(rx), abs(ry)
    phi = math.radians(angle % 360)
    rot = complex(math.cos(phi), math.sin(phi))
    mid = (p - dest) / (2 * rot)
    u = complex(mid.real / rx, mid.imag / ry)
    k = max(1.0, abs(u))
    require(math.isfinite(k) and abs(u) > 1e-12, "Degenerate arc")
    u /= k
    rx *= k
    ry *= k
    center = -1j * u / abs(u) * math.sqrt(max(0, 1 - abs(u) ** 2)) * (1 if large != sweep else -1)

    def scale(v):
        return rot * complex(rx * v.real, ry * v.imag)

    origin = (p + dest) / 2 + scale(center)
    a, b = u - center, -u - center
    t = math.atan2(a.imag, a.real)
    delta = math.atan2((b / a).imag, (b / a).real)
    if not sweep and delta > 0:
        delta -= 2 * math.pi
    if sweep and delta < 0:
        delta += 2 * math.pi
    count = max(1, math.ceil(abs(delta) * 2 / math.pi))
    step = delta / count
    handle = 4 / 3 * math.tan(step / 4)
    for j in range(count):
        v = complex(math.cos(t), math.sin(t))
        t += step
        w = complex(math.cos(t), math.sin(t))
        yield (
            origin + scale(v * (1 + 1j * handle)),
            origin + scale(w * (1 - 1j * handle)),
            dest if j == count - 1 else origin + scale(w),
        )


def contours(value):
    require(isinstance(value, str) and 0 < len(value) <= 300000, "Missing or oversized SVG path")
    parts = []
    end = 0
    for match in SVG_LEXEME.finditer(value):
        require(not value[end : match.start()].strip(" \r\n\t,"), "Unknown SVG command")
        parts.append(match[0])
        end = match.end()
    require(parts and not value[end:].strip(" \r\n\t,") and len(parts) <= 45000, "Invalid SVG data")
    pos = start = 0j
    prev = cmd = ""
    control = 0j
    curves = None
    paths = []
    i = 0

    def add(c1, c2, last):
        nonlocal pos
        require(
            all(math.isfinite(abs(t)) and abs(t) <= 1e8 for t in (c1, c2, last)),
            "Invalid SVG coordinate",
        )
        curves.append((pos, c1, c2, last))
        pos = last

    while i < len(parts):
        if parts[i].isalpha():
            cmd = parts[i]
            i += 1
        op = cmd.upper()
        if op == "Z":
            require(curves, "Invalid path close")
            paths[-1][1] = True
            pos = start
            curves = None
            cmd = prev = ""
            continue
        require(op in ARITY and i + ARITY[op] <= len(parts), "Incomplete SVG command")
        numbers = [float(x) for x in parts[i : i + ARITY[op]]]
        require(all(math.isfinite(x) and abs(x) <= 1e7 for x in numbers), "Invalid SVG values")
        i += len(numbers)
        off = pos if cmd.islower() else 0j

        def xy(j):
            return off + complex(numbers[j], numbers[j + 1])

        if op == "M":
            pos = start = xy(0)
            curves = []
            paths.append([curves, False])
            cmd = "l" if cmd == "m" else "L"
        else:
            require(curves is not None, "SVG contour must begin with a move")
            if op in ("L", "H", "V"):
                dest = (
                    complex(off.real + numbers[0], pos.imag)
                    if op == "H"
                    else complex(pos.real, off.imag + numbers[0])
                    if op == "V"
                    else xy(0)
                )
                add(pos, dest, dest)
            elif op in ("C", "S"):
                first = xy(0) if op == "C" else 2 * pos - control if prev in ("C", "S") else pos
                control = xy(-4)
                add(first, control, xy(-2))
            elif op in ("Q", "T"):
                control = xy(0) if op == "Q" else 2 * pos - control if prev in ("Q", "T") else pos
                dest = xy(-2)
                add((pos + 2 * control) / 3, (dest + 2 * control) / 3, dest)
            elif op == "A":
                for segment in arc(pos, xy(5), *numbers[:5]):
                    add(*segment)
        prev = op
    require(
        all(c for c, _ in paths) and len(paths) <= 256 and sum(len(c) for c, _ in paths) <= 10000,
        "Empty or complex path",
    )
    return paths


def extrema(a, b, c, d):
    yield a
    yield d
    x, y, z = -a + 3 * b - 3 * c + d, 2 * (a - 2 * b + c), b - a
    if abs(x) < 1e-12:
        roots = [-z / y] if abs(y) > 1e-12 else []
    elif y * y >= 4 * x * z:
        delta = math.sqrt(y * y - 4 * x * z)
        roots = [(-y + delta) / (2 * x), (-y - delta) / (2 * x)]
    else:
        roots = []
    for t in roots:
        if 0 < t < 1:
            u = 1 - t
            yield u**3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t**3 * d


def convert(value, box, width, height):
    paths = contours(value)
    if box is None:

        def bounds(attr):
            points = [
                v
                for curves, _ in paths
                for s in curves
                for v in extrema(*(getattr(p, attr) for p in s))
            ]
            return min(points), max(points) - min(points)

        x, w = bounds("real")
        y, h = bounds("imag")
        if w == 0:
            x, w = x - 0.5, 1
        if h == 0:
            y, h = y - 0.5, 1
    else:
        require(
            isinstance(box, list)
            and len(box) == 4
            and all(type(v) in (int, float) and math.isfinite(v) for v in box),
            "Invalid SVG viewBox",
        )
        x, y, w, h = box
        require(w > 0 and h > 0, "Empty SVG viewBox")

    def project(p):
        v = [(p.real - x) * width / w - width / 2, (p.imag - y) * height / h - height / 2]
        require(all(math.isfinite(k) and abs(k) < 1e6 for k in v), "Path exceeds working area")
        return v

    def tangent(t):
        return [t.real * width / w, t.imag * height / h]

    result = []
    for curves, closed in paths:
        vertices = [project(curves[0][0])]
        into = [[0, 0]]
        out = []
        for a, b, c, d in curves:
            vertices.append(project(d))
            out.append(tangent(b - a))
            into.append(tangent(c - d))
        if closed and vertices[0] == vertices[-1] and len(vertices) > 2:
            vertices.pop()
            into[0] = into.pop()
        else:
            out.append([0, 0])
        result.append(dict(closed=closed, vertices=vertices, inTangents=into, outTangents=out))
    return result
