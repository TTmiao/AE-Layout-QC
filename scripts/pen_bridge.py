"""Prepare local AE jobs for the Pen information-panel template. Never launches AE."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re

from audit_layout import audit


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    require(path.resolve(strict=True) == path and path.is_file(), "Unexpected file or link")
    return json.loads(path.read_text("utf-8-sig"))


def write_new(path, text):
    require(path.resolve() == path, "Linked output")
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(text)


def valid_revision(name):
    require(re.fullmatch(r"[A-Z][0-9]{2}", name), "Expected a revision such as V01")
    return name


def joined(text, keep=False):
    """Never silently remove spaces between words, or blank paragraphs."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    require(all(s.strip() for s in lines), "Empty line")
    if not keep:
        for left, right in zip(lines, lines[1:]):
            require(not (re.search(r"[A-Za-z0-9]$", left) and re.match(r"[A-Za-z0-9]", right)),
                    "Ambiguous break. Restore the original words in Pen or use --keep with the text ID")
    return "".join(lines)


def inspect(data, root, keep=()):
    """Reject unsupported trees before producing executable JSX."""
    nodes = data["nodes"]
    by = {n["id"]: n for n in nodes}
    require(len(nodes) == len(by), "Duplicate IDs")
    used = set()
    for n in nodes:
        require(re.fullmatch(r"[A-Za-z0-9_-]+", n["id"]) and n["id"] not in
                {"__proto__", "constructor", "prototype", "toString", "hasOwnProperty"}, "Unsafe ID")
        b = n["bounds"]
        require(all(math.isfinite(b[k]) for k in ("x", "y", "width", "height"))
                and min(b["width"], b["height"]) > 0, "Invalid bounds")
        require(not any(k in n for k in ("effects", "effect", "rotation", "opacity", "letterSpacing",
                                          "textGrowth", "clip", "skew", "flipX", "flipY")),
                "Unsupported effects, transform or text style")
        require(not n.get("enabled") is False, "Hidden node")
        if n["type"] == "text":
            require(isinstance(n["content"], str) and n["content"].strip() and
                    not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", n["content"]), "Expected plain text")
            require((n["fontFamily"], str(n.get("fontWeight", "normal"))) in {
                ("Microsoft YaHei", "normal"), ("Microsoft YaHei", "400"),
                ("Microsoft YaHei", "bold"), ("Noto Sans SC", "400")
            } and n["fontSize"] > 0 and n["lineHeight"] > 0, "Unsupported font or line height")
        if n["name"] != "image" and not n["name"].endswith(".list"):
            require(re.fullmatch("#[0-9a-fA-F]{6}", str(n.get("fill"))), "Solid RGB fill required")
        if n.get("strokeWidth"):
            require(n.get("strokeAlignment") == "inner" and re.fullmatch("#[0-9a-fA-F]{6}", n["stroke"]),
                    "Expected an inside solid stroke")
        require(not {"measured", "joined", "keep", "rendered", "pad", "count", "picture", "row"}.intersection(n),
                "Unexpected bridge metadata")

    def child(parent, name, kind="frame"):
        hits = [n for n in nodes if n["parent"] == parent["id"] and n["name"] == name]
        require(len(hits) == 1 and hits[0]["type"] == kind, "Expected one " + name)
        used.add(hits[0]["id"])
        return hits[0]

    board = by[data["board"]]
    require(board["type"] == "frame" and not board["parent"], "Invalid board")
    used.add(board["id"])
    panels = [s for s in "AB" if any(n["name"] == s+".panel" for n in nodes)]
    require(panels in (["A"], ["A","B"]), "Need A.panel and optional B.panel")
    bodies = set()
    for s in panels:
        child(board, s+".caption", "text")
        p = child(board, s+".panel")
        child(p, "accent", "rectangle")
        child(p, "title", "text")
        child(p, "rule", "rectangle")
        group = child(p, s+".list")
        row_ids = [n["id"] for n in nodes if n["parent"] == group["id"]]
        group["count"] = len(row_ids)
        require(1 <= len(row_ids) <= 6, "Use one to six rows per panel")
        for i, rid in enumerate(row_ids, 1):
            row = child(group, s+".row."+str(i))
            require(rid == row["id"], "Row order changed")
            row["row"] = True
            row["picture"] = any(n["parent"] == rid and n["name"] == "window" for n in nodes)
            if row["picture"]:
                window = child(row, "window")
                image = child(window, "image", "rectangle")["fill"]
                rel = image["url"]
                require(not re.search(r"[:\\%?#\x00-\x1f]", rel) and
                        all(part not in ("", ".", "..") for part in rel.split("/")), "Invalid local image")
                path = root / rel
                require(path.suffix.lower() == ".png" and root in path.parents and path.resolve() == path
                        and path.is_file(), "Use a local PNG below the run directory")
                image["digest"] = hashlib.sha256(path.read_bytes()).hexdigest()
                require(image["digest"] == data.get("assets", {}).get(rel),
                        "Image missing from snapshot or changed. Preserve previous assets and recapture")
                mt = image["transform"]
                require(image["mode"] == "contain" and len(mt) == 6 and mt[1] == mt[2] == 0
                        and min(mt[0], mt[3]) > 0, "Unsupported image transform")
            t = child(row, "product", "text")
            bodies.add(t["id"])
            require(len(row["padding"]) == 4, "Specify all four padding values")
            t["pad"] = row["padding"][1]
            require(0 <= t["pad"] < row["bounds"]["width"]-t["bounds"]["x"], "Invalid column width")
            t["keep"] = t["id"] in keep
            t["joined"] = joined(t["content"], t["keep"])
    require(set(keep) <= bodies and used == set(by), "Unknown keep ID or extra node")
    return panels


def compatible(before, after):
    def fixed(n):
        fields = dict(n)
        if n["type"] == "text":
            for key in ("content", "fontFamily", "fontWeight", "fontSize", "lineHeight", "fill", "bounds",
                        "keep", "joined", "rendered", "measured", "x", "y"):
                fields.pop(key, None)
        elif n.get("row") or n["name"].endswith(".list"):
            b = dict(fields.pop("bounds"))
            b.pop("y")
            if n["name"].endswith(".list"):
                b.pop("height")
                fields.pop("gap", None)
            fields["bounds"] = b
        return fields
    require(before["board"] == after["board"] and
            [fixed(n) for n in before["nodes"]] == [fixed(n) for n in after["nodes"]],
            "Structural conflict. Keep the prior project and use a fresh import")


def prior_values(data, report):
    require(report["source"] == data["source"] and report["revision"] == data["revision"],
            "Wrong revision")
    require(data.get("assets", {}) == report.get("assets", {}), "Different image revision")
    ts = {x["id"]: x for x in report["texts"]}
    for n in data["nodes"]:
        if n["type"] == "text":
            t = ts[n["id"]]
            n.update(rendered=t["content"], measured=t["singleWidth"], keep=t["keepBreak"])


def prepare(path, previous=None, keep=(), readback=False):
    path = path.absolute()
    root = path.parent.parent
    data = load(path)
    v = valid_revision(data["revision"])
    require(path == root/"核验"/(v+"_layout.json"), "Expected captured layout")
    old = None
    if readback:
        report = load(path.with_name(v+"_AE.json"))
        keep = [t["id"] for t in report["texts"] if t["keepBreak"]]
    if previous:
        valid_revision(previous)
        require(previous != v and not readback, "Choose a distinct revision")
        old = load(path.with_name(previous+"_layout.json"))
        require(old["revision"] == previous, "Previous revision mismatch")
        prev = load(path.with_name(previous+"_AE.json"))
        inherited = [t["id"] for t in prev["texts"] if t["keepBreak"]]
        inspect(old, root, inherited)
        keep = set(keep).union(inherited)
    panels = inspect(data, root, keep)
    if readback:
        prior_values(data, report)
    if previous:
        compatible(old, data)
        prior_values(old, prev)
    payload = dict(current=data, previous=old, panels=panels, readback=readback)
    template = Path(__file__).with_suffix(".jsxinc").read_text("utf-8")
    embedded = json.dumps(payload, ensure_ascii=True, allow_nan=False, indent=1).replace("#", r"\u0023")
    out = root/("Pen_"+v+("_reopen" if readback else "")+".jsx")
    # ASCII escapes keep JSX portable across ExtendScript's Windows encoding guesses.
    source = template.replace("__PEN_JOB__", embedded)
    write_new(out, re.sub(r"[^\x00-\x7f]", lambda m: json.dumps(m[0])[1:-1], source))
    return out

def decide(node, single, width):
    original = node["content"].replace("\r\n", "\n").replace("\r", "\n")
    if node["keep"]:
        return original
    require(type(single) in (float, int) and math.isfinite(single) and single > 0,
            "missing.wrapWidth " + node["id"])
    if single <= width + 1e-5:
        return node["joined"]
    require("\n" in original, "Reflow required at "+node["id"])
    return original


def verify_motion(before, after):
    fields = ("id", "name", "layerId", "parentId", "cellId", "motionName", "keys", "samples", "image")
    require(len(before) == len(after) > 0, "Row count changed")
    for prior, new in zip(before, after):
        require(all(prior.get(k) == new.get(k) for k in fields), "Lost binding or animation "+new["name"])


def geometry(data, report, panels):
    nodes = {n["id"]: n for n in data["nodes"]}
    texts = {t["id"]: t for t in report["texts"]}
    rows = {row["id"]: row for row in report["rows"]}
    require(set(texts) == {k for k,n in nodes.items() if n["type"] == "text"} and
            len(texts) == len(report["texts"]), "Text coverage")
    require(set(rows) == {k for k,n in nodes.items() if n.get("row")} and
            len(rows) == len(report["rows"]), "Row coverage")
    board = nodes[data["board"]]["bounds"]
    policy = dict(tolerance=1, safeBounds=[0, 0, board["width"], board["height"]])
    manifest = dict(version=1, panels=[], rows=[], policy=policy)
    changes = []
    for side in panels:
        panel = next(n for n in data["nodes"] if n["name"] == side+".panel")
        b = panel["bounds"]
        x, y, w, h = (b[k] for k in ("x","y","width","height"))
        manifest["panels"].append(dict(id=side, group="top", screen="board", bounds=[0,0,w,h],
                                       placed=[x,y,x+w,y+h]))
    for tid,t in texts.items():
        n = nodes[tid]
        require(t["layerType"] == "ADBE Text Layer" and not t["substitute"] and
                abs(t["size"]-n["fontSize"]) < .01, "Native text or font mismatch "+tid)
        if n["name"] != "product":
            require(t["content"].replace("\r","\n") == n["content"].replace("\r\n","\n"), tid)
            continue
        frame = nodes[n["parent"]]
        group = nodes[frame["parent"]]
        row = rows[frame["id"]]
        s, _, index = frame["name"].split(".")
        x,y = row["layout"][:2]
        w,h = frame["bounds"]["width"],frame["bounds"]["height"]
        require([x,y] == [group["bounds"][k]+frame["bounds"][k] for k in ("x","y")], "Position "+tid)
        policy.setdefault("gap", group.get("gap",0))
        left,top,tw,th = t["box"]
        width = w - n["pad"] - n["bounds"]["x"]
        expected = decide(n, t.get("singleWidth"), width)
        if expected != n["content"].replace("\r\n","\n"):
            changes.append(dict(id=tid, width=t["singleWidth"], available=width))
        require(t["content"].replace("\r","\n") == expected and t["lines"] == len(expected.splitlines()),
                "Wrap or content mismatch "+tid)
        require(abs(left-n["bounds"]["x"]) < .1 and left+tw <= w-n["pad"]+.01, "Column "+tid)
        if "\n" not in expected and not n["keep"]:
            require(abs(tw-t["singleWidth"]) < .1, "Inconsistent glyph width "+tid)
        item = dict(panel=s, id=tid, index=int(index), role="body", font=t["font"], fontSize=t["size"],
                    leading=t["leading"], text=t["content"], textBox=[x+left,y+top,x+left+tw,y+top+th],
                    cell=[x,y,x+w,y+h], frame=[x,y,x+w,y+h], singleWidth=t["singleWidth"],
                    availableWidth=width, keepBreak=n["keep"])
        if frame["picture"]:
            win = next(a for a in nodes.values() if a["parent"]==frame["id"] and a["name"]=="window")
            z = win["bounds"]
            u,v = x+z["x"],y+z["y"]
            item.update(imageBox=[u,v,u+z["width"],v+z["height"]],imageScale=row["scale"][:2],
                        imageCenter=[x+row["center"][0], y+row["center"][1]])
        manifest["rows"].append(item)
    result = audit(manifest)
    result["merged"] = changes
    return result


def check(path):
    from PIL import Image
    path = path.absolute()
    data = load(path)
    v = valid_revision(data["revision"])
    root = path.parent.parent
    q = path.parent
    require((root/("Pen_"+v+".aep")).is_file(), "Missing project")
    orig = load(q/(v+"_AE.json"))
    saved = load(q/(v+"_reopen.json"))
    require(saved.get("assets", {}) == data.get("assets", {}), "Footage does not match")
    require(saved == {k: val for k,val in orig.items() if k != "before"}
            and saved["revision"] == v and saved["source"] == data["source"], "Readback differs")
    panels = inspect(data, root, [t["id"] for t in saved["texts"] if t["keepBreak"]])
    if "before" in orig:
        verify_motion(orig["before"], saved["rows"])
    result = geometry(data, saved, panels)
    size = next(n["bounds"] for n in data["nodes"] if n["id"] == data["board"])
    with Image.open(q/(v+"_AE.png")) as a, Image.open(q/(v+"_reopen.png")) as b:
        require(a.size == b.size == (size["width"],size["height"]) and
                a.convert("RGBA").tobytes() == b.convert("RGBA").tobytes(), "Still mismatch")
        require(any(lo < hi for lo,hi in a.convert("RGB").getextrema()), "Flat frame")
    return result


def repair(path, document):
    """Write only validated soft-break removals to a new sibling Pen document."""
    path = path.absolute()
    result = check(path)
    require(result["status"] == "pass" and result["merged"], "No approved changes to write")
    doc = document.absolute()
    require(doc.suffix.lower() == ".pen" and doc.parent == path.parent.parent and
            doc.resolve(strict=True) == doc, "Expected the original local Pen file")
    data = load(path)
    raw = doc.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == data["source"], "Source changed. Capture a new revision")
    tree = json.loads(raw)
    ids = {item["id"] for item in result["merged"]}
    original = {n["id"]: n["content"] for n in data["nodes"] if n["id"] in ids}

    def visit(node):
        if node.get("id") in ids:
            require(node["type"] == "text" and node["content"] == original[node["id"]], "Text conflict")
            node["content"] = joined(node["content"])
            ids.remove(node["id"])
        for sub in node.get("children", []):
            visit(sub)

    roots = [b for p in tree["children"] for b in (p["children"] if p["type"] == "page" else [p])
             if b["id"] == data["board"]]
    require(len(roots) == 1, "Board conflict")
    visit(roots[0])
    require(not ids, "Missing node")
    out = doc.with_name(doc.stem+"-"+valid_revision(data["revision"])+"-reflow.pen")
    write_new(out, json.dumps(tree, ensure_ascii=False, indent=2, allow_nan=False))
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["prepare","readback","check","repair"])
    cli.add_argument("layout", type=Path)
    cli.add_argument("--previous")
    cli.add_argument("--file", type=Path)
    cli.add_argument("--keep", action="append", default=[])
    args = cli.parse_args()
    if args.action != "prepare" and (args.keep or args.previous):
        cli.error("Use --keep and --previous with prepare only")
    if args.action == "repair":
        if not args.file:
            cli.error("Supply the unchanged Pen document with --file")
        print(repair(args.layout, args.file))
        raise SystemExit(0)
    if args.file:
        cli.error("Use --file with repair only")
    if args.action == "check":
        result = check(args.layout)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        raise SystemExit(0 if result["status"] == "pass" else 1)
    print(prepare(args.layout, args.previous, args.keep, args.action == "readback"))
