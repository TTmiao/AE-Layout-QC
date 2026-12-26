"""Versioned free-form Pen artboards on Windows. Uses the same lease as list sync."""

import argparse
from dataclasses import dataclass
import hashlib
import json
import os
import re
import secrets
import sys
import time
from pathlib import Path

import pen_sync as host
import pen_local
import pen_versions as versions
from pen_artwork import capture, index_board
from pen_bridge import load, require, valid_revision, write_new
from pen_capture import check_assets, source_check
from pen_exchange import receipt, reconcile, same, write_copy
from pen_mapping import boards, inspect_layers, token
from pen_materials import listing, summary
from pen_scene import apply_fonts, changes, compile_scene, digest, font_choices, font_notes, pairs, revision_plan
from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent


def progress(number, title):
    """Optional panel stage events. Failure to deliver a hint cannot change a project."""
    ticket = os.getenv("PENQC_TICKET", "")
    home = os.getenv("APPDATA", "")
    if not home or not re.fullmatch("[a-f0-9]{32}", ticket):
        return
    try:
        file = host.safe(Path(home) / "AELayoutQC" / (ticket + ".progress"))
        if not file.parent.is_dir():
            return
        with file.open("a", encoding="utf8") as stream:
            stream.write(f"{number} {title}\n")
    except (OSError, ValueError):
        return


def record(root, rev, label):
    return host.safe(root / "核验" / (valid_revision(rev) + "_" + label))


def freeze_assets(root, scene):
    """AE must still open an older revision after a linked source has been replaced."""
    for node in scene["nodes"]:
        n = node.get("art") or node
        if n is node and n["kind"] != "image":
            continue
        source = host.safe(root / n["url"])
        payload = source.read_bytes()
        key = n["checksum"]
        require(hashlib.sha256(payload).hexdigest() == key, "Image changed during sync")
        file = host.safe(root / "核验" / "media" / (key + source.suffix.lower()))
        file.parent.mkdir(parents=True, exist_ok=True)
        if file.exists():
            require(file.read_bytes() == payload, "Unexpected file in image store")
        else:
            with file.open("xb") as stream:
                stream.write(payload)
        n["media"] = file.relative_to(root).as_posix()


def make_job(root, scene, prior, proof, plan, readback, inspect=None):
    rev = scene["revision"]
    suffix = "_reopen" if readback else ""
    job = root / ("Pen_" + rev + suffix + ".jsx")
    if inspect:
        lane = host.safe(root / "work" / rev)
        lane.mkdir(parents=True, exist_ok=True)
        job = host.safe(lane / ("read-" + secrets.token_hex(8) + ".jsx"))
    data = dict(scene=scene, old=prior, plan=plan, evidence=proof, check=readback, inspect=inspect)
    body = json.dumps(data, ensure_ascii=True, allow_nan=False, indent=1).replace("#", r"\u0023")
    write_new(job, canvas_source(body))
    return job


def canvas_source(body):
    source = (HERE / "pen_canvas.jsxinc").read_text("utf-8")
    require(source.count("// QC_TEXT_ENGINE") == 1, "Missing text engine slot")
    source = source.replace("// QC_TEXT_ENGINE", (HERE / "text_motion.jsxinc").read_text("utf-8"))
    require(source.count("// QC_SEQUENCE_ENGINE") == 1, "Missing timing engine slot")
    source = source.replace("// QC_SEQUENCE_ENGINE", (HERE / "motion_plan.jsxinc").read_text("utf-8"))
    require(source.count("// QC_LINKS_ENGINE") == 1, "Missing callout engine slot")
    source = source.replace("// QC_LINKS_ENGINE", (HERE / "callouts.jsxinc").read_text("utf-8"))
    require(source.count("__CANVAS_JOB__") == 1, "Invalid JSX template")
    source = source.replace("__CANVAS_JOB__", body)
    return re.sub(r"[^\x00-\x7f]", lambda m: json.dumps(m[0])[1:-1], source)


