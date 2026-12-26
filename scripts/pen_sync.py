"""One-shot Windows sync for a local, trusted Pen board. No standing process.

Each run directory has a shared revision sequence and one pointer per board.
Use a clean AE instance with the expected project open or an empty project.
"""
import argparse
from contextlib import contextmanager, nullcontext, suppress
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time

from PIL import Image
import pen_bridge as bridge
import pen_hosts
from pen_capture import board_nodes, capture, check_assets, source_check

MUTEX = "Local\\PenLayoutQCSync"


def safe(path):
    if path.resolve() != path or str(path).startswith(("//", "\\\\")):
        raise ValueError("Use a local directory without symlinks or junctions")
    return path


def layout_path(root, revision):
    return safe(root / "核验" / (bridge.valid_revision(revision) + "_layout.json"))


def project_path(root, revision):
    return safe(root / ("Pen_" + bridge.valid_revision(revision) + ".aep"))


def reserve(root):
    used = set()
    for folder in (root, root / "核验", root / "work"):
        if safe(folder).is_dir():
            for path in folder.iterdir():
                hit = re.match(r"^(?:Pen_)?V([0-9]{2})(?:[._]|$)", path.name, re.I)
                if hit:
                    used.add(int(hit[1]))
    number = max(used, default=0) + 1
    if number > 99:
        raise ValueError("V99 reached. Start a separate run directory")
    return "V%02d" % number


@contextmanager
def exclusive(root):
    """Serialize publication in one folder and AE commands across this desktop."""
    lock = safe(root / "核验" / "pen-sync.lock")
    lock.parent.mkdir(exist_ok=True)
    nonce = secrets.token_hex(16)
    mutex = None
    if os.name == "nt":
        import ctypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateMutexW.restype = ctypes.c_void_p
        kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        mutex = kernel.CreateMutexW(None, 0, MUTEX)
        if not mutex or ctypes.get_last_error() == 183:
            if mutex:
                kernel.CloseHandle(mutex)
            raise RuntimeError("已有同步任务正在使用 AE，请稍后重试")
    try:
        try:
            bridge.write_new(lock, nonce)
        except FileExistsError as exc:
            raise RuntimeError("检测到同步锁，请先确认前一次操作已结束 " + str(lock)) from exc
        try:
            # The per-dispatch lease expires on exit. The request identity survives
            # it so that late replies and repeated panel tickets can be reconciled.
            yield (lock, nonce, {})
        finally:
            if safe(lock).read_text("ascii") == nonce:
                lock.unlink()
    finally:
        if mutex:
            kernel.CloseHandle(mutex)


def desktop_ae(override, lease=None):
    if os.name != "nt":
        raise OSError("Windows After Effects is required")
    # A transient AfterFX -s sender can still be exiting when a readback starts.
    # Wait for an unambiguous target. Never pick the first of multiple instances.
    for attempt in range(3):
        targets = pen_hosts.ae_desktops()
        if len(targets) == 1 and targets[0][1]:
            break
        if attempt < 2:
            time.sleep(.35)
    else:
        if any(not pid for _, pid in targets):
            raise RuntimeError("有未确认的 AE 后台进程，请等待 AE 就绪后再试")
        raise RuntimeError("请只打开一个 After Effects 主窗口，并保存当前工程")
    active, pid = targets[0]
    exe = Path(override) if override else active
    if active != exe or not pen_hosts.is_ae(exe):
        raise ValueError("AE 路径或签名不匹配，请用 --ae 指定已打开的官方 AfterFX.exe")
    if lease is not None and lease[2].setdefault("aePID", pid) != pid:
        raise RuntimeError("操作期间 AE 窗口已更换，请核对工程后重试")
    return exe


def quote(value):
    return json.dumps(str(value), ensure_ascii=True).replace("#", r"\u0023")


