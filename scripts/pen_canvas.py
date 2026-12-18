"""Versioned free-form Pen artboards on Windows. Uses the same lease as list sync."""

import argparse
import hashlib
import json
import os
import re
import secrets
import sys
import time
from pathlib import Path

import pen_sync as host
from pen_artwork import capture, index_board
from pen_bridge import load, require, valid_revision, write_new
from pen_capture import check_assets
from pen_exchange import receipt, reconcile, same, write_copy
from pen_mapping import boards, inspect_layers, token
from pen_materials import listing, summary
from pen_scene import changes, compile_scene, digest, pairs, revision_plan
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
    source = (HERE / "pen_canvas.jsxinc").read_text("utf-8")
    require(source.count("__CANVAS_JOB__") == 1, "Invalid JSX template")
    source = source.replace("__CANVAS_JOB__", body)
    write_new(job, re.sub(r"[^\x00-\x7f]", lambda m: json.dumps(m[0])[1:-1], source))
    return job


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


def compare_frame(root, scene, frame, current=False):
    from pen_pixel_compare import review

    rev = scene["revision"]
    label = "live-" + secrets.token_hex(6) if current else "comparison"
    html = record(root, rev, label + ".html")
    report = review(record(root, rev, "Pen.png"), frame, html, scene, current)
    return dict(report=str(html), changed=report["percent"], mae=report["mae"])


