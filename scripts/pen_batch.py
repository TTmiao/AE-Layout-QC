"""Append saved Pen artboards to a new copy of the current After Effects project."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image, ImageChops

import pen_canvas as canvas
import pen_local
import pen_sync as host
from pen_setup import setup_pen
from pen_artwork import capture, index_board
from pen_bridge import load, require, write_new
from pen_capture import check_assets, source_check
from pen_mapping import boards
from pen_scene import apply_fonts, asset_path, compile_scene, font_choices, font_key, font_notes, revision_plan


def options(project, destination, comp_id="", comp_name="", width="", height="", fps="", seconds="", fit="actual"):
    """Validate independently of the panel. Only the panel or CLI can supply the AE target."""
    prior = host.safe(Path(project)) if project else None
    if prior:
        require(prior.is_file() and prior.suffix.lower() in (".aep", ".aepx"), "请先保存本地 AE 工程")
    require(destination in ("boards", "existing", "new") and fit in ("actual", "contain"), "请选择导入目标")
    require(destination != "boards" or fit == "actual", "独立合成使用画板自身尺寸")
    custom = (comp_name, width, height, fps, seconds)
    require((destination == "existing") == bool(comp_id) and
            (all(custom) if destination == "new" else not any(custom)), "请检查合成参数")
    cfg = dict(mode=destination, fit=fit, id=0)
    if destination == "existing":
        require(prior and re.fullmatch("[1-9][0-9]{0,9}", comp_id), "请选择当前工程的已有合成")
        cfg["id"] = int(comp_id)
    if destination == "new":
        require(comp_name.strip() and len(comp_name) <= 80 and not re.search(r"[\x00-\x1f\x7f]", comp_name),
                "请输入 1 至 80 个字符的合成名称")
        require(all(re.fullmatch("[0-9]+", v) and 4 <= int(v) <= 30000 for v in (width, height)),
                "宽和高应为 4 至 30000 之间的整数")
        require(all(re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", v) for v in (fps, seconds)) and
                1 <= float(fps) <= 99 and float(seconds) <= 10800 and float(fps) * float(seconds) >= 1,
                "请检查帧率与时长")
        cfg.update(name=comp_name.strip(), width=int(width), height=int(height), fps=float(fps), seconds=float(seconds))
    return prior, cfg


def selected(doc, action, board):
    ids = [row["id"] for row in boards(doc)]
    if action == "batch" and not board:
        return ids
    require(action == "append" and board in ids, "请重新选择顶层画板")
    return [board]


def reserve_folder(root):
    for index in range(1, 10000):
        folder = host.safe(root / f"Pen_Import_{index:03d}")
        try:
            folder.mkdir()
            return folder
        except FileExistsError:
            continue
    raise ValueError("请在新目录中导入")


def snapshot(path, root, raw, assets):
    root.mkdir()
    file = root / "source.pen"
    with file.open("xb") as stream:
        stream.write(raw)
    for url, checksum in assets.items():
        link = asset_path(url)
        payload = host.safe(path.parent / link).read_bytes()
        require(hashlib.sha256(payload).hexdigest() == checksum, "引用素材已更改")
        dest = host.safe(root / link)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            require(dest.read_bytes() == payload, "Conflicting image names")
        else:
            with dest.open("xb") as stream:
                stream.write(payload)
    return file


def ensure_pen(server):
    """Only a capture needs a desktop. Reuse the signed-app checks without installing anything."""
    canvas.progress(8, "连接 Pen 桌面端，未运行时自动启动")
    result = setup_pen(install=False, launch=True, verify=True, server=server)
    if result["status"] == "pending" and result["mcp"] != "missing":
        # A process can exist before the desktop is ready. Never launch a second copy.
        canvas.progress(10, "等待 Pen 桌面端就绪")
        time.sleep(2)
        result = setup_pen(install=False, launch=False, verify=True, server=server)
    if result["status"] == "connected" and result["mcp"] == "connected":
        return
    if result["status"] == "missing":
        raise RuntimeError("未找到 Pen 桌面端。请先安装并打开 Pen，再重试导入。")
    if result["status"] in ("blocked", "ambiguous") or result["mcp"] == "missing":
        raise RuntimeError("无法确认 Pen 与 MCP 的对应关系。请只打开一个版本的 Pen，检查配套的 MCP 后重试。")
    raise RuntimeError("Pen 桌面端未连接，尚未导入。请打开 Pen，检查 Settings → MCP，待就绪后重新导入。")


def prepare(path, folder, raw, assets, keys, existing, fonts, server, plans=None):
    """Use private capture directories so no single-board revision is reserved or replaced."""
    parts, notes = [], []
    missing = [i for i, item in enumerate(existing) if not item]
    for number, i in enumerate(missing):
        canvas.progress(12 + int(56 * number / len(missing)), f"读取画板 {number + 1} / {len(missing)}")
        # The capture engine uses two-digit revisions. Share one snapshot per group of 99.
        if number % 99 == 0:
            root = folder / ("data-%03d" % (1 + number // 99))
            source = snapshot(path, root, raw, assets)
        rev = "V%02d" % (1 + number % 99)
        try:
            if plans is not None:
                data = pen_local.store(plans[keys[i]], source, rev)
            else:
                data = load(capture(source, rev, keys[i], server))
        except (RuntimeError, TimeoutError, BrokenPipeError) as exc:
            if isinstance(exc, (TimeoutError, BrokenPipeError)) or str(exc).startswith(("Pen MCP", "Pen could not run")):
                raise RuntimeError(f"Pen 读取画板 {keys[i]} 失败。请保持 Pen 打开并检查 MCP，再重试。{exc}") from exc
            raise
        require(data["source"] == hashlib.sha256(raw).hexdigest() and data["board"] == keys[i]
                and data["assets"] == assets and data["revision"] == rev, "画板或素材在采集期间改变")
        scene = compile_scene(data)
        if plans is not None:
            pen_local.mark(scene, data, plans[keys[i]])
        faces = {font_key(n["face"]) for n in scene["nodes"] if n["kind"] == "text"}
        apply_fonts(scene, {key: fonts[key] for key in faces if key in fonts})
        notes.extend(font_notes(scene["nodes"]))
        canvas.freeze_assets(root, scene)
        plan = revision_plan(scene, None)
        scene.update(previous=None, parked=plan["parked"])
        write_new(canvas.record(root, rev, "scene.json"), json.dumps(scene, ensure_ascii=False, indent=1))
        parts.append(dict(index=i, collection=str(root), scene=scene, plan=plan))
    return parts, list(dict.fromkeys(notes))


def script(data):
    source = (canvas.HERE / "pen_batch.jsxinc").read_text("utf-8")
    require(source.count("// QC_BOARD_ENGINE") == source.count("__IMPORT_JOB__") == 1, "Invalid import template")
    engine = canvas.canvas_source("input") if data["parts"] else ""
    source = source.replace("// QC_BOARD_ENGINE", engine)
    body = json.dumps(data, ensure_ascii=True, allow_nan=False, separators=(",", ":")).replace("#", r"\u0023")
    return source.replace("__IMPORT_JOB__", body)


def handoff(lane, lease, stage, prior, cfg, keys, *, expected=None, output=None, parts=()):
    """Serialize on AE's main thread. Never reopen a file unless it is our own clean, saved copy."""
    reply = lane / (stage + ".json")
    marker = lane / (stage + ".txt")
    child = lane / (stage + ".jsx")
    wrapper = lane / (stage + "-run.jsx")
    verify = stage == "verify"
    entries = [dict(p, check=verify, expected=expected[0][p["index"]] if verify else 0) for p in parts]
    data = dict(stage=stage, options=cfg, keys=keys, reply=str(reply), output=str(output or ""),
                parts=entries, targetId=expected[2] if verify else cfg["id"],
                expected=json.dumps(expected, separators=(",", ":")))
    exe = host.desktop_ae(None, lease)
    write_new(child, script(data))
    write_new(wrapper, host.wrapper(lease, prior, output if verify else None, child, marker, "collection"))
    proc = subprocess.Popen([str(exe), "-s", host.ae_expression(wrapper)], stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        host.wait_for_ae(proc, marker, None, None, False, stage, 240)
    except TimeoutError as exc:
        raise TimeoutError(f"AE 任务待核实，请先检查当前工程，勿重复提交 · {lane.name}") from exc
    require(host.safe(reply).is_file(), "未收到 AE 导入结果，请检查当前工程")
    text = reply.read_text("utf-8-sig")
    if text.startswith("ERROR "):
        raise RuntimeError(text)
    result = json.loads(text)
    ids, layers, target, previous = result
    require(len(ids) == len(layers) == len(keys) and all(type(x) is int and x >= 0
            for x in ids + layers + [target] + previous), "Invalid AE inventory")
    if stage != "probe":
        require(all(ids) and (all(layers) and target if cfg["mode"] != "boards" else not target),
                "未找到导入的画板或图层")
        require(all(not old or old == new for old, new in zip(expected[0], ids)), "已有合成被替换")
    return result


def check_frames(parts, reopened):
    # saveFrameToPng can finish shortly after the script returns.
    deadline = time.monotonic() + 60
    for part in parts:
        scene, root = part["scene"], Path(part["collection"])
        rev = scene["revision"]
        label = "reopen" if reopened else "AE"
        frame = canvas.record(root, rev, label + ".png")
        while True:
            try:
                with Image.open(frame) as image:
                    image.load()
                    require(image.size == (scene["width"], scene["height"]), "画板尺寸不匹配")
                    if reopened:
                        with Image.open(canvas.record(root, rev, "AE.png")) as old:
                            delta = ImageChops.difference(old.convert("RGBA"), image.convert("RGBA"))
                            require(not any(channel.getbbox() for channel in delta.split()), "重开后画板画面改变")
                break
            except (OSError, SyntaxError):
                if time.monotonic() >= deadline:
                    raise RuntimeError("生成核验画面超时，请检查 AE 工程")
                time.sleep(.2)
        if reopened:
            canvas.inspect_result(scene, load(canvas.record(root, rev, "AE.json")),
                                  load(canvas.record(root, rev, "reopen.json")))


def run(action, file, *, project="", destination="boards", board=None, font_map="", server=None,
        local=False, expected_source=None, **params):
    prior, cfg = options(project, destination, **params)
    path = host.safe(Path(file).absolute())
    require(path.is_file() and path.suffix.lower() == ".pen", "请选择已保存的 Pen 文件")
    root, fonts = path.parent, font_choices(font_map)
    with host.exclusive(root) as lease:
        canvas.progress(4, "核对当前 AE 工程与画板")
        raw = path.read_bytes()
        doc = pen_local.document(raw) if local else json.loads(raw)
        keys = selected(doc, action, board)
        index_board(doc, keys[0])
        assets = {}
        if expected_source is not None:
            check_assets(doc, root, assets)
            require(canvas.digest([pen_local.sha(raw), assets]) == expected_source, "保存稿或图片已变化，请重新读取")
        host.begin_request(root, lease, root / "collection", None, action, None, 120)
        lane = host.safe(root / "work" / "requests" / lease[2]["ticket"])
        lane.mkdir(parents=True)
        before = handoff(lane, lease, "probe", prior, cfg, keys)
        added = before[0].count(0)
        message = f"新增 {added} · 复用 {len(keys) - added}"
        if local and added < len(keys):
            message += "\n已有合成按 ID 保留。改稿请用单画板同步或导入空工程。"
        if not added and (destination == "boards" or destination == "existing" and all(before[1])):
            return dict(status="unchanged", message=message + "\n已在当前工程中，无需重复导入。")
        if expected_source is None:
            check_assets(doc, root, assets)
        plans = None
        if local:
            canvas.progress(9, "仅本地 · 核对已保存的画板和素材")
            missing = [key for key, found in zip(keys, before[0]) if not found]
            plans = pen_local.plan(path, raw, doc, missing, assets, fonts)
            reused = sum(item[3] == "复用" for item in plans.values())
            message += f"\n仅本地 · 复用记录 {reused} · 直读 {added - reused}"
            if any(item[0].get("localDirect") for item in plans.values()):
                message += "\n部分画板无已核验的 Pen 参考帧，请核对文字和渐变。"
            message += pen_local.warning_text(plans.values())
        elif added:
            ensure_pen(server)
        folder = reserve_folder(root)
        output = folder / (folder.name + ".aep")
        parts, notes = prepare(path, folder, raw, assets, keys, before[0], fonts, server, plans)
        require(source_check({"message": ""}, path, raw, assets)["sourceStatus"] == "current", "稿件已改变，请重新导入")
        canvas.progress(73, "保留已有合成，另存工程副本")
        try:
            built = handoff(lane, lease, "build", prior, cfg, keys, expected=before, output=output, parts=parts)
            require(host.safe(output).is_file(), "未生成工程副本")
            check_frames(parts, False)
            canvas.progress(88, "重开副本，逐张核验画板")
            after = handoff(lane, lease, "verify", output, cfg, keys, expected=built, output=output, parts=parts)
            require(after == built, "重开后合成或图层发生变化")
            check_frames(parts, True)
        except Exception as exc:
            if output.exists():
                raise RuntimeError(f"副本未通过核验，请勿覆盖原工程。{exc} · {output}") from exc
            raise
        write_new(folder / "import.json", json.dumps(dict(source=hashlib.sha256(raw).hexdigest(), options=cfg,
                  keys=keys, before=before, after=after, fonts=notes,
                  localRoutes={k: item[3] for k, item in plans.items()} if local else None), ensure_ascii=False, indent=2))
        canvas.progress(100, "工程副本已重开核验")
        place = {"boards": "按画板自身尺寸", "existing": f"已有合成 #{after[2]}", "new": cfg.get("name")}[destination]
        message += f"\n{place} · 重开通过\n{output}"
        if notes:
            message += "\n请核对字体 · " + "、".join(notes)
        return source_check(dict(status="pass", message=message, project=str(output)), path, raw, assets)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("append", "batch"))
    parser.add_argument("file", type=Path)
    parser.add_argument("--server", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--local", dest="local", action="store_true", default=True, help="Use only local files (default)")
    mode.add_argument("--measure", dest="local", action="store_false", help="Measure in Pen, may consume quota")
    parser.add_argument("--board")
    for name in ("project", "comp-id", "comp-name", "width", "height", "fps", "seconds", "font-map"):
        parser.add_argument("--" + name, default="")
    parser.add_argument("--destination", default="boards")
    parser.add_argument("--fit", default="actual")
    try:
        result = run(**vars(parser.parse_args()))
    except Exception as exc:
        result = dict(status="error", message=str(exc))
    print(json.dumps(result))
    return int(result["status"] == "error")


if __name__ == "__main__":
    sys.exit(main())
