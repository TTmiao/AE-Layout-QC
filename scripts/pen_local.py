"""Read saved Pen JSON and verified local captures. No desktop or server dependencies."""
import hashlib
import io
import json
import re

from PIL import Image

from pen_artwork import index_board, resolve
from pen_bridge import load, require, valid_revision, write_new
from pen_materials import enabled, fallback, listing
from pen_scene import asset_path, compile_scene, digest
from pen_sync import layout_path, safe

ENGINE = 2


def sha(data):
    return hashlib.sha256(data).hexdigest()


def document(raw):
    try:
        doc = json.loads(raw)
        require(isinstance(doc, dict) and isinstance(doc.get("children"), list), "缺少画板")
        return doc
    except (ValueError, UnicodeError) as error:
        raise ValueError("仅本地读取需要已保存的 JSON 格式 .pen 文件。未调用 Pen。") from error


def _roots(path):
    """Only search the source's own revision store and sibling batch exports."""
    root = path.parent
    yield root
    if (path.name == "input.pen" and root.name == "pen" and re.fullmatch(r"V\d\d", root.parent.name)
            and root.parent.parent.name == "work"):
        yield root.parents[2]
    for folder in sorted(root.glob("Pen_Import_[0-9][0-9][0-9]*"), reverse=True):
        if re.fullmatch(r"Pen_Import_[0-9]{3,4}", folder.name) and folder.resolve() == folder:
            for part in folder.glob("data-[0-9][0-9][0-9]"):
                if part.resolve() == part:
                    yield part


def _png(path, size=None):
    raw = safe(path).read_bytes()
    with Image.open(io.BytesIO(raw), formats=["PNG"]) as image:
        require(not size or image.size == size, "Invalid reference size")
        image.verify()
    return raw


def _reuse(root, data, raw):
    """A matching filename alone is insufficient. Verify provenance, geometry and frozen media."""
    from pen_canvas import inspect_result

    rev = valid_revision(data["revision"])
    def record(label):
        return safe(root / "核验" / (rev + "_" + label))

    require(safe(root / "work" / rev / "pen" / "input.pen").read_bytes() == raw, "Stale snapshot")
    old = load(record("scene.json"))
    rebuilt = compile_scene(data)
    require(all(old[k] == rebuilt[k] for k in ("revision", "source", "board", "width", "height")),
            "Mismatched scene")
    inspect_result(old, load(record("AE.json")), load(record("reopen.json")))
    require(len(old["nodes"]) == len(rebuilt["nodes"]), "Mismatched layer count")
    for before, after in zip(old["nodes"], rebuilt["nodes"]):
        # Font choices and media locations belong to the previous AE job.
        def identity(node):
            normalized = {k: v for k, v in node.items() if k not in ("media", "originalFace", "art")}
            if "originalFace" in node:
                normalized["face"] = node["originalFace"]
            return normalized
        require(identity(before) == identity(after), "Mismatched local layout")
        require(before.get("art", {}).get("checksum") == after.get("art", {}).get("checksum"),
                "Mismatched material")
    direct = bool(old.get("localDirect"))
    require(not direct or data.get("localEngine") == ENGINE, "Local engine upgraded")
    require(direct == bool(data.get("localDirect")), "Mismatched measurement type")
    reference = None
    if direct or "localProof" in old:
        if not direct:
            reference = _png(record("Pen.png"), (old["width"], old["height"]))
        require(old.get("localProof") == proof(data, reference), "Modified local record")
    else:
        import pen_versions
        ledger = safe(root / "核验" / ("canvas-" + digest(data["board"])[:20] + ".json"))
        if ledger.is_file():
            book = pen_versions.book_for(load(ledger))
            require(book.versions[rev].get("fingerprint"), "Missing snapshot fingerprint")
            pen_versions.validate_snapshot(root, rev, book)
            reference = _png(record("Pen.png"), (old["width"], old["height"]))
        else:
            # Legacy batch records didn't bind their preview to the board.
            data["localDirect"] = True
            data["localEngine"] = ENGINE
    media = {}
    for node in data["resolved"]:
        if "art" in node:
            key = node["art"]["checksum"]
            require(re.fullmatch("[0-9a-f]{64}", key), "Invalid material key")
            payload = _png(root / "核验" / "media" / (key + ".png"))
            require(sha(payload) == key, "Modified material")
            media[key] = payload
            node["art"] = _art(key, fallback(node))
    return data, reference, media


def proof(data, reference):
    return digest([data, sha(reference) if reference else None])


def _art(key, reason):
    return dict(url="核验/media/" + key + ".png", checksum=key, fit="stretch", reason=reason)


def _measured(tree, fonts):
    """Use approved substitute metrics before placing siblings. Keep the source face for AE validation."""
    from pen_offline_layout import measure
    from pen_scene import face, font_key, replacement, WEIGHTS

    saved, pending = {}, [tree]
    while pending and fonts:
        node = pending.pop()
        pending.extend(node.get("children", []))
        if node["type"] == "text":
            info = face(node.get("fontFamily"), node.get("fontWeight", 400))
            option = fonts.get(font_key(info))
            if option:
                saved[node["id"]] = (node["fontFamily"], node.get("fontWeight", "normal"))
                alt = replacement(info, option)
                node.update(fontFamily=alt["family"], fontWeight=next(w for w, name in WEIGHTS.items()
                                                                    if name == alt["style"]))
    for row in measure(tree):
        node = row[0]
        if node["id"] in saved:
            node["fontFamily"], node["fontWeight"] = saved[node["id"]]
        yield row