def live_read(root, lease, scene, proof, action, ae, timeout, driver):
    """The host reads only a saved project with the same composition and layer IDs."""
    rev = scene["revision"]
    job = make_job(root, scene, None, proof, None, False, inspect=action)
    driver(root, lease, rev, rev, "inspect", job, ae, timeout)
    scan = load(host.safe(Path(str(job) + ".json")))
    require(not scan.get("error"), scan.get("error", "Inspection failed"))
    require(
        scan["board"] == proof["board"]
        and scan["revision"] == rev
        and scan["source"] == scene["source"]
        and [(v["id"], v["base"], v["layer"]) for v in scan["layers"]]
        == [(v["id"], v["base"], v["layer"]) for v in proof["layers"]],
        "Changed live layer identity",
    )
    image = None
    if action == "compare":
        image = host.safe(Path(str(job) + ".png"))
        end = time.monotonic() + timeout
        while True:
            try:
                with Image.open(image, formats=["PNG"]) as frame:
                    frame.verify()
                break
            except (OSError, SyntaxError):
                if time.monotonic() >= end:
                    raise TimeoutError("Timed out reading the AE frame")
                time.sleep(0.2)
    return scan, image


def compare_frame(root, scene, frame, current=False, sample=None):
    from pen_pixel_compare import review

    rev = scene["revision"]
    label = "live-" + secrets.token_hex(6) if current else "comparison"
    html = record(root, rev, label + ".html")
    report = review(record(root, rev, "Pen.png"), frame, html, scene, current, sample)
    return dict(report=str(html), changed=report["percent"], mae=report["mae"], sample=sample)


def inspect_result(scene, saved, reopened, prior=None):
    require(
        saved["revision"] == scene["revision"]
        and saved["source"] == scene["source"]
        and saved["board"] > 0
        and same(saved["layers"], reopened["layers"])
        and same(saved["users"], reopened["users"])
        and same(saved.get("sample", {}), reopened.get("sample", {}))
        and same(saved.get("callouts", []), reopened.get("callouts", []))
        and reopened["board"] == saved["board"]
        and reopened["source"] == saved["source"]
        and reopened["revision"] == saved["revision"],
        "Project differs after reopening",
    )
    expected = [n["id"] for n in scene["nodes"]]
    rows = saved["layers"]
    require([n["id"] for n in rows if not n["parked"]] == expected, "Missing nodes or stacking order")
    index = {n["id"]: n for n in rows}
    require(len(rows) == len(index) == len(set(n["layer"] for n in rows)), "Duplicate AE identity")
    if prior:
        require(prior["board"] == saved["board"], "Wrong composition")
        renamed = dict(scene.get("bindings", []))
        for n in prior["layers"]:
            row = index[renamed.get(n["id"], n["id"])]
            require(
                n["layer"] == row["layer"] and n["base"] == row["base"], "AE layer replaced: " + n["id"]
            )
    for source, target in scene.get("copies", []):
        for prop in ("position", "scale", "rotation", "opacity"):
            keys = index[source]["motion"][prop][1]
            if isinstance(keys, list) and keys and isinstance(keys[0], list):
                require(same(keys, index[target]["motion"][prop][1]), "Copy mismatch at " + target)
    for before in saved["before"]:
        now = index[before["id"]]
        require(
            same(before["motion"], now["motion"]) and before["layer"] == now["layer"],
            "Animation changed: " + before["id"],
        )
    require(saved["usersBefore"] == saved["users"], "Unmanaged AE layers changed")
    require(same(saved.get("calloutsBefore", []), saved.get("callouts", [])), "Callouts changed during sync")
    for n in scene["nodes"]:
        row = index[n["id"]]
        require(
            row["parent"] == n["parent"]
            and same(n["pos"], row["pos"])
            and same(n["angle"], row["angle"])
            and same(n["opacity"], row["opacity"]),
            "Layout mismatch at " + n["id"],
        )
        if n["kind"] == "text":
            style = row["text"]
            require(
                same(style["size"], n["size"])
                and style["content"] == n["text"]
                and ("align" not in style or style["align"] == n.get("align", "left")),
                "Changed text at " + n["id"],
            )