def board_identity(root, revision):
    """Pair the Pen board's stable ID with AE's saved numeric composition ID."""
    layout = layout_path(root, revision)
    data = bridge.load(layout)
    report = bridge.load(layout.with_name(revision + "_AE.json"))
    item_id = report.get("board")
    if (report["revision"] != revision or data["revision"] != revision or
            report["source"] != data["source"] or type(item_id) is not int or item_id <= 0 or
            not isinstance(data.get("board"), str) or not data["board"]):
        raise ValueError("Invalid target board evidence")
    return ("PenQC." + data["board"], item_id)


def wrapper(lease, prior, target, job, marker, stage="import", identity=None, original=None):
    """Only reopen the expected, clean project. An expired request cannot run."""
    lock, nonce = lease[:2]
    pid = lease[2].get("aePID")
    if type(pid) is not int or pid <= 0:
        raise ValueError("Missing AE desktop identity")
    # AfterFX -s routes by application, not PID. Ask a direct child of the
    # receiving AE for its parent, using base Python to avoid venv redirectors.
    python = getattr(sys, "_base_executable", None) or sys.executable
    probe = subprocess.list2cmdline([python, "-I", "-B", "-S", "-c", "import os;print(os.getppid())"])
    return """(function () {
var lease=File(%s), marker=File(%s), p=app.project;
function ensure(ok,msg){if(!ok)throw Error(msg);}
function isCurrent(){
 if(!lease.exists||!lease.open('r'))return false;
 var s=lease.read();lease.close();return s===%s;
}
function finish(msg){
 if(!marker.exists && marker.open('w')){marker.encoding='UTF-8';marker.writeln(msg);marker.close();}
}
function checkBoard(p,id){
 var match=null;
 ensure(id,'Missing board identity');
 for(var j=1;j<=p.numItems;j++){
   var entry=p.item(j);
   if(entry instanceof CompItem && entry.comment===id[0]){
     ensure(!match,'Duplicate target board');match=entry;
   }
 }
 ensure(match && match.id===id[1],'Wrong or missing target board');
}
var switched=false,wasOpen=!!p.file,original=%s;
try {
 ensure(isCurrent(),'Expired request');
 ensure(!app.isRenderEngine && /^\\s*%d\\s*$/.test(String(system.callSystem(%s))),
        'Wrong AE process: check the active desktop');
 var started=File(marker.fsName+'.started');
 ensure(!started.exists&&started.open('w'),'Cannot record AE start');
 started.writeln('START');started.close();
 ensure(isCurrent(),'Expired request');
 var prior=%s,target=%s,job=%s,stage=%s;
 if(prior)prior=File(prior);
 if(target)target=File(target);
 ensure(!p.dirty,'Save AE edits first');
 if(p.file){ensure(prior&&prior.fsName===p.file.fsName,'Another AE project is open');}
 else {ensure(p.numItems===0,'AE is not empty');}
 // Collection imports belong only to the project selected in the panel.
 if(stage==='collection')ensure(!!prior===!!p.file,'The active project changed');
 if(stage==='probe'){
   if(p.file)checkBoard(p,original);
   finish('DONE');return;
 }
 if(stage==='recover')ensure(p.file&&prior&&p.file.fsName===prior.fsName,'Candidate is not open');
 if(target){
   ensure(target.exists,'Target does not exist');
   if(stage==='rollback'&&p.file)checkBoard(p,original);
   ensure(isCurrent(),'Expired request');
   if(p.file)ensure(p.close(CloseOptions.DO_NOT_SAVE_CHANGES),'Cannot close clean project');
   switched=stage==='rollback';
   app.open(target);p=app.project;
   ensure(p.file&&p.file.fsName===target.fsName&&!p.dirty,'Cannot reopen target');
 }else if(prior&&!p.file){
   ensure(prior.exists,'Prior project missing');app.open(prior);
   p=app.project;
   ensure(p.file&&p.file.fsName===prior.fsName&&!p.dirty,'Cannot open verified project');
 }
 if(stage==='open'||stage==='rollback'||stage==='recover'){
   var expected=%s;
   checkBoard(p,expected);
 }
 if(job){
   ensure(isCurrent(),'Expired request');
   $.global.PenQCDispatch=true;
   $.global.PenQCLease=isCurrent;
   try{$.evalFile(File(job));}finally{delete $.global.PenQCDispatch;delete $.global.PenQCLease;}
 }
 if(stage==='collection'){
   // Return control to AE before the worker can send the next script.
   var callback='PenQCIdle'+%s;
   $.global[callback]=function(){delete $.global[callback];if(isCurrent())finish('DONE');};
   app.scheduleTask('$.global.'+callback+'()',150,false);
 }else finish('DONE');
}catch(e){
 var reason=e.toString()+' line '+e.line;
 // Only this synchronous call knows that it closed the original. A request
 // refused before the switch must never close an unrelated project.
 if(switched){
   try{
     p=app.project;
     ensure(isCurrent()&&!p.dirty,'Expired request or unsaved edits');
     if(wasOpen)ensure(prior&&prior.exists,'Original project missing');
     if(p.file){
       ensure(p.file.fsName===target.fsName,'Unexpected open project');
       ensure(p.close(CloseOptions.DO_NOT_SAVE_CHANGES),'Cannot close failed target');
     }else ensure(!p.numItems,'Unexpected project contents');
     if(wasOpen){
       app.open(prior);p=app.project;
       ensure(p.file&&p.file.fsName===prior.fsName&&!p.dirty,'Cannot reopen original');
       checkBoard(p,original);
     }
     reason+=' | original restored';
   }catch(back){reason+=' | check AE before retrying: '+back.toString();}
 }
 finish('ERROR '+reason);
}
})();
""" % (quote(lock), quote(marker), quote(nonce),
       json.dumps(original, ensure_ascii=True).replace("#", r"\u0023"), pid, quote(probe),
       quote(prior) if prior else "null", quote(target) if target else "null",
       quote(job) if job else "null", quote(stage),
       json.dumps(identity, ensure_ascii=True).replace("#", r"\u0023"), quote(nonce))