def inspect_result(scene, saved, reopened, prior=None):
    require(
        saved["revision"] == scene["revision"]
        and saved["source"] == scene["source"]
        and saved["board"] > 0
        and same(saved["layers"], reopened["layers"])
        and same(saved["users"], reopened["users"])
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
    frames = [record(root, rev, key + ".png") for key in ("AE", "reopen", "Pen")]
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
):
    """Mutations always require one clean, known AE instance and a nonexpired lease."""
    path = host.safe(Path(file).absolute())
    require(
        path.suffix.lower() == ".pen"
        and action
        in ("sync", "diff", "status", "open", "rollback", "pull", "compare", "boards", "mapping"),
        "Choose a saved local .pen file and a supported action",
    )
    require(0 < timeout <= 1800 and (not target or action == "rollback"), "Invalid options")
    require(action == "sync" or not (bind or reuse or follow), "Use layer mappings only with sync")
    require(not open_copy or action == "pull", "Open only a returned copy")
    pairs(bind)
    pairs(reuse)
    root = path.parent
    with (
        host.exclusive(root)
        if action not in ("diff", "status", "mapping", "boards")
        else host.nullcontext() as lease
    ):
        progress(6, "读取 Pen 保存稿")
        raw = path.read_bytes()
        doc = json.loads(raw)
        if action == "boards":
            options = boards(doc)
            return dict(status="pass", boards=options, message=f"找到 {len(options)} 个画板")
        board, indexed = index_board(doc, board)
        state_path = host.safe(root / "核验" / ("canvas-" + digest(board)[:20] + ".json"))
        state = load(state_path) if state_path.exists() else dict(board=board, current=None, history={})
        head, history = state["current"], state["history"]
        require(state["board"] == board and (not head or head in history), "Damaged artboard history")
        old_layout = load(host.layout_path(root, head)) if head else None
        nodes = list(indexed.values())
        delta = changes(old_layout["nodes"] if head else [], nodes)
        stamp = token(head, board, raw)
        require(not reviewed or reviewed == stamp, "排版稿或版本有变化，请重新查看图层绑定")

        def result(version, message, status="pass"):
            project = str(host.project_path(root, version)) if version else None
            return dict(
                status=status,
                board=board,
                revision=version,
                project=project,
                message=message,
                diff=delta,
            )

        def publish(version):
            state["current"] = version
            scratch = state_path.with_suffix("." + secrets.token_hex(8) + ".tmp")
            write_new(scratch, json.dumps(state, ensure_ascii=False, indent=2))
            scratch.replace(state_path)

        if action in ("rollback", "open"):
            require(head, "No saved version for this artboard")
            dest = head if action == "open" else target or history[head]["previous"]
            require(dest in history and (action == "open" or dest != head), "No such previous version")
            progress(35, "验证历史工程")
            verify(root, board, dest)
            progress(70, "打开已验收项目")
            driver(root, lease, dest, head, action, None, ae, timeout)
            if action == "rollback":
                publish(dest)
            return result(dest, "已打开验收版，Pen 原稿未改动")
        if action == "status":
            log = [
                dict(
                    revision=valid_revision(k), previous=v["previous"], accepted=bool(v.get("accepted"))
                )
                for k, v in sorted(history.items(), reverse=True)
            ]
            return dict(result(head, "已绑定" if head else "尚未绑定"), history=log)
        if action == "mapping":
            require(head, "先同步一次画板，才能选择动效来源")
            scene = load(record(root, head, "scene.json"))
            return dict(
                result(head, "指定重画图层或复制关键帧，下一次同步生效"),
                mapping=inspect_layers(nodes, old_layout["nodes"], scene, stamp),
            )
        assets = {}
        check_assets(doc, root, assets)
        plan_view = listing(nodes)
        # References can depend on a component or variant outside the selected tree.
        deps = doc if plan_view["instances"] else doc.get("variables")
        binding = digest([nodes, assets, deps])
        if plan_view["instances"] and old_layout and history[head]["binding"] != binding:
            delta["changed"] += [k for k in plan_view["instances"] if k not in delta["changed"]]
        if old_layout:
            for n in nodes:
                val = n.get("fill")
                if isinstance(val, dict) and val.get("url") in assets:
                    url = val["url"]
                    if old_layout["assets"].get(url) != assets[url] and n["id"] not in delta["changed"]:
                        delta["changed"].append(n["id"])
        upgrade = bool(head and not history[head].get("nativeAlignment"))
        if action == "diff":
            hint = "升级图层对齐检查，将另存一次新工程。\n" if upgrade else ""
            return dict(
                result(head, hint + "保存稿预检 · 组件内部与变量以同步时实测为准\n" + summary(plan_view)),
                appearance=plan_view,
                suggestions=inspect_layers(nodes, old_layout["nodes"], {}, stamp)["suggestions"]
                if head
                else [],
            )
        progress(14, "核对上版画板和验收记录")
        prior, report = verify(root, board, head) if head else (None, None)
        if action in ("pull", "compare"):
            require(head, "Synchronize the artboard first")
            progress(36, "读取 AE 已保存图层")
            actual, image = live_read(root, lease, prior, report, action, ae, timeout, driver)
            if action == "compare":
                progress(76, "对照像素和差异区域")
                comparison = compare_frame(root, prior, image, True)
                return dict(
                    result(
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
                return result(head, "没有可回传的静态变更，动画保持在 AE", "unchanged")
            message = f"{len(edits)} 个节点已回传至新副本，原稿不变"
            if open_copy:
                try:
                    from pen_capture import desktop

                    with desktop(server) as (_, call):
                        call("open_document", dict(uri=dest.as_uri()))
                except (OSError, ValueError, RuntimeError, TimeoutError):
                    message += " · Pen 未打开，请手动打开新副本"
            return dict(
                result(head, message),
                copy=str(dest),
                edits=edits,
            )
        adopted = receipt(path, prior, report, history, board)
        if head and history[head]["binding"] == binding and not adopted and not upgrade:
            require(not (bind or reuse), "No new targets on the saved board")
            return result(head, "画板未改变，保留当前 AE 版本", "unchanged")
        rev = host.reserve(root)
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
        first = make_job(root, scene, prior, report, plan, False)
        second = make_job(root, scene, None, None, None, True)
        require(path.read_bytes() == raw, "Pen file changed, retry")
        try:
            progress(57, "AE 检查依赖并另存")
            driver(root, lease, rev, head, "import", first, ae, timeout)
            progress(78, "重开工程并检查关键帧")
            driver(root, lease, rev, rev, "reopen", second, ae, timeout)
            progress(91, "核对图层和渲染结果")
            verify(root, board, rev)
            progress(95, "生成差异分布和报告")
            comparison = compare_frame(root, scene, record(root, rev, "AE.png"))
        except Exception as exc:
            if head and not isinstance(exc, TimeoutError) and host.project_path(root, rev).exists():
                try:
                    driver(root, lease, head, rev, "recover", None, ae, timeout)
                except Exception as recovery:
                    raise RuntimeError(f"{exc}. Check the candidate in AE: {recovery}") from exc
            raise
        history[rev] = dict(previous=head, binding=binding, nativeAlignment=True)
        if adopted:
            history[rev]["accepted"] = path.name
        progress(99, "记录新版本")
        publish(rev)
        return dict(
            result(
                rev,
                f"{len(scene['nodes'])} 个节点 · 归档 {len(plan['parked'])} · 重开通过\n"
                + summary(data["appearance"]),
            ),
            appearance=data["appearance"],
            **comparison,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=("sync", "diff", "status", "open", "rollback", "pull", "compare", "boards", "mapping"),
    )
    parser.add_argument("file", type=Path)
    parser.add_argument("--board")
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
    parser.add_argument(
        "--open-copy", action="store_true", help="Open the new return copy in Pen Desktop"
    )
    parser.add_argument("--reviewed", help="Require an unchanged mapping preview")
    parser.add_argument("--server", type=Path)
    parser.add_argument("--ae", type=Path)
    parser.add_argument("--timeout", type=float, default=120)
    args = parser.parse_args()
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