def verify(root, board, rev):
    scene = load(record(root, rev, "scene.json"))
    saved = load(record(root, rev, "AE.json"))
    read = load(record(root, rev, "reopen.json"))
    require(
        scene["revision"] == rev and scene["board"] == board and host.project_path(root, rev).is_file(),
        "Invalid canvas revision",
    )
    prior = scene.get("previous")
    inspect_result(scene, saved, read, load(record(root, prior, "AE.json")) if prior else None)
    labels = ("AE", "reopen") if scene.get("localDirect") else ("AE", "reopen", "Pen")
    frames = [record(root, rev, key + ".png") for key in labels]
    images = []
    for path in frames:
        with Image.open(path, formats=["PNG"]) as im:
            require(im.size == (scene["width"], scene["height"]), "Frame dimensions do not match")
            images.append(im.convert("RGBA"))
    require(
        not any(x[1] for x in ImageChops.difference(*images[:2]).getextrema()),
        "Rendered pixels changed after reopening",
    )
    return scene, saved


READ_ONLY = ("diff", "status", "mapping", "boards")
ACTIONS = ("sync", "diff", "status", "open", "rollback", "pull", "compare", "boards", "mapping") + versions.ACTIONS


def _validate(action, file, timeout, target, guard, bind, reuse, follow, open_copy):
    path = host.safe(Path(file).absolute())
    require(
        path.suffix.lower() == ".pen"
        and action in ACTIONS,
        "Choose a saved local .pen file and a supported action",
    )
    require(0 < timeout <= 1800 and (not target or action in ("rollback",) + versions.ACTIONS),
            "Invalid options")
    if action in versions.ACTIONS:
        require(target and re.fullmatch(r"V[0-9]{2}", target) and guard, "请从历史选择版本")
    require(action == "sync" or not (bind or reuse or follow), "Use layer mappings only with sync")
    require(not open_copy or action in ("pull", "fork", "rollback"), "Invalid open-copy option")
    pairs(bind)
    pairs(reuse)
    return path


def _fork_source(path, board, book, target, guard, name):
    root, current = path.parent, book.current
    book.check(target, board, guard)
    # Pre-ledger histories have no filename. Keep the user's current Pen
    # working file as the main branch entry point, never rewrite its bytes.
    if not book.versions[current].get("file"):
        versions.check_source(book, current, path, None)
    for entry in book.versions.values():
        if entry["branch"] == "main" and not entry.get("file"):
            entry["file"] = path.name
    name = book.branch_name(name)
    versions.validate_snapshot(root, target, book)
    source, _ = verify(root, board, target)
    if book.versions[target].get("projectHash"):
        require(versions.checksum(versions.frozen(root, target)) == book.versions[target]["projectHash"],
                "历史 AE 快照已变，停止派生")
    path = versions.fork_file(root, target, board, source)
    return path, name