def ae_expression(script):
    """AE on Windows can silently ignore -r paths outside the active code page."""
    units = str(script).encode("utf-16-be").hex()
    escaped = "".join(r"\u" + units[i:i+4] for i in range(0, len(units), 4))
    return "$.evalFile(File('" + escaped + "'));"


def rollback(root, lease, dest, head, driver, publish, ae, timeout):
    """The wrapper handles open/identity failures. Compensate a failed publish
    only after a confirmed switch, never while an AE call may still be running."""
    driver(root, lease, dest, head, "rollback", None, ae, timeout)
    try:
        publish(dest)
    except Exception as error:
        try:
            driver(root, lease, head, dest, "recover", None, ae, timeout)
        except Exception as recovery:
            raise RuntimeError(f"回退记录写入失败，记录仍为 {head}。请核对 AE 中的 {dest}，"
                               f"保留未保存的修改。{error} / {recovery}") from error
        raise RuntimeError(f"回退记录写入失败，已恢复原工程 {head}。{error}") from error


def pending_path(root):
    return safe(root / "核验" / "pen-sync-pending.json")


@contextmanager
def staged_record(path, record):
    """Only ever clean up a scratch file created by this transaction."""
    scratch = safe(path.with_suffix("." + secrets.token_hex(8) + ".tmp"))
    stream = scratch.open("x", encoding="utf-8", newline="\n")
    try:
        with stream:
            json.dump(record, stream, ensure_ascii=False, indent=2, allow_nan=False)
        yield scratch
    finally:
        # A failed cleanup must not hide the error that triggered recovery.
        with suppress(OSError, ValueError):
            safe(scratch).unlink(missing_ok=True)


def publish_state(path, data):
    with staged_record(path, data) as scratch:
        scratch.replace(path)


def mark_pending(path, record):
    if path.exists():
        raise RuntimeError("上次 AE 操作待核实，未开始新操作")
    with staged_record(path, record) as scratch:
        # Publish only a complete record without replacing an existing one.
        if os.name == "nt":
            scratch.rename(path)
        else:
            os.link(scratch, path)


