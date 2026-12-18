"""Suggestions for a human-reviewed rebind. Never infer a motion owner at import."""

import hashlib
import re
from collections import defaultdict

from pen_bridge import require
from pen_scene import KEY, digest


def boards(doc):
    found = []
    for page in doc["children"]:
        children = page.get("children", []) if page["type"] == "page" else [page]
        for n in children:
            if n["type"] != "frame":
                continue
            key = n["id"]
            require(
                KEY.fullmatch(key) and not re.fullmatch(r"(?i:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])", key),
                "Invalid frame ID",
            )
            found.append(dict(id=key, name=str(n.get("name") or key)[:60]))
    require(found and len({b["id"] for b in found}) == len(found), "Choose distinct top-level frames")
    return found


def token(head, board, raw):
    return digest([head, board, hashlib.sha256(raw).hexdigest()])


def kind(n):
    if n["type"] == "ref":
        return "instance"
    fill = n.get("fill")
    if isinstance(fill, list) and len(fill) == 1:
        fill = fill[0]
    if isinstance(fill, dict) and fill.get("type") == "image":
        return "image"
    return "group" if n["type"] in ("frame", "group") else n["type"]


def descriptor(n, archived=False):
    return dict(
        id=n["id"],
        name=str(n.get("name") or n.get("content") or n["id"])[:44],
        kind=kind(n),
        parked=archived,
    )


def signals(a, b):
    """List the evidence for each suggestion without inferring a match."""
    facts = []
    for field, points, label in [
        ("name", 30, "同名"),
        ("content", 28, "同文案"),
        ("parent", 12, "同组"),
        ("ref", 12, "同母版"),
        ("fontFamily", 5, "同字体"),
        ("fontSize", 4, "同字号"),
    ]:
        if a.get(field) and a[field] == b.get(field):
            facts.append((points, label))
    if all(a.get(k) and a[k] == b.get(k) for k in ("width", "height")):
        facts.append((12, "同尺寸"))
    if a["parent"] == b["parent"] and all(
        type(n.get(k)) in (float, int) for k in ("x", "y") for n in (a, b)
    ):
        distance = max(abs(a[k] - b[k]) for k in ("x", "y"))
        if distance < 100:
            facts.append((9 if distance < 4 else 4, "位置接近"))
    return min(100, sum(n for n, label in facts)), "、".join(label for n, label in facts)


def inspect_layers(nodes, previous, prior, stamp):
    current = {n["id"]: n for n in nodes if n["parent"]}
    before = {n["id"]: n for n in previous if n["parent"]}
    parked = {n["id"]: n for n in prior.get("parked", [])}
    targets = [n for k, n in current.items() if k not in before and k not in parked]
    missing = [v for k, v in before.items() if k not in current]
    donors = [v for k, v in before.items() if k in current and kind(v) == kind(current[k])]
    available = [
        dict(id=k, name=str(n["title"])[:44], kind=n["kind"], parked=True)
        for k, n in parked.items()
        if k not in current and "/" not in n.get("origin", "")
    ]
    candidates = defaultdict(list)
    for n in missing:
        candidates[kind(n)].append(n)
    suggestions = []
    for b in targets:
        # Large deletions still have a manual picker, with no quadratic comparison.
        bucket = candidates[kind(b)]
        if len(bucket) > 256:
            continue
        ranked = sorted(((*signals(a, b), a["id"]) for a in bucket), reverse=True)
        for value, reason, key in ranked[:3]:
            if value >= 30:
                suggestions.append(
                    dict(
                        source=key,
                        target=b["id"],
                        score=value,
                        reason=reason,
                        tied=len(ranked) > 1 and value == ranked[0][0] == ranked[1][0],
                    )
                )
    return dict(
        token=stamp,
        old=[descriptor(n) for n in missing] + available,
        new=[descriptor(n) for n in targets],
        donors=[descriptor(n) for n in donors],
        suggestions=suggestions,
        cross=[k for k, n in current.items() if k in before and before[k]["parent"] != n["parent"]],
    )