@dataclass
class _Session:
    """One canvas action inside the existing lease. A fork's source can differ from the editor."""
    path: Path
    board: str
    state_path: Path
    state: dict
    book: versions.RevisionBook
    head: str | None
    delta: dict
    lease: object
    ae: Path | None
    timeout: float
    driver: object

    @property
    def root(self):
        return self.path.parent

    def result(self, version, message, status="pass"):
        project = str(host.project_path(self.root, version)) if version else None
        return dict(
            status=status,
            board=self.board,
            revision=version,
            project=project,
            versionState=versions.version_state(self.book),
            message=message,
            diff=self.delta,
        )

    def publish(self, version):
        self.state["current"] = version
        self.state["workflow"] = self.book.data
        host.publish_state(self.state_path, self.state)
        self.book.current = version

    def open_version(self, action, target, server, open_copy):
        root, head, book = self.root, self.head, self.book
        history = self.state["history"]
        require(head, "No saved version for this artboard")
        dest = head if action == "open" else target or history[head]["previous"]
        require(dest in history and (action == "open" or dest != head), "No such previous version")
        require(not book.branch(dest)["archived"], "归档版本可查看对照或新建方案")
        other = book.branch(dest) is not book.branch(head)
        switch = None
        filename = book.versions[dest].get("file")
        # A freshly reopened panel can still point to a different branch.
        if other or (action == "open" and filename and filename != self.path.name):
            require(filename, "缺少原稿路径，请从旧版新建方案")
            switch = versions.stored_file(root, filename)
            if switch.is_file():
                index_board(load(switch), self.board)
            else:
                require(not other, "找不到对应方案的 Pen 文件，请恢复原路径")
                switch = None
        progress(35, "验证历史工程")
        verify(root, self.board, dest)
        progress(70, "打开已验收项目")
        if action == "rollback":
            host.rollback(root, self.lease, dest, head, self.driver, self.publish, self.ae, self.timeout)
        else:
            self.driver(root, self.lease, dest, head, action, None, self.ae, self.timeout)
        warning = " · 工作工程已改动，与历史快照不同" if versions.modified(root, dest, book) else ""
        response = self.result(dest, "已打开 AE 版本，Pen 文件内容未回退" + warning)
        if switch:
            return versions.open_source(response, switch, server, open_copy)
        return response

    def inspect(self, action, prior, report, raw, doc, old_layout, server, open_copy):
        root, head, path = self.root, self.head, self.path
        if action == "pull":
            versions.check_source(self.book, head, path, None)
        require(head, "Synchronize the artboard first")
        progress(36, "读取 AE 已保存图层")
        actual, image = live_read(root, self.lease, prior, report, action, self.ae, self.timeout, self.driver)
        if action == "compare":
            progress(76, "对照像素和差异区域")
            comparison = compare_frame(root, prior, image, True, actual.get("sample"))
            return dict(
                self.result(
                    head,
                    f"上次 Pen 参考帧与当前 AE · 差异 {comparison['changed']:.2f}% · 见核验目录",
                ),
                **comparison,
            )
        original = host.safe(root / "work" / head / "pen" / "input.pen")
        require(
            hashlib.sha256(original.read_bytes()).hexdigest() == prior["source"],
            "Missing or changed Pen snapshot",
        )
        progress(72, "比较两端字段及母版")
        merged, edits, accepted = reconcile(doc, old_layout, prior, report, actual, load(original))
        progress(88, "准备独立 Pen 副本")
        dest = write_copy(path, raw, merged, edits, accepted, prior, report)
        if not dest:
            return self.result(head, "没有可回传的静态变更，动画保持在 AE", "unchanged")
        message = f"{len(edits)} 个节点已回传至新副本，原稿不变"
        if open_copy:
            try:
                from pen_capture import desktop

                with desktop(server) as (_, call):
                    call("open_document", dict(uri=dest.as_uri()))
            except (OSError, ValueError, RuntimeError, TimeoutError):
                message += " · Pen 未打开，请手动打开新副本"
        return dict(
            self.result(head, message),
            copy=str(dest),
            edits=edits,
        )

    def apply(self, scene, prior, report, plan, raw, fork_name, binding, adopted):
        """Dispatch once, reopen and verify before publishing. Retain recovery on partial failure."""
        root, head, rev = self.root, self.head, scene["revision"]
        current = self.state["current"]
        driver, lease, ae, timeout = self.driver, self.lease, self.ae, self.timeout
        first = make_job(root, scene, prior, report, plan, False)
        second = make_job(root, scene, None, None, None, True)
        require(self.path.read_bytes() == raw, "Pen file changed, retry")
        switched = False
        try:
            if fork_name and head != current:
                driver(root, lease, head, current, "rollback", None, ae, timeout)
                switched = True
            progress(57, "AE 检查依赖并另存")
            driver(root, lease, rev, head, "import", first, ae, timeout)
            progress(78, "重开工程并检查关键帧")
            driver(root, lease, rev, rev, "reopen", second, ae, timeout)
            progress(91, "核对图层和渲染结果")
            _, measured = verify(root, self.board, rev)
            comparison = {}
            if not scene.get("localDirect"):
                progress(95, "生成差异分布和报告")
                comparison = compare_frame(root, scene, record(root, rev, "AE.png"), sample=measured.get("sample"))
            versions.add_version(self.book, root, self.path, scene, prior, fork_name)
            history = self.state["history"]
            history[rev] = dict(previous=head, binding=binding, nativeAlignment=True, rootClip=True)
            if adopted:
                history[rev]["accepted"] = self.path.name
            progress(99, "记录新版本")
            self.publish(rev)
            return comparison
        except Exception as exc:
            if current and not isinstance(exc, TimeoutError) and (switched or host.project_path(root, rev).exists()):
                try:
                    failed = rev if host.project_path(root, rev).exists() else head
                    driver(root, lease, current, failed, "recover", None, ae, timeout)
                except Exception as recovery:
                    raise RuntimeError(f"{exc}. Check the candidate in AE: {recovery}") from exc
            raise


