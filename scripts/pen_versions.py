"""Pen adapter for the revision ledger. Files stay beside the user's board."""
import hashlib
import json
import secrets
import shutil
from collections import Counter
from pathlib import Path

from PIL import Image, ImageOps

from pen_bridge import load, require, valid_revision, write_new
from pen_capture import check_assets
from pen_scene import asset_path, digest
from pen_sync import layout_path, project_path, safe
from revision_book import RevisionBook

ACTIONS = ("fork", "review", "approve", "reject", "archive", "annotate")
STATUS = dict(legacy="历史版本", pending="待审核", base="起始副本", approved="已采用", rejected="已退回")


def record(root, rev, label):
    return safe(root / "核验" / (valid_revision(rev) + "_" + label))


def book_for(state):
    parents = {valid_revision(k): v["previous"] for k, v in state["history"].items()}
    return RevisionBook(state.get("workflow"), parents, state["current"])


def checksum(file):
    h = hashlib.sha256()
    with safe(file).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def fingerprint(root, rev):
    """Bind review to the saved candidate, not the mutable working Pen document."""
    paths = [layout_path(root, rev), root / "work" / rev / "pen" / "input.pen"]
    paths += [record(root, rev, f) for f in ("scene.json", "AE.json", "reopen.json",
                                            "AE.png", "reopen.png")]
    if not load(record(root, rev, "scene.json")).get("localDirect"):
        paths.append(record(root, rev, "Pen.png"))
    return digest([checksum(p) for p in paths])


def frozen(root, rev):
    return safe(root / "work" / valid_revision(rev) / "snapshot.aep")


def modified(root, rev, book):
    expected = book.versions[rev].get("projectHash")
    return bool(expected and checksum(project_path(root, rev)) != expected)


def validate_snapshot(root, rev, book):
    expected = book.versions[rev].get("fingerprint")
    if expected:
        require(fingerprint(root, rev) == expected,
                f"{rev} 的核验文件已变，请检查历史记录")
    scene = load(record(root, rev, "scene.json"))
    for node in scene["nodes"]:
        image = node.get("art") or node
        if image.get("media"):
            media = safe(root / asset_path(image["media"]))
            require(checksum(media) == image["checksum"], f"{rev} 的关联素材已变")