def _direct(index, source, assets, doc, root, fonts=None):
    """Resolve a saved board in memory. No export, desktop, socket or online fallback."""
    from pen_components import expand
    from pen_paints import render

    board = next(iter(index))
    tree = expand(doc, board)
    lines = (json.dumps(row, allow_nan=False) for row in _measured(tree, fonts))
    nodes = resolve("\n".join(lines), index)
    if nodes[0].get("stroke"):
        nodes[0].setdefault("strokeAlignment", "center")
    media, warnings = {}, []
    by_id = {n["id"]: n for n in nodes}
    for n in nodes:
        key = n["id"]
        if n.get("localFontEstimate"):
            warnings.append("字体尺寸估算 " + key)
        if "localWrappedText" in n:
            warnings.append("自动换行 " + key)
        for fx in enabled(n.get("effect")):
            if fx.get("type") == "shadow" and fx.get("shadowType", "outer") == "outer":
                require(not fx.get("spread"), "外阴影扩散暂不支持 " + key)
            if fx.get("type") == "glass":
                warnings.append("玻璃使用背景模糊和着色近似，未模拟边缘折射 " + key)
        reason = fallback(n)
        if reason:
            require(n["type"] not in ("text", "group"), "请拆分文字或组的复杂填充 " + key)
            parent = by_id.get(n["parent"])
            box = n["bounds"]
            clipped = bool(parent and parent.get("clip") and not n.get("rotation")
                           and box["x"] == box["y"] == 0 and
                           all(box[k] == parent["bounds"][k] for k in ("width", "height")))
            payload = render(n, root, assets, clipped=clipped)
            checksum = sha(payload)
            n["art"] = _art(checksum, reason)
            media[checksum] = payload
    data = dict(board=board, nodes=list(index.values()), resolved=nodes, source=source,
                revision="V01", assets=assets, appearance=listing(nodes), localDirect=True,
                localEngine=ENGINE, localWarnings=warnings, localFonts=fonts or {})
    compile_scene(data)
    return data, None, media


def warning_text(items):
    notes = list(dict.fromkeys(w for item in items for w in item[0].get("localWarnings", [])))
    return "\n请复核 " + "、".join(notes[:5]) + (" 等" if len(notes) > 5 else "") if notes else ""


def plan(path, raw, doc, keys, assets, fonts=None):
    source = sha(raw)
    indexes = {key: index_board(doc, key)[1] for key in keys}
    plans = {}
    for root in _roots(path):
        if len(plans) == len(keys):
            break
        audit = root / "核验"
        if audit.resolve() != audit or not audit.is_dir():
            continue
        for file in sorted(audit.glob("V[0-9][0-9]_layout.json"), reverse=True):
            try:
                data = load(safe(file))
                key = data["board"]
                if (key not in indexes or key in plans or data["source"] != source or data["assets"] != assets
                        or data["nodes"] != list(indexes[key].values()) or file != layout_path(root, data["revision"])):
                    continue
                if data.get("localFonts", {}) != (fonts or {}):
                    continue
                plans[key] = (*_reuse(root, data, raw), "复用")
            except (ValueError, RuntimeError, TypeError, KeyError, IndexError, OSError, AttributeError, SyntaxError):
                # An incomplete or corrupt capture must never cause a desktop fallback.
                continue
    for key, index in indexes.items():
        if key not in plans:
            try:
                plans[key] = (*_direct(index, source, assets, doc, path.parent, fonts), "直读")
            except (ValueError, KeyError, TypeError, AttributeError, IndexError) as error:
                raise ValueError(f"仅本地无法还原画板 {key} · {error}。未调用 Pen。可简化后重试或手动选择 Pen 实测。") from error
    return plans


def store(plan_item, path, rev):
    data, reference, media, route = plan_item
    root = path.parent
    target = layout_path(root, rev)
    work = safe(root / "work" / rev / "pen")
    raw = path.read_bytes()
    require(sha(raw) == data["source"] and not target.exists() and not work.parent.exists(), "稿件或版本已改变")
    def put(file, buf, shared=False):
        safe(file).parent.mkdir(exist_ok=True, parents=True)
        if shared and file.exists():
            require(file.read_bytes() == buf, "本地素材校验失败")
        else:
            with file.open("xb") as stream:
                stream.write(buf)
    put(work / "input.pen", raw)
    for url, checksum in data["assets"].items():
        link = asset_path(url)
        buf = safe(root / link).read_bytes()
        require(sha(buf) == checksum, "引用素材已改变")
        put(work / link, buf, True)
    for checksum, buf in media.items():
        put(root / "核验" / "media" / (checksum + ".png"), buf, True)
    if reference:
        put(target.with_name(rev + "_Pen.png"), reference)
    data = dict(data, revision=rev, localRoute=route)
    target.parent.mkdir(exist_ok=True)
    write_new(target, json.dumps(data, ensure_ascii=False, indent=1, allow_nan=False))
    return data


def mark(scene, data, item):
    scene.update(localDirect=bool(data.get("localDirect")), localRoute=item[3], localProof=proof(data, item[1]))
    if data.get("localEngine"):
        scene["localEngine"] = data["localEngine"]
