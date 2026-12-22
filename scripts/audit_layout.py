"""Read-only geometry and typography audit of a v1 AE layout manifest."""

import argparse
from collections import Counter, defaultdict
import json
from math import isfinite
from pathlib import Path
import re
import sys


def number(x):
    return type(x) in (int, float) and isfinite(x)


def vector(v, n):
    return isinstance(v, list) and len(v) == n and all(map(number, v))


def box(b):
    return vector(b, 4) and b[2] > b[0] and b[3] > b[1]


def width(b):
    return b[2] - b[0]


def height(b):
    return b[3] - b[1]


def cy(b):
    return (b[1] + b[3]) / 2


def require(valid, message):
    if not valid:
        raise ValueError(message)


def identity(obj, key):
    v = obj.get(key)
    require((isinstance(v, str) and v.strip()) or type(v) is int, f"缺失或无效的 {key}")
    return str(v)


def _policy(data):
    require(isinstance(data, dict) and type(data.get("version")) is int and data["version"] == 1,
            "只接受版本 1 的清单")
    cfg = data.get("policy", {})
    require(isinstance(cfg, dict), "policy 应为对象")
    for key in ("panels", "rows", "warnings"):
        require(isinstance(data.get(key, []), list), f"{key} 应为数组")
    for key in ("tolerance", "gap", "rightPadding", "minBottom", "seamPadding", "panelGap"):
        if key in cfg:
            require(number(cfg[key]) and cfg[key] >= 0, f"无效的 {key}")
    seams = cfg.get("seams", [])
    require(isinstance(seams, list) and all(map(number, seams)), "seams 应为横坐标数组")
    safe = cfg.get("safeBounds")
    require(safe is None or box(safe), "无效的 safeBounds")
    roles = cfg.get("roles", {})
    require(isinstance(roles, dict) and all(isinstance(r, dict) for r in roles.values()),
            "roles 应为以排版角色为键的对象")
    return cfg