def clear_pending(path):
    try:
        path.unlink()
    except OSError as exc:
        raise TimeoutError(f"AE 操作待核实，版本记录未更新。请核对当前工程，检查 {path} 的写入权限。") from exc


def begin_request(root, lease, state, head, action, ae, timeout):
    """A retry first settles the previous command. Never replay it or infer
    publication from an AEP or a DONE marker alone."""
    if not lease:
        return
    pending = pending_path(root)
    ticket = os.getenv("PENQC_TICKET") or lease[1]
    if not re.fullmatch("[a-f0-9]{32}", ticket):
        raise ValueError("Invalid sync ticket")
    lease[2].update(ticket=ticket, state=state.name, head=head, action=action)
    if os.getenv("PENQC_TICKET"):
        folder = safe(root / "work" / "requests")
        folder.mkdir(parents=True, exist_ok=True)
        try:
            bridge.write_new(folder / (ticket + ".json"), json.dumps(lease[2]))
        except FileExistsError as error:
            raise RuntimeError("该票据已接收，请先核对上一次结果，禁止重复执行") from error
    if pending.exists():
        old = bridge.load(pending)
        rev = bridge.valid_revision(old["revision"])
        key = old["key"]
        if not re.fullmatch(r"[a-z]+-[a-f0-9]{16}", key):
            raise ValueError("旧任务记录无效，请核对核验目录")
        if old["state"] != state.name or old["head"] != head:
            raise RuntimeError("上次 AE 操作待核实，请先选择原模式与画板，核对当前版本记录")
        marker = safe(root / "work" / rev / (key + ".txt"))
        result = marker.read_text("utf-8-sig").strip() if marker.exists() else ""
        stage = key.split("-")[0]
        info = f"票据 {old['ticket'][:8]} · {stage} · {rev}"
        suffix = "_reopen" if stage == "reopen" else ""
        status = safe(root / "核验" / (rev + suffix + "_status.txt"))
        render = stage in ("import", "reopen")
        log = status.read_text("utf-8-sig", errors="replace") if render and status.is_file() else ""
        if "ERROR " in log:
            info += " · AE 脚本未完成"
        elif result == "DONE":
            info += " · AE 已返回"
        elif result.startswith("ERROR "):
            info += " · AE 未执行或报错"
        elif safe(Path(str(marker) + ".started")).exists():
            info += " · 未收到结束标记"
        else:
            info += " · 未确认开始"
        if render and project_path(root, rev).exists():
            info += f" · 已有 Pen_{rev}.aep，未自动发布"
        expected = f"已记录的 {head} 或空工程" if head else "空工程"
        try:
            # Serialized on AE's main thread after any running JSX. This probe
            # neither opens nor closes anything, even if the project is empty.
            dispatch(root, lease, head or rev, head, "probe", None, ae, min(timeout, 15))
        except Exception as error:
            raise RuntimeError(f"{info}。暂停写入。请核对 AE，保留修改后切回{expected}再核对。{error}") from error
        clear_pending(pending)
        raise RuntimeError(f"{info}。已核对 AE 与版本记录，本次仅核对，未重发。需要继续请再次操作。")


