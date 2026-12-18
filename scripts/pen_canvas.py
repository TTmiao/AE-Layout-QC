"""Versioned free-form Pen artboards on Windows. Uses the same lease as list sync."""

import argparse
import hashlib
import json
import math
import re
import secrets
import sys
from pathlib import Path

import pen_sync as host
from pen_artwork import capture, index_board
from pen_bridge import load, require, valid_revision, write_new
from pen_capture import check_assets
from pen_materials import listing, summary
from pen_scene import changes, compile_scene, digest, revision_plan
from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent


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


def make_job(root, scene, prior, proof, plan, readback):
    rev = scene["revision"]
    suffix = "_reopen" if readback else ""
    job = root / ("Pen_" + rev + suffix + ".jsx")
    data = dict(scene=scene, old=prior, plan=plan, evidence=proof, check=readback)
    body = json.dumps(data, ensure_ascii=True, allow_nan=False, indent=1).replace("#", r"\u0023")
    source = (HERE / "pen_canvas.jsxinc").read_text("utf-8")
    require(source.count("__CANVAS_JOB__") == 1, "Invalid JSX template")
    source = source.replace("__CANVAS_JOB__", body)
    write_new(job, re.sub(r"[^\x00-\x7f]", lambda m: json.dumps(m[0])[1:-1], source))
    return job


def same(first, second):
    if type(first) in (float, int) and type(second) in (float, int):
        return math.isclose(first, second, abs_tol=0.001, rel_tol=1e-6)
    if isinstance(first, list) and isinstance(second, list):
        return len(first) == len(second) and all(same(a, b) for a, b in zip(first, second))
    if isinstance(first, dict) and isinstance(second, dict):
        return first.keys() == second.keys() and all(same(v, second[k]) for k, v in first.items())
    return first == second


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
        for n in prior["layers"]:
            row = index[n["id"]]
            require(
                n["layer"] == row["layer"] and n["base"] == row["base"], "AE layer replaced: " + n["id"]
            )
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
                same(style["size"], n["size"]) and style["content"] == n["text"],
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


def run(action, file, board=None, ae=None, server=None, timeout=120, target=None, driver=host.dispatch):
    """Mutations always require one clean, known AE instance and a nonexpired lease."""
    path = host.safe(Path(file).absolute())
    require(
        path.suffix.lower() == ".pen" and action in ("sync", "diff", "status", "open", "rollback"),
        "Choose a saved local .pen file and a supported action",
    )
    require(0 < timeout <= 1800 and (not target or action == "rollback"), "Invalid options")
    root = path.parent
    with host.exclusive(root) if action not in ("diff", "status") else host.nullcontext() as lease:
        raw = path.read_bytes()
        doc = json.loads(raw)
        board, indexed = index_board(doc, board)
        state_path = host.safe(root / "核验" / ("canvas-" + digest(board)[:20] + ".json"))
        state = load(state_path) if state_path.exists() else dict(board=board, current=None, history={})
        head, history = state["current"], state["history"]
        require(state["board"] == board and (not head or head in history), "Damaged artboard history")
        old_layout = load(host.layout_path(root, head)) if head else None
        nodes = list(indexed.values())
        delta = changes(old_layout["nodes"] if head else [], nodes)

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
            verify(root, board, dest)
            driver(root, lease, dest, head, action, None, ae, timeout)
            if action == "rollback":
                publish(dest)
            return result(dest, "已打开验收版，Pen 原稿未改动")
        if action == "status":
            return result(head, "已绑定" if head else "尚未绑定")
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
        if action == "diff":
            return dict(
                result(head, "保存稿预检 · 组件内部与变量以同步时实测为准\n" + summary(plan_view)),
                appearance=plan_view,
            )
        prior, report = verify(root, board, head) if head else (None, None)
        if head and history[head]["binding"] == binding:
            return result(head, "画板未改变，保留当前 AE 版本", "unchanged")
        rev = host.reserve(root)
        layout = capture(path, rev, board, server)
        require(layout == host.layout_path(root, rev), "Unexpected capture path")
        data = load(layout)
        require(
            data["board"] == board and data["source"] == hashlib.sha256(raw).hexdigest(),
            "Source changed during capture",
        )
        scene = compile_scene(data)
        # Compare raw structure and assets independently of expanded components.
        require(
            nodes == data["nodes"] and assets == data["assets"],
            "Source node mismatch",
        )
        freeze_assets(root, scene)
        plan = revision_plan(scene, prior, prior.get("parked", []) if prior else [])
        scene.update(previous=head, parked=plan["parked"])
        write_new(record(root, rev, "scene.json"), json.dumps(scene, ensure_ascii=False, indent=1))
        first = make_job(root, scene, prior, report, plan, False)
        second = make_job(root, scene, None, None, None, True)
        require(path.read_bytes() == raw, "Pen file changed, retry")
        try:
            driver(root, lease, rev, head, "import", first, ae, timeout)
            driver(root, lease, rev, rev, "reopen", second, ae, timeout)
            verify(root, board, rev)
        except Exception as exc:
            if head and not isinstance(exc, TimeoutError) and host.project_path(root, rev).exists():
                try:
                    driver(root, lease, head, rev, "recover", None, ae, timeout)
                except Exception as recovery:
                    raise RuntimeError(f"{exc}. Check the candidate in AE: {recovery}") from exc
            raise
        history[rev] = dict(previous=head, binding=binding)
        publish(rev)
        return dict(
            result(
                rev,
                f"{len(scene['nodes'])} 个节点 · 归档 {len(plan['parked'])} · 重开通过\n"
                + summary(data["appearance"]),
            ),
            appearance=data["appearance"],
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("sync", "diff", "status", "open", "rollback"))
    parser.add_argument("file", type=Path)
    parser.add_argument("--board")
    parser.add_argument("--target")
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