def make_thumbnail(root, rev):
    dest = record(root, rev, "thumb.png")
    if dest.exists():
        return
    with Image.open(record(root, rev, "AE.png"), formats=["PNG"]) as src:
        src = ImageOps.contain(src.convert("RGBA"), (224, 126), Image.Resampling.LANCZOS)
        thumb = Image.new("RGB", (224, 126), "#242528")
        thumb.paste(src, ((224-src.width)//2, (126-src.height)//2), src)
        with dest.open("xb") as out:
            thumb.save(out, format="PNG")


def version_state(book):
    return book.summary()


def display_status(book, rev):
    status = book.versions[rev]["status"]
    if status != "pending" or book.can_review(rev):
        return STATUS[status]
    if book.branch(rev)["archived"]:
        return "已归档"
    return "已有新版" if book.superseded(rev) else "非当前末版"


def version_rows(root, state, book):
    result = []
    for rev in sorted(state["history"], reverse=True):
        v, b = book.versions[rev], book.branch(rev)
        thumb = record(root, rev, "thumb.png")
        guard = book.guard(rev, state["board"])
        result.append(dict(
            revision=rev, previous=v["parent"], accepted=bool(state["history"][rev].get("accepted")),
            thumbnail=str(thumb) if thumb.is_file() else "", title=v.get("title", ""),
            author=v.get("author", "未标注"), summary=v.get("summary", "旧版记录"),
            date=v.get("date", "")[:16].replace("T", " "), branch=b["name"],
            status=display_status(book, rev), note=v.get("decision", {}).get("note", ""),
            canReview=book.can_review(rev), latest=b["tip"],
            baseline=book.baseline(rev) or "", confirmed=book.confirmed == rev,
            tip=b["tip"] == rev, archived=b["archived"], canArchive=book.can_archive(rev),
            token=guard,
        ))
    return result


def stored_file(root, name):
    require(name and Path(name).name == name
            and not any(c in "/\\:" or ord(c) < 32 for c in name)
            and Path(name).suffix.lower() == ".pen", "无效的方案文件名")
    return safe(root / name)


def check_source(book, head, path, adopted):
    """A stale panel/tab must never sync another branch's Pen file into this one."""
    if not head:
        return
    active = book.versions[head]["branch"]
    require(not book.branch(head)["archived"], "此方案已经归档，请新建方案")
    if adopted:
        return  # pen_exchange checked the exact source revision, board and receipt.
    owners = {v["branch"] for v in book.versions.values()
              if v.get("file", "").casefold() == path.name.casefold()}
    require(not owners or owners == {active}, "此稿属于另一方案，请在历史中切换版本")
    if active != "main" or path.name.lower().startswith("pen-branch-"):
        require(owners == {active}, "请选择此方案对应的 Pen 稿或经核对的回传副本")


def fork_file(root, rev, board, scene):
    """Restore original saved bytes and isolate every referenced Pen image."""
    work = safe(root / "work" / rev / "pen")
    raw = safe(work / "input.pen").read_bytes()
    layout = load(layout_path(root, rev))
    require(scene["board"] == layout["board"] == board and layout["revision"] == rev
            and scene["source"] == layout["source"] == hashlib.sha256(raw).hexdigest(),
            "历史源稿缺失或与工程不符")
    doc = json.loads(raw)
    assets = {}
    check_assets(doc, work, assets)
    require(assets == layout["assets"], "历史图片已变，无法创建独立方案")
    dest = stored_file(root, f"Pen-branch-{rev}-{secrets.token_hex(4)}.pen")
    folder = safe(dest.with_suffix(""))
    paths = {}
    if assets:
        folder.mkdir(exist_ok=False)
        for i, (url, expected) in enumerate(assets.items()):
            source = safe(work / asset_path(url))
            link = safe(folder / (str(i) + source.suffix.lower()))
            buf = source.read_bytes()
            require(hashlib.sha256(buf).hexdigest() == expected, "历史图片已变")
            with link.open("xb") as stream:
                stream.write(buf)
            paths[url] = link.relative_to(root).as_posix()

        def remap(node):
            if isinstance(node, dict):
                if "url" in node:
                    node["url"] = paths[node["url"]]
                for value in node.values():
                    remap(value)
            elif isinstance(node, list):
                for value in node:
                    remap(value)
        remap(doc)
        raw = json.dumps(doc, ensure_ascii=False, indent=2).encode()
    with dest.open("xb") as stream:
        stream.write(raw)
    return dest


def open_source(response, path, server, launch):
    response.update(file=str(path))
    if launch:
        try:
            from pen_capture import desktop
            with desktop(server) as (_, call):
                call("open_document", dict(uri=path.as_uri()))
        except (OSError, ValueError, RuntimeError, TimeoutError):
            response["message"] += " · Pen 未打开，请手动打开 " + path.name
    return response


def measured(root, scene):
    """Include the AE-only motion evidence even if both stills look identical."""
    if not scene:
        return {"nodes": []}
    proof = load(record(root, scene["revision"], "AE.json"))
    motion = {layer["id"]: layer["motion"] for layer in proof["layers"]}
    for layer in proof["layers"]:
        links = [m for m in proof.get("callouts", []) if m["target"] in (layer["layer"], layer.get("skin"))]
        if links:
            motion[layer["id"]] = dict(layer["motion"], callouts=links)
    result = dict(nodes=[dict(node, motion=motion.get(node["id"])) for node in scene["nodes"]],
                  revision=scene["revision"])
    # Prefer the saved, reopened project. Never invent evidence for an old AEP.
    if "review" in proof:
        reopened = load(record(root, scene["revision"], "reopen.json")).get("review")
        if isinstance(reopened, dict) and reopened.get("schema") == 1:
            result["review"] = reopened
            result["drift"] = reopened != proof["review"]
    return result


def coverage(before, after):
    """State exactly what is comparable. Missing data is not zero change."""
    missing, unreadable = [], []
    for scene in (before, after):
        if not scene.get("revision"):
            continue
        rev, evidence = scene["revision"], scene.get("review")
        if not evidence:
            missing.append(rev + " 缺少自建层动效和效果参数记录，本次无法逐项对比。")
            continue
        if scene.get("drift"):
            unreadable.append(rev + " 保存与重开时的属性记录有差异，按重开结果展示，请复核。")
        paths = evidence.get("unreadable", [])
        if paths:
            unreadable.append(f"{rev} 有 {len(paths)} 项属性未能读取，" + "、".join(paths[:6])
                              + (" 等" if len(paths) > 6 else ""))
    checked = "画板节点、托管层动效与标注"
    if not missing:
        checked += "、AE 自建层的时段与变换、关键帧和缓动、表达式设置、可读的效果参数"
    return dict(checked=checked, missing="\n".join(missing), unreadable="\n".join(unreadable),
                manual="请在 AE 播放核对整段画面。自建层内容、蒙版、预合成内部、表达式运行结果及插件内部状态需人工检查。")


def _timing_change(left, right):
    """An AE key stores time, value, then interpolation, ease and spatial metadata."""
    def keyed(value):
        return isinstance(value, list) and value and isinstance(value[0], list)

    if keyed(left) or keyed(right):
        if not (keyed(left) and keyed(right)):
            return "新增关键帧" if keyed(right) else "移除关键帧"
        if len(left) != len(right):
            return f"关键帧数量 {len(left)} → {len(right)}"
        labels = []
        for start, end, label in ((0,1,"时间"),(1,2,"值"),(2,None,"插值或缓动")):
            if any(x[start:end] != y[start:end] for x,y in zip(left,right)):
                labels.append(label)
        changed = [k[0] for pair in zip(left,right) if pair[0] != pair[1] for k in pair]
        span = f"{min(changed):.3f}" if min(changed) == max(changed) else f"{min(changed):.3f}–{max(changed):.3f}"
        return "关键帧" + "、".join(labels) + " · " + span + " 秒"
    if all(isinstance(v, (int, float)) for v in (left, right)):
        return f"{left:g} → {right:g}"
    return "数值变化"


def _property_changes(left, right, path):
    # AE has no persistent effect ID. Match a unique matchName even after a
    # rename. For repeated types use the display name and occurrence as well.
    if left == right:
        return
    multiplicity = Counter(p.get("type") for p in left) | Counter(p.get("type") for p in right)

    def indexed(items):
        seen, result = Counter(), {}
        for item in items:
            kind = item.get("type")
            key = (kind, item.get("name") if multiplicity[kind] > 1 else None)
            seen[key] += 1
            result[key, seen[key]] = item
        return result

    a, b = indexed(left), indexed(right)
    if [key for key in a if key in b] != [key for key in b if key in a]:
        yield path + " 顺序变化"
    for key in dict.fromkeys([*a, *b]):
        old, new = a.get(key), b.get(key)
        if old == new:
            continue
        item = new or old
        label = path + " / " + (item.get("name") or item.get("type") or "属性")
        if old is None or new is None:
            yield label + (" 新增" if old is None else " 移除")
            continue
        if old.get("name") != new.get("name"):
            yield label + " 更名"
        if old.get("enabled") != new.get("enabled"):
            yield label + " 启用状态变化"
        if old.get("expression") != new.get("expression"):
            yield label + " 表达式变化"
        if not (old.get("unreadable") or new.get("unreadable")):
            start, end = old.get("timing"), new.get("timing")
            if start and end and start[1] != end[1]:
                yield label + " · " + _timing_change(start[1], end[1])
        yield from _property_changes(old.get("parts", []), new.get("parts", []), label)


def _native_rows(before, after):
    if not after.get("review") or (before.get("revision") and not before.get("review")):
        return
    def by_id(scene):
        return {layer["id"]: layer for layer in scene.get("review", {}).get("layers", [])}
    old, new = by_id(before), by_id(after)
    for key in dict.fromkeys([*new, *old]):
        a, b = old.get(key, {}), new.get(key, {})
        if a == b:
            continue
        layer = b or a
        user = layer["role"] == "user"
        kind, fields = "修改", []
        if user and not (a and b):
            kind = "新增" if b else "移除"
            fields.append("AE 自建层")
        elif user:
            for k, label in (("name","名称"),("parent","父级"),("enabled","可见性"),
                             ("threeD","三维开关"),("range","时段或时间伸缩")):
                if a.get(k) != b.get(k):
                    fields.append(label + "变化")
            fields.extend(_property_changes(a.get("transform", []), b.get("transform", []), "变换"))
        if kind == "修改":
            if "effectsActive" in a and "effectsActive" in b and a["effectsActive"] != b["effectsActive"]:
                fields.append("整层效果" + ("已开启" if b["effectsActive"] else "已关闭"))
            fields.extend(_property_changes(a.get("effects", []), b.get("effects", []), "效果"))
        if fields:
            yield dict(id=f"AE #{key}", name=layer["name"], kind=kind, fields="\n".join(fields))


def change_rows(before, after):
    """Compare effective layout (including expanded components) by stable IDs."""
    def indexed(scene):
        return {node["id"]: (idx, node) for idx, node in enumerate(scene["nodes"])}

    def compact(value):
        s = str(value).replace("\n", " ").replace("\r", " ")
        return s if len(s) <= 42 else s[:41] + "…"

    a, b = indexed(before), indexed(after)
    labels = dict(text="文字", pos="位置", size="字号", angle="角度", opacity="不透明度",
                  parent="上级", title="名称", align="对齐", tracking="字距", leading="行距",
                  kind="类型", w="宽度", h="高度", color="颜色", face="字体", b="边界",
                  checksum="图片", fill="填充", art="材质", clip="裁切", radius="圆角", visible="可见性", motion="动效或图层时序")
    # Compare sibling order after insertions and deletions have been removed.
    common = {k for k in a.keys() & b.keys() if a[k][1].get("parent") == b[k][1].get("parent")}

    def order(items):
        positions, slots = {}, {}
        for key, (_, node) in items.items():
            if key in common:
                group = node.get("parent")
                positions[key] = slots.get(group, 0)
                slots[group] = positions[key] + 1
        return positions

    old_order, new_order = order(a), order(b)
    result = []
    for key in dict.fromkeys([*b, *a]):
        index, node = b.get(key) or a[key]
        fields = []
        if key in a and key in b:
            old_idx, old = a[key]
            if old_order.get(key) != new_order.get(key):
                fields.append("层序")
            for k in sorted(old.keys() | node.keys()):
                if k in ("url", "media") or old.get(k) == node.get(k):
                    continue
                if k == "art":
                    def material(item):
                        return {p: v for p, v in (item.get(k) or {}).items() if p not in ("url", "media")}
                    if material(old) == material(node):
                        continue
                label = labels.get(k, k)
                if k in ("text", "pos", "size", "angle", "opacity", "title", "align", "parent", "tracking"):
                    label += f" {compact(old.get(k))} → {compact(node.get(k))}"
                fields.append(label)
            if not fields:
                continue
            kind = "修改"
        else:
            kind = "移除" if key in a else "新增"
        result.append(dict(id=key, name=node.get("title") or key, kind=kind,
                           fields=" · ".join(fields) or node.get("kind", "")))
    result.extend(_native_rows(before, after))
    return result


def add_version(book, root, path, scene, prior, fork):
    rev = scene["revision"]
    before, after = measured(root, prior), measured(root, scene)
    rows = change_rows(before, after)
    counts = [f"{k} {sum(r['kind'] == k for r in rows)}" for k in ("新增", "修改", "移除")]
    scope = coverage(before, after)
    if scope["missing"] or scope["unreadable"]:
        counts.append("部分属性待复核")
    make_thumbnail(root, rev)
    # The working AEP can subsequently receive hand animation. Keep the original
    # for an independent fork, without ever overwriting the animator's file.
    snapshot = frozen(root, rev)
    with project_path(root, rev).open("rb") as src, snapshot.open("xb") as out:
        shutil.copyfileobj(src, out)
    project_hash = checksum(snapshot)
    require(checksum(project_path(root, rev)) == project_hash, "保存快照时工程已更改")
    book.add(rev, scene["previous"], fork=fork, file=path.name,
             title="从 " + scene["previous"] + " 派生" if fork else "画板同步",
             summary="对上版 · " + " · ".join(counts), fingerprint=fingerprint(root, rev),
             projectHash=project_hash)


def manage(root, state, book, action, target, guard, title, author, note, verify):
    board = state["board"]
    book.check(target, board, guard)
    if action == "archive":
        book.archive(target)
        return dict(message="方案已归档，文件与历史保留")
    if action == "annotate":
        book.annotate(target, title, author)
        return dict(message="版本说明已保存")
    base = book.baseline(target)
    for rev in filter(None, (base, target)):
        validate_snapshot(root, rev, book)
        verify(root, board, rev)
        if book.versions[rev].get("projectHash"):
            require(checksum(frozen(root, rev)) == book.versions[rev]["projectHash"],
                    "历史 AE 快照已变，请核对备份")
    if action in ("approve", "reject"):
        require(not modified(root, target, book), "工作工程已另存修改，请先同步新版本再审核")
        book.decide(target, action, note, guard, context=board)
        return dict(message=target + (" 已设为确认稿，当前工程不变" if action == "approve"
                                     else " 已退回，保留原稿和修改记录"))
    from pen_review import render_review
    require(action == "review", "无效操作")
    make_thumbnail(root, target)
    details = next(v for v in version_rows(root, state, book) if v["revision"] == target)
    details["checks"] = "同步时已复检工程重开、图层和静帧。请另查整段播放、排版和素材。"
    blocked = modified(root, target, book)
    if blocked:
        details["canReview"] = False
        details["checks"] = "工作工程已更改，此处只显示原同步快照。请同步新版本后再作决定。"
    for rev in (base, target):
        if rev:
            sample = load(record(root, rev, "AE.json")).get("sample", {})
            details["checks"] += f" {rev} 取第 {sample.get('seconds', 3):.3f} 秒。"
            if sample.get("shared") is False:
                details["checks"] += "此版本的文字没有共同停留帧，请分段验收。"
    before = load(record(root, base, "scene.json")) if base else None
    previous = measured(root, before)
    selected = measured(root, load(record(root, target, "scene.json")))
    details["coverage"] = coverage(previous, selected)
    details["context"] = version_state(book)
    rows = change_rows(previous, selected)
    html = render_review(record(root, base, "AE.png") if base else None,
                         record(root, target, "AE.png"), rows, details)
    report = record(root, target, "review-" + secrets.token_hex(6) + ".html")
    write_new(report, html)
    if book.record_preview(target, board, guard, blocked=blocked):
        message = "请检查版本对比，再回到面板决定"
    else:
        message = "工作工程已更改，请同步新版本后再审核" if blocked else "版本对比仅供查阅"
    return dict(message=message, report=str(report), guard=guard, reviewBlocked=blocked,
                coverage=details["coverage"])