def dispatch(root, lease, revision, previous, stage, job, ae, timeout):
    identity = board_identity(root, revision) if stage in ("open", "rollback", "recover") else None
    exe = desktop_ae(ae, lease)
    lane = safe(root / "work" / revision)
    lane.mkdir(parents=True, exist_ok=True)
    basename = stage + "-" + secrets.token_hex(8)
    marker = lane / (basename + ".txt")
    script = lane / (basename + ".jsx")
    prior = project_path(root, previous) if previous else None
    target = project_path(root, revision) if stage in ("reopen", "rollback", "recover") else None
    original = board_identity(root, previous) if previous and stage in ("rollback", "probe") else None
    bridge.write_new(script, wrapper(lease, prior, target, job, marker, stage, identity, original))
    suffix = "_reopen" if stage == "reopen" else ""
    status = root / "核验" / (revision + suffix + "_status.txt")
    image = root / "核验" / (revision + ("_reopen" if suffix else "_AE") + ".png")
    render_job = job and stage != "inspect"
    if render_job and (safe(status).exists() or safe(image).exists()):
        raise FileExistsError("Output already present at " + revision)
    # Persist intent before handing control to AE, including when the disk
    # later becomes unwritable. Only a terminal response clears this record.
    pending = pending_path(root)
    context = lease[2] if len(lease) > 2 else {}
    # A standalone inspection has a bound PID but no publication to recover.
    tracked = "ticket" in context and stage != "probe"
    if tracked:
        mark_pending(pending, dict(context, revision=revision, key=basename))
    try:
        proc = subprocess.Popen([str(exe), "-s", ae_expression(script)], stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                creationflags=subprocess.CREATE_NO_WINDOW)
    except OSError:
        if tracked:
            clear_pending(pending)
        raise
    try:
        wait_for_ae(proc, marker, status, image, render_job, revision, timeout)
    except TimeoutError as error:
        ticket = context.get("ticket", lease[1])
        raise TimeoutError(f"AE {stage} · {revision} · 票据 {ticket[:8]} 待核实。"
                           "不要覆盖前版，先核对 AE 工程，未自动重发。") from error
    except RuntimeError:
        if tracked:
            clear_pending(pending)
        raise
    else:
        if tracked:
            clear_pending(pending)


def wait_for_ae(proc, marker, status, image, render_job, revision, timeout):
    until = time.monotonic() + timeout
    while True:
        try:
            code = safe(marker).read_text("utf-8-sig").strip() if marker.exists() else ""
            if code.startswith("ERROR "):
                if " | original restored" in code:
                    raise RuntimeError("回退未成功，已恢复切换前状态。" + code)
                if " | check AE before retrying:" in code:
                    raise RuntimeError("未能恢复原工程，请先检查 AE 当前工程并保留未保存的修改。" + code)
                raise RuntimeError(code)
            if code == "DONE" and render_job:
                log = safe(status).read_text("utf-8-sig").strip() if status.exists() else ""
                if "ERROR " in log:
                    raise RuntimeError(log)
                if log.endswith("DONE " + revision):
                    with Image.open(safe(image)) as frame:
                        frame.verify()
                    return
            elif code == "DONE":
                return
        except (OSError, SyntaxError, UnicodeDecodeError):
            pass  # Frame or marker still being written.
        remaining = until - time.monotonic()
        if remaining <= 0 or proc.poll() not in (None, 0):
            raise TimeoutError("AE result not confirmed")
        time.sleep(min(.25, remaining))


def compare(old, new, old_assets=None, new_assets=None):
    """Rows are keyed by stable identity. A name or ordinal never establishes a match."""
    def indexed(nodes, assets):
        children = {}
        for n in nodes:
            children.setdefault(n["parent"], []).append(n)
        def body(n):
            fill = n.get("fill")
            url = fill.get("url") if isinstance(fill, dict) else None
            return ({k: v for k, v in n.items() if k not in ("bounds", "name")},
                    assets.get(url) if assets and isinstance(url, str) else None,
                    [body(c) for c in children.get(n["id"], [])])
        return {n["id"]: ((group["id"], i, group.get("gap", 0) if i else 0), body(n))
                for group in nodes
                if group.get("name") in ("A.list", "B.list")
                for i, n in enumerate(children.get(group["id"], []))}
    a, b = indexed(old, old_assets), indexed(new, new_assets)
    return dict(added=[k for k in b if k not in a], removed=[k for k in a if k not in b],
                moved=[k for k in b if k in a and a[k][0] != b[k][0]],
                changed=[k for k in b if k in a and a[k][1] != b[k][1]])


