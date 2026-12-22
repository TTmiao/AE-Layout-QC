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
        require(1 <= len(row_ids) <= 32, "Use one to 32 rows per panel")
        for i, rid in enumerate(row_ids, 1):
            row = by[rid]
            require(row["type"] == "frame", "Expected a row frame")
            used.add(rid)
            row["name"] = s+".row."+str(i)
            row["row"] = True
            row["picture"] = any(n["parent"] == rid and n["name"] == "window" for n in nodes)
            if row["picture"]:
                window = child(row, "window")
                image = child(window, "image", "rectangle")["fill"]
                rel = image["url"]
                require(not re.search(r"[:\\%?#\x00-\x1f]", rel) and
                        all(part not in ("", ".", "..") for part in rel.split("/")), "Invalid local image")
                expected = data.get("assets", {}).get(rel)
                if "media" in data:
                    # Only the in-memory AE job uses frozen paths. Layout diffs retain the Pen URLs.
                    frozen = data["media"].get(rel)
                    require(rel.lower().endswith(".png") and re.fullmatch("[a-f0-9]{64}", expected or "")
                            and frozen == "核验/media/" + expected + ".png", "Missing or invalid image snapshot")
                    image["sourceName"] = Path(rel).name
                    image["url"] = frozen
                path = root / image["url"]
                require(path.suffix.lower() == ".png" and root in path.parents and path.resolve() == path
                        and path.is_file(), "Use a local PNG below the run directory")
                image["digest"] = hashlib.sha256(path.read_bytes()).hexdigest()
                require(image["digest"] == expected,
                        "Image missing from snapshot or changed. Preserve previous assets and recapture")
                # Pen omits the transform for uncropped images. Normalize only
                # the in-memory AE job, keeping the captured document intact.
                mt = image.setdefault("transform", [1, 0, 0, 1, 0, 0])
                require(image.get("mode") == "contain" and isinstance(mt, list) and len(mt) == 6
                        and all(type(x) in (int, float) and math.isfinite(x) for x in mt)
                        and mt[1] == mt[2] == 0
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


def row_parts(data):
    """A row keeps its ID when moved. Keep the entire cell, not its old slot."""
    parts, parents, header = {}, {}, []
    for n in data["nodes"]:
        if n.get("row"):
            parents[n["id"]] = n["id"]
            parts[n["id"]] = []
        elif n["parent"] in parents:
            parents[n["id"]] = parents[n["parent"]]
        if n["id"] in parents:
            parts[parents[n["id"]]].append(n)
        else:
            header.append(n)
    return parts, header


def invariant(n):
    fields = dict(n)
    if n["type"] == "text":
        for key in ("content", "fontFamily", "fontWeight", "fontSize", "lineHeight", "fill",
                    "bounds", "keep", "joined", "rendered", "measured", "x", "y"):
            fields.pop(key, None)
    elif n.get("row") or n["name"].endswith(".list"):
        b = dict(fields.pop("bounds"))
        b.pop("y")
        if n.get("row"):
            fields.pop("name")
            b.pop("x")
        else:
            b.pop("height")
            fields.pop("gap", None)
            fields.pop("count", None)
        fields["bounds"] = b
    elif n["name"] == "image":
        fields.pop("fill")
    return fields


def signature(nodes):
    return hashlib.sha256(json.dumps([invariant(n) for n in nodes], sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def compatible(before, after):
    old, left = row_parts(before)
    new, right = row_parts(after)
    require(before["board"] == after["board"] and signature(left) == signature(right),
            "Board or panel structure changed. Use a fresh import")
    for rid in old.keys() & new.keys():
        require(signature(old[rid]) == signature(new[rid]), "Changed cell identity or dimensions: "+rid)
    # Recreating a whole list is ambiguous. Never silently retire the entire cast.
    for parent in {p[0]["parent"] for p in old.values()}:
        require(any(k in new and p[0]["parent"] == parent for k,p in old.items()),
                "All row identities changed. Rebind or import a new board")
    shared = {n["id"] for n in before["nodes"]} & {n["id"] for n in after["nodes"]}
    for k in new.keys()-old.keys():
        require(not any(n["id"] in shared for n in new[k]), "Reused child ID: "+k)


def sync_plan(data, previous, report, mode, duration):
    require(mode in ("smart","locked","manual") and type(duration) in (float,int)
            and math.isfinite(duration) and 1 <= duration <= 3, "Use 1 to 3 seconds")
    frames = round(duration * 30)
    current, header = row_parts(data)
    old = row_parts(previous)[0] if previous else {}
    parked = report.get("archive", [])
    retired = {a["id"]:a for a in parked}
    require(len(retired)==len(parked) and not old.keys() & retired.keys(), "Ambiguous archive IDs")
    actions = {}
    lists = {n["id"]:n for n in header if n["name"].endswith(".list")}
    panel_bounds = {n["id"]:n["bounds"] for n in header if n["name"].endswith(".panel")}
    bottom = {}
    for rid, items in current.items():
        row = items[0]
        group = lists[row["parent"]]
        count = group["count"]
        if group.get("layout") == "vertical":
            container = panel_bounds[group["parent"]]
            area, cell = group["bounds"], row["bounds"]
            x, y = area["x"]+cell["x"], area["y"]+cell["y"]
            require(0 <= x <= container["width"]-cell["width"]
                    and 0 <= y <= container["height"]-cell["height"],
                    "Row outside panel. Increase panel capacity before importing: "+rid)
            if row["parent"] in bottom:
                gap = y-bottom[row["parent"]]
                require(gap>=0 and abs(gap-group.get("gap",0))<=1,
                        "Save the new order and check row gaps at "+rid)
            bottom[row["parent"]] = y+cell["height"]
        index = int(row["name"].split(".")[-1])-1
        action = "keep" if rid in old else "restore" if rid in retired else "add"
        key = signature(items)
        if action == "restore":
            require(key == retired[rid]["signature"], "Archived ID reused: "+rid)
        start = round((frames-30)*index/max(1,count-1))
        if mode == "smart":
            require(count <= frames-29, "Insufficient frames for staggered entries")
        picture = next((n["fill"] for n in items if n["name"]=="image"), None)
        orig = next((n["fill"] for n in old.get(rid,[]) if n["name"]=="image"), None)
        if action == "restore":
            orig = retired[rid].get("picture")
        replace = bool(picture and picture != orig and action!="add")
        actions[rid] = dict(action=action, start=start, replace=replace, signature=key)
    return dict(mode=mode, frames=frames, actions=actions,
                retire={i:signature(nodes) for i,nodes in old.items() if i not in current})


def prior_values(data, report):
    require(report["source"] == data["source"] and report["revision"] == data["revision"],
            "Wrong revision")
    require(data.get("assets", {}) == report.get("assets", {}), "Different image revision")
    ts = {x["id"]: x for x in report["texts"]}
    data["bindings"] = {row["id"]:{k:row[k] for k in ("cellId","layerId","parentId")}
                        for row in report.get("rows",[])}
    data["imageIds"] = {row["id"]:row["image"][:2] for row in report.get("rows",[]) if row.get("image")}
    data["textIds"] = {k:t.get("layerId") for k,t in ts.items()}
    for n in data["nodes"]:
        if n["type"] == "text":
            t = ts[n["id"]]
            n.update(rendered=t["content"], measured=t["singleWidth"], keep=t["keepBreak"])


def prepare(path, previous=None, keep=(), readback=False, mode="smart", duration=2.5):
    path = path.absolute()
    root = path.parent.parent
    data = load(path)
    v = valid_revision(data["revision"])
    require(path == root/"核验"/(v+"_layout.json"), "Expected captured layout")
    old, prev, report = None, {}, {}
    if readback:
        report = load(path.with_name(v+"_AE.json"))
        keep = [t["id"] for t in report["texts"] if t["keepBreak"]]
    if previous:
        valid_revision(previous)
        require(previous != v and not readback, "Choose a distinct revision")
        old = load(path.with_name(previous+"_layout.json"))
        require(old["revision"] == previous, "Previous revision mismatch")
        prev = load(path.with_name(previous+"_AE.json"))
        inherited = {t["id"] for t in prev["texts"] if t["keepBreak"]}
        inspect(old, root, inherited)
        inherited.update(a["product"] for a in prev.get("archive",[]) if a["keepBreak"])
        keep = set(keep) | (inherited & {n["id"] for n in data["nodes"]})
    panels = inspect(data, root, keep)
    if readback:
        prior_values(data, report)
    if previous:
        compatible(old, data)
        prior_values(old, prev)
    plan = report.get("plan") if readback else sync_plan(data, old, prev, mode, duration)
    payload = dict(current=data, previous=old, panels=panels, readback=readback,
                   plan=plan, archive=(report if readback else prev).get("archive",[]))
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


def close_value(a,b):
    if isinstance(a,list) and isinstance(b,list):
        return len(a)==len(b) and all(close_value(x,y) for x,y in zip(a,b))
    if type(a) in (float,int) and type(b) in (float,int):
        return abs(a-b) < .0001
    return a == b


def verify_motion(before, after, plan=None, archive=()):
    original = {n["id"]:n for n in before}
    current = {n["id"]:n for n in after}
    require(len(original)==len(before) and len(current)==len(after) and current, "Duplicate row")
    if not plan:
        require(original.keys()==current.keys(), "Row count changed")
        for key, prior in original.items():
            fields = ("name","layerId","parentId","cellId","motionName","keys","samples","image")
            require(all(prior.get(k)==current[key].get(k) for k in fields), "Lost binding or animation "+key)
        return
    acts = plan["actions"]
    parked = {a["id"]:a for a in archive}
    require(current.keys()==acts.keys() and not current.keys() & parked.keys()
            and len(parked)==len(archive), "Inconsistent archive")
    require(original.keys()-current.keys()==plan["retire"].keys(), "Unexpected removals")
    for key, old in original.items():
        new = current.get(key) or parked.get(key)
        require(new and all(old[k]==new[k] for k in ("layerId","parentId","cellId","motionName")),
                "Lost layer "+key)
        if key not in current:
            require(close_value(old["keys"],new["keys"]), "Archived animation changed")
            continue
        require(acts[key]["action"]=="keep" and old["span"]==new["span"]
                and close_value(old["extra"],new["extra"]), "Unexpected edit "+key)
        if old.get("image"):
            require(new["image"][0]==old["image"][0] and
                    (acts[key]["replace"] or new["image"]==old["image"]), "Lost image binding")
        dt = 0
        if plan["mode"]=="smart" and old["timing"]:
            dt=acts[key]["start"]/30-old["timing"][0]
        shifted = [[[k[0]+dt]+k[1:] for k in track] for track in old["keys"]]
        require(close_value(shifted,new["keys"]), "Keyframe mismatch "+key)
        steps=round(dt*30)
        require(len(old["samples"])==len(new["samples"])==120, "Missing motion samples")
        if abs(dt*30-steps)<.0001:
            for frame, sample in enumerate(old["samples"]):
                if 0<=frame+steps<120:
                    require(close_value(sample,new["samples"][frame+steps]), "Curve drift "+key)
    for key,n in current.items():
        expected=acts[key]
        if expected["action"]=="keep":
            require(key in original, "Missing prior row")
        if expected["action"]=="add" and plan["mode"]=="manual":
            require(not n["timing"], "Manual insertion was animated")
        elif plan["mode"]=="smart" or expected["action"]=="add":
            require(n["timing"] and abs(n["timing"][0]*30-expected["start"])<.001
                    and n["timing"][1]*30 <= plan["frames"]+.001, "Timing mismatch "+key)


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
    if saved.get("plan"):
        acts = saved["plan"]["actions"]
        require(all(a["action"] in ("add", "keep", "restore") for a in acts.values()),
                "Invalid action")
        if not orig.get("before"):
            require(all(a["action"]=="add" for a in acts.values()), "Missing motion baseline")
    if "before" in orig:
        verify_motion(orig["before"], saved["rows"], saved.get("plan"), saved.get("archive",[]))
    elif saved.get("plan"):
        verify_motion([], saved["rows"], saved["plan"])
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
    cli.add_argument("--mode", choices=["smart","locked","manual"], default="smart")
    cli.add_argument("--duration", type=float, default=2.5)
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
    print(prepare(args.layout, args.previous, args.keep, args.action == "readback", args.mode, args.duration))