def _binding(root, doc, nodes, old_layout, previous, delta):
    """Compute the document identity and include same-path asset replacements in the diff."""
    assets = {}
    check_assets(doc, root, assets)
    has_refs = any(n["type"] == "ref" for n in nodes)
    themed = doc.get("variables") or doc.get("themes") or doc.get("theme") or any(
        p.get("theme") for p in doc["children"] if p.get("type") == "page")
    try:
        plan_view = listing(nodes)
    except (ValueError, TypeError, KeyError, AttributeError):
        # The raw preview can contain unresolved paint variables. Do not require
        # local measurement to open a verified snapshot or return existing edits.
        if not (themed or has_refs):
            raise
        plan_view = listing([])
        plan_view["instances"] = [n["id"] for n in nodes if n["type"] == "ref"]
        plan_view["approximate"] = [nodes[0]["id"]]
    # References can depend on a component or variant outside the selected tree.
    deps = doc if has_refs or themed else doc.get("variables")
    binding = digest([nodes, assets, deps])
    if plan_view["instances"] and old_layout and previous["binding"] != binding:
        delta["changed"] += [k for k in plan_view["instances"] if k not in delta["changed"]]
    if old_layout:
        for n in nodes:
            val = n.get("fill")
            if isinstance(val, dict) and val.get("url") in assets:
                url = val["url"]
                if old_layout["assets"].get(url) != assets[url] and n["id"] not in delta["changed"]:
                    delta["changed"].append(n["id"])
    return assets, plan_view, binding


def _prepare(session, prior, raw, nodes, assets, adopted, server, bind, reuse, follow, fork, fonts, local_item=None):
    root, path, board = session.root, session.path, session.board
    head, book = session.head, session.book
    rev = host.reserve(root)
    if local_item is not None:
        progress(25, "仅本地 · " + local_item[3] + "画板")
        data = pen_local.store(local_item, path, rev)
    else:
        progress(25, "Pen 实测尺寸与外观")
        layout = capture(path, rev, board, server)
        require(layout == host.layout_path(root, rev), "Unexpected capture path")
        data = load(layout)
    require(
        data["board"] == board and data["source"] == hashlib.sha256(raw).hexdigest(),
        "Source changed during capture",
    )
    progress(45, "建立图层关系和素材快照")
    scene = compile_scene(data)
    if local_item is not None:
        pen_local.mark(scene, data, local_item)
    if fonts:
        apply_fonts(scene, fonts)
        scene["fontMap"] = fonts
    # Compare raw structure and assets independently of expanded components.
    require(
        nodes == data["nodes"] and assets == data["assets"],
        "Source node mismatch",
    )
    freeze_assets(root, scene)
    plan = revision_plan(
        scene, prior, prior.get("parked", []) if prior else [], bind, reuse, follow
    )
    if adopted:
        require(
            {n["id"] for n in adopted["edits"]} <= {n["id"] for n in scene["nodes"]},
            "Keep returned nodes through the first sync",
        )
        plan.update(adopt=adopted["edits"], returns=adopted["layers"])
    for key in ("cross", "copies", "bindings", "follow"):
        if key in plan:
            scene[key] = plan[key]
    scene.update(previous=head, parked=plan["parked"])
    write_new(record(root, rev, "scene.json"), json.dumps(scene, ensure_ascii=False, indent=1))
    if fork and book.versions[head].get("projectHash"):
        plan["useSnapshot"] = versions.modified(root, head, book)
    return data, scene, plan