def verified(root, board, revision):
    layout = layout_path(root, revision)
    data = bridge.load(layout)
    if (data["board"] != board or data["revision"] != revision or
            not project_path(root, revision).is_file() or bridge.check(layout)["status"] != "pass"):
        raise ValueError("Previous project is not a verified version of this board")
    return data


def template_local(doc, rev, board, tree, raw, assets):
    """Measure the same saved information-board tree without opening a Pen session."""
    from pen_artwork import index_board
    from pen_capture import freeze_images
    from pen_components import expand
    from pen_offline_layout import measure
    _, index = index_board(tree, board)
    rows = measure(expand(tree, board))
    bridge.require([n["id"] for n, _, _, _ in rows] == list(index), "组件画板请用自由画板导入")
    nodes = [dict(n, parent=parent, bounds=b) for n, parent, b, _ in rows]
    data = dict(board=board, source=hashlib.sha256(raw).hexdigest(), revision=rev, nodes=nodes,
                assets=assets, localDirect=True)
    if assets:
        data["media"] = freeze_images(doc.parent, assets, assets)
    path = layout_path(doc.parent, rev)
    path.parent.mkdir(exist_ok=True)
    bridge.write_new(path, json.dumps(data, ensure_ascii=False, indent=1, allow_nan=False))
    return path