class _Audit:
    """Measurements and findings are scoped to one manifest. Preserve report order."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.tol = cfg.get("tolerance", 1)
        self.roles = cfg.get("roles", {})
        self.seams = cfg.get("seams", [])
        self.safe = cfg.get("safeBounds")
        self.issues, self.unverified = [], []
        self.stats = dict(panels=0, rows=0, images=0, multiline=0, measuredWraps=0, gaps=0, panelPairs=0)
        self.panels = {}
        self.by_panel, self.by_type = defaultdict(list), defaultdict(list)
        self.columns, self.placements = defaultdict(list), defaultdict(list)
        self.style_groups = defaultdict(list)
        self.effective_sizes = defaultdict(list)

    def report(self, code, where, actual=None, expected=None, *, missing=False):
        target = self.unverified if missing else self.issues
        item = dict(code=code, at=where)
        if actual is not None:
            item["actual"] = actual
        if expected is not None:
            item["expected"] = expected
        target.append(item)

    def compare(self, code, where, got, want, limit=None):
        if limit is None:
            limit = self.tol
        if abs(got - want) > limit + 1e-5:
            self.report(code, where, round(got, 4), round(want, 4))

    def inside(self, code, key, inner, outer, pad=0, eps=0.01):
        sides = [inner[0] - outer[0], inner[1] - outer[1], outer[2] - inner[2], outer[3] - inner[3]]
        if min(sides) < pad - eps:
            self.report(code, key, [round(v, 4) for v in sides], f"四边余量 ≥ {pad:g}")

    def spread(self, code, samples):
        # Check the range, not just individual deviations from a mean.
        if samples:
            lo, hi = min(samples), max(samples)
            if hi[0] - lo[0] > self.tol + 1e-5:
                self.report(code, [lo[1], hi[1]], [round(lo[0], 4), round(hi[0], 4)], f"极差 ≤ {self.tol:g}")

    def consistent(self, group, fields, spec):
        """Report differences without treating a majority value as approved."""
        for field in fields:
            values = [(key, obj.get(field)) for key, obj in group]
            nonempty = [v for _, v in values if v is not None]
            if field not in spec and not nonempty:
                continue
            counts = Counter(json.dumps(v, sort_keys=True, ensure_ascii=False) for v in nonempty)
            expected = spec[field] if field in spec else json.loads(counts.most_common(1)[0][0])
            for key, value in values:
                if value is None:
                    self.report("missing." + field, key, missing=True)
                elif value != expected:
                    self.report(("target." if field in spec else "different.") + field, key, value, expected)

    def collect_panels(self, data):
        for panel in data.get("panels", []):
            require(isinstance(panel, dict), "panel 应为对象")
            pid = identity(panel, "id")
            require(pid not in self.panels, f"重复的 panel.id {pid}")
            require(box(panel.get("bounds")), f"{pid} 缺少有效的局部 bounds")
            self.panels[pid] = panel
            self.stats["panels"] += 1
            self.style_groups[str(panel.get("role", "panel"))].append((pid, panel))
            if "width" in panel or "height" in panel:
                require(all(number(panel.get(k)) and panel[k] > 0 for k in ("width", "height")), f"{pid} 无效画布")
                border = (panel.get("style") or {}).get("strokeWidth", 0)
                require(number(border) and border >= 0, f"{pid} 无效描边")
                self.inside("panel.clip", pid, panel["bounds"], [0, 0, panel["width"], panel["height"]], border / 2)
            if "titleBox" in panel:
                require(box(panel["titleBox"]), f"{pid} 无效标题")
                self.inside("title.overflow", pid, panel["titleBox"], panel["bounds"])
            placed = panel.get("placed")
            if placed is None:
                self.report("missing.placed", pid, missing=True)
                continue
            require(box(placed), f"{pid} 的 placed 无效")
            if self.safe:
                self.inside("screen.unsafe", pid, placed, self.safe)
            for x in self.seams:
                pad = self.cfg.get("seamPadding", 0)
                if placed[0] - pad < x < placed[2] + pad:
                    self.report("screen.seam", pid, placed, f"避开 x={x:g} ± {pad:g}")
            if panel.get("group") is None or panel.get("screen") is None:
                self.report("missing.groupOrScreen", pid, missing=True)
            else:
                self.placements[str(panel["group"])].append((pid, panel))

    def collect_rows(self, data):
        seen = set()
        for row in data.get("rows", []):
            require(isinstance(row, dict), "row 应为对象")
            pid, rid = identity(row, "panel"), identity(row, "id")
            key = f"{pid}/{rid}"
            require(pid in self.panels and (pid, rid) not in seen, f"{key} 缺少父板或行 ID 重复")
            seen.add((pid, rid))
            role = identity(row, "role")
            spec = self.roles.get(role, {})
            index = row.get("index")
            require(type(index) is int and index > 0, f"{key} 需要从 1 起的 index")
            for field in ("textBox", "frame", "cell"):
                require(box(row.get(field)), f"{key} 的 {field} 无效")
            text = row.get("text")
            require(isinstance(text, str), f"{key} 缺少文字")
            if not text.strip():
                self.report("text.empty", key)
            if not isinstance(row.get("font"), str) or not row["font"].strip() or not number(row.get("fontSize")) or row["fontSize"] <= 0:
                self.report("missing.font", key, missing=True)
            elif self.panels[pid].get("placed") is not None:
                scale = height(self.panels[pid]["placed"]) / height(self.panels[pid]["bounds"])
                self.effective_sizes[role].append((row["fontSize"] * scale, key))
            style = row.get("style") or {}
            require(isinstance(style, dict), f"{key} 的 style 应为对象")
            stroke = style.get("strokeWidth", 0)
            require(number(stroke) and stroke >= 0, f"{key} 的 strokeWidth 无效")
            f, t, cell = row["frame"], row["textBox"], row["cell"]
            b = self.panels[pid]["bounds"]
            self.stats["rows"] += 1
            self.by_panel[pid].append((index, key, f, stroke))
            # Only canonicalize a size-dependent radius under an explicit policy.
            rule = spec.get("thumbRadius")
            if rule is not None and box(row.get("imageBox")):
                require(isinstance(rule, dict) and all(number(rule.get(k)) and rule[k] > 0 for k in ("ratio", "cap")),
                        f"{role} 的 thumbRadius 需要正数 ratio 和 cap")
                thumb = style.get("thumb", {})
                require(isinstance(thumb, dict), f"{role} 的 thumb 应为对象")
                if number(thumb.get("radius")):
                    expected = min(rule["cap"], height(row["imageBox"]) * rule["ratio"])
                    self.compare("image.radius", key, thumb["radius"], expected, .01)
                    style = dict(style, thumb=dict(thumb, radius="byHeight"))
                else:
                    self.report("missing.imageRadius", key, missing=True)
            self.by_type[role].append((key, dict(row, style=style)))
            self.inside("frame.clipCell", key, f, cell, stroke / 2)
            self.inside("frame.clipPanel", key, f, b, stroke / 2)
            self.inside("text.clipCell", key, t, cell)
            self.inside("text.overflow", key, t, f)
            self.compare("text.centerY", key, cy(t), cy(f))
            pad = spec.get("rightPadding", self.cfg.get("rightPadding", 0))
            require(number(pad) and pad >= 0, f"{role} 的 rightPadding 无效")
            if f[2] - t[2] < pad - self.tol:
                self.report("text.rightPadding", key, round(f[2] - t[2], 3), pad)
            align = spec.get("align", "left")
            require(align in ("left", "center", "right"), f"{role} 的 align 无效")
            anchor = {"left": t[0] - f[0], "right": f[2] - t[2],
                      "center": (t[0] + t[2] - f[0] - f[2]) / 2}[align]
            image = self.check_image(row, key, spec, cell, f, t)
            if align == "center":
                target = (image[2] - f[0]) / 2 if image is not None else 0
                self.compare("text.centerX", key, anchor, spec.get("anchor", target))
            elif "anchor" in spec:
                self.compare("text.anchor", key, anchor, spec["anchor"])
            column = (str(self.panels[pid].get("role", "panel")), role, image is not None)
            self.columns[column].append((key, anchor, f, b, image))
            self.check_wrap(row, key, text, align, f, t, pad)

    def check_image(self, row, key, spec, cell, f, t):
        image = row.get("imageBox")
        if image is not None or row.get("imageCenter") is not None or row.get("imageScale") is not None:
            if image is None:
                self.report("missing.imageBox", key, missing=True)
            else:
                require(box(image), f"{key} 的 imageBox 无效")
                self.stats["images"] += 1
                self.inside("image.clipCell", key, image, cell)
                self.inside("image.overflow", key, image, f, eps=self.tol)
                self.compare("image.centerY", key, cy(image), cy(f))
                if min(image[2], t[2]) > max(image[0], t[0]) and min(image[3], t[3]) > max(image[1], t[1]):
                    self.report("image.textOverlap", key, image, t)
                center, scale = row.get("imageCenter"), row.get("imageScale")
                if vector(center, 2):
                    self.compare("image.contentX", key, center[0], (image[0] + image[2]) / 2)
                    self.compare("image.contentY", key, center[1], cy(image))
                else:
                    self.report("missing.imageCenter", key, missing=True)
                if vector(scale, 2):
                    if min(map(abs, scale)) <= 0 or abs(abs(scale[0] / scale[1]) - 1) > 0.001:
                        self.report("image.distortion", key, scale, "等比")
                else:
                    self.report("missing.imageScale", key, missing=True)
        elif spec.get("image"):
            self.report("image.absent", key)
        return image

    def check_wrap(self, row, key, text, align, f, t, pad):
        lines = text.splitlines()
        if len(lines) > 1 or text.endswith(("\r", "\n")):
            self.stats["multiline"] += 1
            if text.endswith(("\r", "\n")) or any(not s.strip() for s in lines):
                self.report("wrap.emptyLine", key)
            if not row.get("keepBreak"):
                available = row.get("availableWidth")
                if available is None and align == "left":
                    available = f[2] - t[0] - pad
                single = row.get("singleWidth")
                if number(single) and single > 0 and number(available) and available > 0:
                    self.stats["measuredWraps"] += 1
                    if single <= available + 1e-5:
                        self.report("wrap.unnecessary", key, round(single, 3), round(available, 3))
                else:
                    self.report("missing.wrapWidth", key, missing=True)
            for a, z in zip(lines, lines[1:]):
                if (re.search(r"[（《【「『(]$", a.strip()) or re.match(r"[，。；：、？！）》】」』,.:;!?)]", z.strip())
                        or (re.search(r"\d$", a.strip()) and re.match(r"[%％℃Ω°]|(?:kHz|MHz|GHz|mm|cm|kg|mA|dB)\b", z.strip()))):
                    self.report("wrap.punctuationOrUnit", key, [a, z])

    def compare_styles(self):
        for group in self.style_groups.values():
            self.consistent(group, ["style"], {})
        for role, group in self.by_type.items():
            self.consistent(group, ["font", "fontSize", "weight", "tracking", "leading", "color", "style"], self.roles.get(role, {}))
            self.spread("font.displaySize", self.effective_sizes[role])
        for group in self.columns.values():
            self.spread("text.anchorSpread", [(a, k) for k, a, *_ in group])
            self.spread("frame.leftInset", [(f[0]-b[0], k) for k, _, f, b, _ in group])
            self.spread("frame.rightInset", [(b[2]-f[2], k) for k, _, f, b, _ in group])
            if group[0][4] is not None:
                self.spread("image.width", [(width(i), k) for k, _, _, _, i in group])
                self.spread("image.inset", [(i[0]-f[0], k) for k, _, f, _, i in group])
                heights = defaultdict(list)
                for k, _, f, _, i in group:
                    heights[round(height(f), 2)].append((height(i), k))
                for sizes in heights.values():
                    self.spread("image.height", sizes)

    def check_spacing(self):
        gap_groups, top_insets = defaultdict(list), defaultdict(list)
        for pid, panel in self.panels.items():
            ordered = sorted(self.by_panel[pid])
            if not ordered:
                self.report("empty.panel", pid, missing=True)
                continue
            if [r[0] for r in ordered] != list(range(1, len(ordered)+1)):
                self.report("rows.index", pid, [r[0] for r in ordered], "从 1 连续编号")
            if "titleBox" in panel and panel["titleBox"][3] > ordered[0][2][1]:
                self.report("title.overlap", pid, panel["titleBox"][3], ordered[0][2][1])
            layout = str(panel.get("role", "panel"))
            top_insets[layout].append((ordered[0][2][1] - panel["bounds"][1], pid))
            margin = panel["bounds"][3] - max(f[3] + stroke / 2 for _, _, f, stroke in ordered)
            if margin < self.cfg.get("minBottom", 0) - 1e-5:
                self.report("panel.bottom", pid, round(margin, 3), self.cfg.get("minBottom", 0))
            for (_, prev, a, sa), (_, key, b, sb) in zip(ordered, ordered[1:]):
                self.stats["gaps"] += 1
                gap = b[1] - a[3]
                if gap < (sa + sb) / 2 - 0.01:
                    self.report("rows.overlapOrOrder", [prev, key], gap)
                if "gap" in self.cfg:
                    self.compare("rows.gap", [prev, key], gap, self.cfg["gap"])
                gap_groups[layout].append((gap, key))
        for insets in top_insets.values():
            self.spread("frame.topInset", insets)
        for gaps in gap_groups.values():
            self.spread("rows.gapSpread", gaps)

    def check_screens(self):
        for group in self.placements.values():
            self.spread("panels.top", [(p["placed"][1], k) for k, p in group])
            self.spread("panels.baseline", [(p["baseline"], k) for k, p in group if number(p.get("baseline"))])
            screens = defaultdict(list)
            for k, p in group:
                screens[str(p["screen"])].append((p["placed"], k))
            for cards in screens.values():
                cards.sort()
                for (a, prev), (b, key) in zip(cards, cards[1:]):
                    self.stats["panelPairs"] += 1
                    gap = b[0] - a[2]
                    if gap < -0.01 and min(a[3], b[3]) > max(a[1], b[1]):
                        self.report("panels.overlap", [prev, key], gap)
                    if "panelGap" in self.cfg:
                        self.compare("panels.gap", [prev, key], gap, self.cfg["panelGap"])

    def result(self):
        self.stats.update(issues=len(self.issues), unverified=len(self.unverified))
        return dict(status="issues" if self.issues else "incomplete" if self.unverified else "pass",
                    stats=self.stats, issues=self.issues, unverified=self.unverified)


def audit(data):
    audit = _Audit(_policy(data))
    for warning in data.get("warnings", []):
        audit.report("source.warning", "manifest", warning, missing=True)
    if not data.get("panels") or not data.get("rows"):
        audit.report("empty.coverage", "manifest", missing=True)
    audit.collect_panels(data)
    audit.collect_rows(data)
    audit.compare_styles()
    audit.check_spacing()
    audit.check_screens()
    return audit.result()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", type=Path, help="Write a new UTF-8 JSON file, refuse overwrite")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        data = json.loads(args.input.read_text(encoding="utf-8-sig"))
        report = audit(data)
        result = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
        if args.out:
            with args.out.open("x", encoding="utf-8") as out:
                out.write(result + "\n")
            print(json.dumps({"status": report["status"], "stats": report["stats"]}))
        else:
            print(result)
        return {"pass": 0, "issues": 1, "incomplete": 2}[report["status"]]
    except (OSError, ValueError, TypeError, OverflowError) as exc:
        print(json.dumps(dict(status="invalid", error=str(exc)), ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