def run(
    action,
    file,
    board=None,
    ae=None,
    server=None,
    timeout=120,
    target=None,
    driver=host.dispatch,
    bind=None,
    reuse=None,
    follow=False,
    reviewed=None,
    open_copy=False,
    guard=None, name="", title="", author="", note="", font_map="", local=False, expected_source=None,
):
    """Mutations always require one clean, known AE instance and a nonexpired lease."""
    path = _validate(action, file, timeout, target, guard, bind, reuse, follow, open_copy)
    require(not local or (action in ("sync", "fork") and not open_copy), "仅本地模式不启动 Pen")
    root = path.parent
    fork = action == "fork"
    require(not font_map or action == "sync", "Font mappings require free canvas sync")
    fonts = font_choices(font_map)
    with (host.nullcontext() if action in READ_ONLY else host.exclusive(root)) as lease:
        progress(6, "读取 Pen 保存稿")
        raw = path.read_bytes()
        doc = pen_local.document(raw) if local else json.loads(raw)
        if action == "boards":
            options = boards(doc)
            return dict(status="pass", boards=options, message=f"找到 {len(options)} 个画板")
        board, indexed = index_board(doc, board)
        state_path = host.safe(root / "核验" / ("canvas-" + digest(board)[:20] + ".json"))
        state = load(state_path) if state_path.exists() else dict(board=board, current=None, history={})
        head, history = state["current"], state["history"]
        require(state["board"] == board and (not head or head in history), "Damaged artboard history")
        host.begin_request(root, lease, state_path, head, action, ae, timeout)
        book = versions.book_for(state)
        current = head
        if fork:
            path, name = _fork_source(path, board, book, target, guard, name)
            raw = path.read_bytes()
            doc = json.loads(raw)
            board, indexed = index_board(doc, board)
            head = target
        old_layout = load(host.layout_path(root, head)) if head else None
        nodes = list(indexed.values())
        delta = changes(old_layout["nodes"] if head else [], nodes)
        stamp = token(head, board, raw)
        require(not reviewed or reviewed == stamp, "排版稿或版本有变化，请重新查看图层绑定")

        session = _Session(path, board, state_path, state, book, head, delta, lease, ae, timeout, driver)
        result = session.result
        if action in versions.ACTIONS and not fork:
            details = versions.manage(root, state, book, action, target, guard,
                                      title, author, note, verify)
            session.publish(current)
            return dict(result(target, details.pop("message")), **details)
        if action in ("rollback", "open"):
            return session.open_version(action, target, server, open_copy)
        if action == "status":
            return dict(result(head, "已绑定" if head else "尚未绑定"),
                        confirmed=book.confirmed, history=versions.version_rows(root, state, book))
        if action == "mapping":
            require(head, "先同步一次画板，才能选择动效来源")
            scene = load(record(root, head, "scene.json"))
            return dict(
                result(head, "指定重画图层或复制关键帧，下一次同步生效"),
                mapping=inspect_layers(nodes, old_layout["nodes"], scene, stamp),
            )

        assets, plan_view, binding = _binding(root, doc, nodes, old_layout, history.get(head), delta)
        if expected_source is not None:
            require(digest([pen_local.sha(raw), assets]) == expected_source, "保存稿或图片已变化，请重新读取")
        rounded = nodes[0].get("clip") and nodes[0].get("cornerRadius")
        upgrade = bool(head and (not history[head].get("nativeAlignment")
                                 or (rounded and not history[head].get("rootClip"))))
        if action == "diff":
            hint = "升级图层对齐或圆角裁切，将另存一次新工程。\n" if upgrade else ""
            return dict(
                result(head, hint + "保存稿预检 · 组件和变量在同步时展开\n" + summary(plan_view)),
                appearance=plan_view,
                suggestions=inspect_layers(nodes, old_layout["nodes"], {}, stamp)["suggestions"]
                if head
                else [],
            )
        progress(14, "核对上版画板和验收记录")
        prior, report = verify(root, board, head) if head else (None, None)
        if fork:
            fonts = prior.get("fontMap", {})
        if action in ("pull", "compare"):
            require(action != "compare" or not prior or not prior.get("localDirect"),
                    "此版本为本地直读，没有 Pen 参考帧。如需对照，请选择 Pen 实测后同步。")
            return session.inspect(action, prior, report, raw, doc, old_layout, server, open_copy)

        adopted = receipt(path, prior, report, history, board, raw=raw)
        if not fork:
            versions.check_source(book, head, path, adopted)
        if (not fork and head and history[head]["binding"] == binding and not adopted
                and (not prior.get("localDirect") or (local and prior.get("localEngine") == pen_local.ENGINE))
                and prior.get("fontMap", {}) == fonts
                and not upgrade and not versions.modified(root, head, book)):
            require(not (bind or reuse), "No new targets on the saved board")
            return result(head, "画板未改变，保留当前 AE 版本", "unchanged")
        item = pen_local.plan(path, raw, doc, [board], assets, fonts)[board] if local else None
        data, scene, plan = _prepare(session, prior, raw, nodes, assets, adopted, server,
                                     bind, reuse, follow, fork, fonts, item)
        rev = scene["revision"]
        comparison = session.apply(scene, prior, report, plan, raw, name if fork else None,
                                   binding, adopted)
        response = dict(
            result(
                rev,
                f"{len(scene['nodes'])} 个节点 · 归档 {len(plan['parked'])} · 重开通过\n"
                + summary(data["appearance"]),
            ),
            appearance=data["appearance"],
            **comparison,
        )
        if fork:
            response["message"] = "已创建方案「" + name + "」，请编辑独立 Pen 副本后同步。"
            response = versions.open_source(response, path, server, open_copy)
        else:
            response["message"] += " · 待审核，确认稿未变"
        if local:
            response["message"] += "\n仅本地 · " + item[3] + "画板"
            if scene["localDirect"]:
                response["message"] += " · 无 Pen 参考帧，请核对文字和渐变"
            response["message"] += pen_local.warning_text([item])
        notes = font_notes(scene["nodes"])
        if notes:
            response["fontNotes"] = notes
            response["message"] += "\n请核对字体 · " + "、".join(notes)
        return source_check(response, path, raw, assets)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=ACTIONS,
    )
    parser.add_argument("file", type=Path)
    parser.add_argument("--board")
    parser.add_argument("--font-map", default="", help="Approved face keys, e.g. KEY=inter,KEY=arial")
    parser.add_argument(
        "--bind", action="append", metavar="OLD=NEW", help="Reconnect a deleted layer to a replacement"
    )
    parser.add_argument(
        "--reuse", action="append", metavar="OLD=NEW", help="Copy transform keys to a new layer"
    )
    parser.add_argument(
        "--follow", action="store_true", help="Follow new animated ancestors, keeping local curves"
    )
    parser.add_argument("--target")
    parser.add_argument("--guard", help="Selected history row token")
    for field in ("name", "title", "author", "note"):
        parser.add_argument("--" + field, default="")
    parser.add_argument(
        "--open-copy", action="store_true", help="Open the new return copy in Pen Desktop"
    )
    parser.add_argument("--reviewed", help="Require an unchanged mapping preview")
    parser.add_argument("--server", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--local", dest="local", action="store_true", default=None, help="Use local files for sync/fork (default)")
    mode.add_argument("--measure", dest="local", action="store_false", help="Measure in Pen, may consume quota")
    parser.add_argument("--ae", type=Path)
    parser.add_argument("--timeout", type=float, default=120)
    args = parser.parse_args()
    if args.local is None:
        args.local = args.action in ("sync", "fork")
    try:
        result = run(**vars(args))
    except Exception as exc:
        result = dict(status="error", message=str(exc))
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))
    return int(result["status"] == "error")


if __name__ == "__main__":
    sys.exit(main())