def run(action, file, board=None, previous=None, mode="smart", duration=2.5,
        keep=(), ae=None, server=None, timeout=120, target=None, driver=dispatch, local=False):
    doc = safe(Path(file).absolute())
    if doc.suffix.lower() != ".pen":
        raise ValueError("Choose an existing .pen file")
    if not math.isfinite(timeout) or timeout <= 0 or not math.isfinite(duration) or not 1 <= duration <= 3:
        raise ValueError("Invalid time parameter")
    if action not in ("sync", "status", "rollback", "diff", "open"):
        raise ValueError("Unknown action")
    if (target and action != "rollback") or (previous and action in ("rollback", "open")):
        raise ValueError("Use --target for rollback only and --previous for import")
    root = doc.parent
    with (exclusive(root) if action in ("sync", "rollback", "open") else nullcontext()) as lease:
        raw = doc.read_bytes()
        tree = json.loads(raw)
        board, nodes = board_nodes(tree, board)
        name = "pen-sync-" + hashlib.sha256(board.encode()).hexdigest()[:20] + ".json"
        state = safe(root / "核验" / name)
        data = bridge.load(state) if state.exists() else dict(board=board, current=None, history={})
        if data["board"] != board:
            raise ValueError("Unrecognized board binding")
        head = data["current"]
        history = data["history"]
        if head and head not in history:
            raise ValueError("Broken version pointer")
        begin_request(root, lease, state, head, action, ae, timeout)
        last = previous or head
        old = bridge.load(layout_path(root, last)) if last else None
        if old and (old["revision"] != last or old["board"] != board):
            raise ValueError("Wrong board or revision")
        assets = {}
        # Bind only the selected board. A sibling's assets must not cause a
        # spurious revision, and missing live assets must not block rollback.
        if action in ("sync", "diff"):
            check_assets(list(nodes.values()), root, assets)
        diff = compare(old["nodes"] if old else [], list(nodes.values()),
                       old.get("assets") if old and assets else None, assets)

        def reply(status, revision, message):
            parent = history.get(revision, {}).get("previous")
            return dict(status=status, board=board, revision=revision, previous=parent,
                        project=str(project_path(root, revision)) if revision else None,
                        diff=diff, message=message)

        def publish(revision):
            data["current"] = revision
            publish_state(state, data)

        if action in ("status", "diff"):
            return reply("pass", last, "已读取绑定版本和源稿差异" if last else "此画板尚未绑定")
        if action == "open":
            if not head:
                raise ValueError("此画板尚无可打开的已验收版本")
            verified(root, board, head)
            driver(root, lease, head, head, "open", None, ae, timeout)
            return reply("pass", head, "AE 已打开当前验收版，未执行同步")
        if action == "rollback":
            dest = target or history.get(head, {}).get("previous")
            if not head or dest not in history or head == dest:
                raise ValueError("无可回退版本，请在同画板已通过的版本中选择")
            restore = verified(root, board, dest)
            diff = compare(old["nodes"], restore["nodes"], old.get("assets"), restore.get("assets"))
            rollback(root, lease, dest, head, driver, publish, ae, timeout)
            return reply("pass", dest, "已回退 AE 工程，Pen 原稿保持不变")

        fingerprint = hashlib.sha256(raw).hexdigest()
        inputs = [list(nodes.values()), assets]
        if local:
            page_theme = next((p.get("theme") for p in tree["children"] if p.get("type") == "page"
                               and any(c["id"] == board for c in p.get("children", []))), None)
            inputs += ["local", tree.get("variables"), tree.get("themes"), tree.get("theme"), page_theme]
        binding = hashlib.sha256(json.dumps(inputs, sort_keys=True,
                                            allow_nan=False).encode()).hexdigest()
        opts = dict(mode=mode, duration=duration, keep=sorted(set(keep)))
        if last:
            verified(root, board, last)
            if (last == head and history[last].get("binding") == binding and
                    history[last].get("options") == opts):
                return reply("unchanged", last, "已保存的 Pen 画板和同步选项未变，未操作 AE。可用 open 打开当前验收版")
        rev = reserve(root)
        layout = (template_local(doc, rev, board, tree, raw, assets) if local
                  else capture(doc, rev, board, server, snapshot_assets=assets))
        if (layout != layout_path(root, rev) or bridge.load(layout)["source"] != fingerprint or
                bridge.load(layout)["board"] != board):
            raise ValueError("Source changed during capture")
        job = bridge.prepare(layout, previous=last, keep=keep, mode=mode, duration=duration)
        if doc.read_bytes() != raw:
            raise ValueError("Save changes and retry")
        try:
            driver(root, lease, rev, last, "import", job, ae, timeout)
            readback = bridge.prepare(layout, readback=True)
            driver(root, lease, rev, rev, "reopen", readback, ae, timeout)
            verified(root, board, rev)
        except Exception as error:
            # Never race a timed-out job or discard unsaved edits. The recovery
            # wrapper checks the exact candidate file and dirty flag in AE.
            advice = "请检查当前 AE 工程，如有本次未保存的更改请核对并撤销，勿覆盖前版"
            if last and not isinstance(error, TimeoutError):
                try:
                    if project_path(root, rev).is_file():
                        verified(root, board, last)
                        driver(root, lease, last, rev, "recover", None, ae, timeout)
                        advice = "已重新打开同步前的验收版 " + last
                except Exception as recovery:
                    advice += "。未能恢复前版 " + str(recovery)
            raise RuntimeError(f"{rev} 未通过，未更新版本指针。{advice}。{error}") from error
        if last and last not in history:
            history[last] = dict(previous=None)
        history[rev] = dict(previous=last, options=opts, binding=binding)
        publish(rev)
        return source_check(reply("pass", rev, "已同步并完成重开复检"), doc, raw, assets)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("sync", "diff", "rollback", "status", "open"))
    parser.add_argument("file", type=Path)
    parser.add_argument("--board")
    parser.add_argument("--previous")
    parser.add_argument("--target")
    parser.add_argument("--mode", choices=("smart", "locked", "manual"), default="smart")
    parser.add_argument("--duration", type=float, default=2.5)
    parser.add_argument("--keep", action="append", default=[])
    parser.add_argument("--ae", type=Path)
    parser.add_argument("--server", type=Path)
    parser.add_argument("--measure", dest="local", action="store_false", help="Explicitly request Pen measurement")
    parser.add_argument("--timeout", type=float, default=120)
    args = parser.parse_args()
    try:
        result = run(**vars(args))
    except Exception as exc:
        result = dict(status="error", message=str(exc))
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf8")
    print(json.dumps(result, ensure_ascii=False))
    return int(result["status"] == "error")


if __name__ == "__main__":
    sys.exit(main())
