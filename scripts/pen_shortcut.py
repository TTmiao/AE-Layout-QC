"""Build the local ScriptUI panel or run a temporary Pen-only shortcut on Windows."""
import argparse
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
SYNC = HERE / "pen_sync.py"
MODES = ("smart", "locked", "manual", "canvas")
ACTIONS = ("sync", "diff", "status", "rollback", "open","boards","mapping","pull","compare")
REVIEWS = ("fork", "review", "approve", "reject", "archive", "annotate")
ACTIONS += REVIEWS
CHANGES = (("added", "新增"), ("removed", "移除"), ("moved", "移位"), ("changed", "修改"))
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def command(action, file, board, mode, duration, bind="", reuse="", follow="", target="", reviewed="",
            guard="", name="", title="", author="", note=""):
    if action not in ACTIONS or mode not in MODES or not 1 <= float(duration) <= 3:
        raise ValueError("Expected a supported action, mode and 1–3 seconds")
    doc = Path(file)
    if (not doc.is_absolute() or doc.drive.startswith("\\\\") or doc.suffix.lower() != ".pen"
            or not doc.is_file() or doc.resolve() != doc):
        raise ValueError("Choose a saved local .pen file without links")
    if board and not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", board):
        raise ValueError("Invalid board ID")
    if action in ("pull", "compare", "mapping") + REVIEWS and mode != "canvas":
        raise ValueError("请切到自由画板模式")
    if (bind or reuse or follow or reviewed) and (action!="sync" or mode!="canvas"):
        raise ValueError("Apply mappings only during free canvas sync")
    if target or action in REVIEWS:
        if action not in ("rollback",) + REVIEWS or mode != "canvas" or not re.fullmatch(r"V[0-9]{2}", target):
            raise ValueError("请选择有效版本")
    if (action in REVIEWS and not re.fullmatch("[0-9a-f]{64}", guard)) or (guard and action not in REVIEWS):
        raise ValueError("请重新打开历史记录")
    for value, limit in ((name, 32), (title, 80), (author, 32), (note, 300)):
        if len(value) > limit or re.search(r"[\x00-\x1f\x7f]", value):
            raise ValueError("输入过长或有不支持的字符")
    if ((action == "fork" and not name.strip()) or (name and action != "fork")
            or (action == "annotate" and not title.strip()) or ((title or author) and action != "annotate")
            or (action == "reject" and not note.strip()) or (note and action not in ("approve", "reject"))):
        raise ValueError("请检查方案名、版本说明或审核意见")
    if follow not in ("","1") or reviewed and not re.fullmatch("[0-9a-f]{64}",reviewed):
        raise ValueError("Invalid mapping preview")
    if action=="boards":
        mode="canvas"
    entry = HERE / "pen_canvas.py" if mode == "canvas" else SYNC
    argv = [sys.executable, "-B", "-X", "utf8", str(entry), action, str(doc)]
    if mode != "canvas":
        argv.extend(["--mode", mode, "--duration", str(float(duration))])
    receipt = HERE.parent / ".ae-layout-qc-install.json"
    if receipt.is_file():
        selected = json.loads(receipt.read_text("utf-8")).get("server")
        if selected:
            # The receiving process validates the executable and its publisher.
            argv.append("--server=" + str(selected))
    if board:
        argv.append("--board=" + board)
    if action=="pull":argv.append("--open-copy")
    if action == "fork" or (action == "rollback" and target):
        argv.append("--open-copy")
    if target:argv.append("--target="+target)
    for key, value in (("guard", guard), ("name", name), ("title", title), ("author", author), ("note", note)):
        if value.strip():
            argv.append("--" + key + "=" + value.strip())
    if follow:argv.append("--follow")
    if reviewed:argv.append("--reviewed="+reviewed)
    for flag,entries in [("--bind=",bind),("--reuse=",reuse)]:
        for pair in entries.split(",") if entries else []:
            if not re.fullmatch("[A-Za-z0-9_-]{1,128}=[A-Za-z0-9_-]{1,128}",pair):
                raise ValueError("Invalid layer pair")
            argv.append(flag+pair)
    return argv


def request(payload):
    # ExtendScript transmits UTF-16 code units. No user path enters shell syntax.
    if not re.fullmatch(r"(?:[0-9a-f]{4}){1,1600}", payload):
        raise ValueError("Invalid panel request")
    parts = bytes.fromhex(payload).decode("utf-16-be").split("\n")
    if len(parts) not in (5, 10, 15):
        raise ValueError("Invalid panel fields")
    return command(*parts)


def headers(data,action):
    """Encode messages as typed fields. JSX never evaluates output as code."""
    def escaped(value):
        return str(value).encode("utf-16-be").hex()
    rows=[]
    if action=="pull" and data.get("copy"):
        rows.append("copy "+escaped(data["copy"]))
    if action=="compare" and data.get("report"):
        rows.append("report "+escaped(data["report"]))
    if action == "review":
        if not re.fullmatch(r"V[0-9]{2}", data["revision"]) or not re.fullmatch("[0-9a-f]{64}", data["guard"]):
            raise ValueError("Invalid review target")
        rows.append("report " + escaped(data["report"]) + " " + data["revision"] + " " + data["guard"])
    if action in ("fork", "rollback", "open") and data.get("file"):
        rows.append("design " + escaped(data["file"]))
    if action=="boards":
        for row in data.get("boards",[]):
            rows.append("board "+row["id"]+" "+escaped(row["name"]))
    if action=="status":
        for h in data.get("history",[]):
            # Keep the first five fields compatible with the previous panel.
            fields = ["revision", h["revision"], h["previous"] or "-",
                      "1" if h["revision"] == data.get("revision") else "0"]
            fields.extend("1" if h.get(k) else "0" for k in ("accepted", "confirmed", "tip", "archived"))
            fields.append(h.get("token") or "-")
            fields.extend(escaped(h.get(k) or "") or "-" for k in
                          ("branch", "title", "author", "date", "note", "status", "thumbnail", "summary", "baseline"))
            fields.append("1" if h.get("canArchive") else "0")
            rows.append(" ".join(fields))
    if action=="mapping":
        m=data["mapping"]
        rows.append("token "+m["token"])
        for kind in ("old","new","donors"):
            for row in m[kind]:
                rows.append(" ".join([kind,row["id"],row["kind"],"1" if row["parked"] else "0",escaped(row["name"])]))
        for s in m["suggestions"]:
            rows.append(" ".join(["hint",s["source"],s["target"],str(s["score"]),"1" if s["tied"] else "0",escaped(s["reason"])]))
        for key in m["cross"]:rows.append("cross "+key)
    return ["PENQC/6",*rows,"END"]


def run(argv,rich=False,ticket=None):
    try:
        env=dict(os.environ,PENQC_TICKET=ticket or "")
        result = subprocess.run(argv, cwd=HERE, capture_output=True, creationflags=FLAGS, env=env,
                                stdin=subprocess.DEVNULL, check=False)
        data = json.loads(result.stdout)
        if not isinstance(data, dict):
            raise ValueError("Invalid response")
        state = data.get("status")
        if result.returncode or state not in ("pass", "unchanged"):
            issue=str(data.get("message") or state or "检查同步日志")[:480]
            if "Follow group" in issue:
                issue="上级分组有动画。查看绑定并确认跟随新组后再同步。\n"+issue
            return "未完成 · "+issue
        lines = ["  ".join(filter(None, ["无变化" if state == "unchanged" else "完成",
                                          data.get("revision"), data.get("board")]))]
        action=argv[5]
        if rich:lines=headers(data,action)+lines
        diff = data.get("diff") or {} if action in ("sync","diff") else {}
        if diff:
            lines.append("   ".join("%s %d" % (label, len(diff.get(key) or []))
                                    for key, label in CHANGES))
            if "diff" in argv:
                for key, label in CHANGES:
                    if diff.get(key):
                        items=diff[key]
                        detail="、".join(items[:12])
                        if len(items)>12:
                            detail+=f" 等 {len(items)} 项"
                        lines.append(label+" · "+detail)
        for hint in data.get("suggestions",[])[:6]:
            lines.append("可重连 · "+hint["source"]+" → "+hint["target"]+"  "+hint["reason"]+(" · 同分" if hint["tied"] else ""))
        if data.get("edits"):
            lines.append("、".join(row["origin"] for row in data["edits"])[:320])
        if data.get("message"):
            lines.append(str(data["message"])[:480])
        if action in ("compare", "review") and data.get("report"):
            lines.append(str(data["report"]))
        if action in ("fork", "rollback", "open") and data.get("file"):
            lines.append("Pen · " + Path(data["file"]).name)
        if action=="pull" and data.get("copy"):
            lines.append("Pen · "+Path(data["copy"]).name)
        if data.get("project"):
            lines.append("AE · " + Path(data["project"]).name)
        return "\n".join(lines)
    except (OSError, ValueError, TypeError, AttributeError):
        return "未完成 · 请检查本地 Python 环境、依赖和 pen_sync.py 的命令行输出。"


def cache():
    return Path(os.environ["APPDATA"]) / "AELayoutQC"


def dispatch(ticket, payload):
    if not re.fullmatch(r"[a-f0-9]{32}", ticket):
        raise ValueError("Invalid ticket")
    folder = cache()
    if not folder.is_absolute() or folder.resolve() != folder:
        raise ValueError("Invalid local cache")
    folder.mkdir(exist_ok=True)
    partial = folder / (ticket + ".partial")
    output = folder / (ticket + ".txt")
    if output.exists():
        raise FileExistsError(output)
    try:
        values=request(payload)
        rich = bytes.fromhex(payload).decode("utf-16-be").count("\n") in (9, 14)
        text = run(values,rich,ticket if rich else None)
    except (OSError, ValueError) as e:
        text = "未完成 · " + str(e)
    with partial.open("x", encoding="utf-8") as stream:
        stream.write(text)
    partial.rename(output)


def launch(payload):
    # Never wait for the sync in AE's UI thread. The CLI calls AE back via -s.
    if not re.fullmatch(r"(?:[0-9a-f]{4}){1,1600}", payload):
        raise ValueError("Invalid panel request")
    ticket = secrets.token_hex(16)
    subprocess.Popen([sys.executable, "-I", "-B", str(HERE / "pen_shortcut.py"),
                      "dispatch", ticket, payload], cwd=HERE, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=FLAGS)
    print("PENQC_" + ticket)


def panel(out, file=None, board="", mode="smart", duration=2.5):
    out = Path(out).absolute()
    if out.suffix.lower() != ".jsx" or out.resolve() != out:
        raise ValueError("Choose a new .jsx path without links")
    source = panel_source(HERE, file, board, mode, duration)
    with out.open("x", encoding="ascii", newline="\n") as stream:
        stream.write(source)
    print(out)


def panel_source(destination, file=None, board="", mode="canvas", duration=2.5):
    """Render in memory so an installer can compare the exact bytes before writing."""
    if not 1 <= float(duration) <= 3 or not re.fullmatch(r"[A-Za-z0-9_-]{0,128}", board):
        raise ValueError("Check the default board and duration (1–3 seconds)")
    if file:
        file = Path(file).absolute()
        command("sync", file, board, mode, duration)
    trusted = (sys.executable, str(destination / "pen_shortcut.py"))
    if any(re.search(r'[%!"\r\n^&|<>]', path) or path.startswith("\\\\") for path in trusted):
        raise ValueError("Use a local tool path without shell metacharacters")
    # AE's system.callSystem can lose non-ASCII characters even with UTF-8 enabled.
    # Only hex travels through it. The payload is never interpreted as Python code.
    interpreter = trusted[0]
    if not interpreter.isascii() and os.name == "nt":
        buf = ctypes.create_unicode_buffer(32768)
        count = ctypes.windll.kernel32.GetShortPathNameW(interpreter, buf, len(buf))
        if 0 < count < len(buf) and buf.value.isascii():
            interpreter = buf.value
    if not interpreter.isascii():
        raise ValueError("Use Python from an ASCII install path for the AE panel")
    config = dict(python=interpreter, helper=trusted[1].encode("utf8").hex(), cache=str(cache()),
                  file=str(file or ""), board=board, mode=MODES.index(mode), duration=duration)
    from layout_knowledge import RULES
    raw = (HERE / "pen_panel.jsxinc").read_text("utf-8")
    for slot, module in (("TEXT", "text_motion"), ("SEQUENCE", "motion_plan"), ("LINKS", "callouts"),
                         ("REVIEW", "timeline_qc"), ("REPORT", "review_report")):
        marker = f"// QC_{slot}_ENGINE"
        if raw.count(marker) != 1:
            raise ValueError(f"Missing or duplicate panel module slot {slot}")
        raw = raw.replace(marker, (HERE / f"{module}.jsxinc").read_text("utf-8"))
    if raw.count("__QC_RULES__") != 1:
        raise ValueError("Missing embedded design rules")
    raw = raw.replace("__QC_RULES__", json.dumps(RULES, ensure_ascii=True, separators=(",", ":")))
    text = raw.replace("__PEN_PANEL__", json.dumps(config, ensure_ascii=True).replace("#", r"\u0023"))
    source = re.sub(r"[^\x00-\x7f]", lambda m: json.dumps(m[0])[1:-1], text)
    return source


def foreground_pen(user, kernel, expected):
    pid = wintypes.DWORD()
    hwnd = user.GetForegroundWindow()
    if not hwnd or not user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid)):
        return False
    title = ctypes.create_unicode_buffer(1024)
    if not user.GetWindowTextW(hwnd, title, len(title)) or title.value.strip().casefold() != expected:
        return False
    handle = kernel.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    try:
        name = ctypes.create_unicode_buffer(32768)
        length = wintypes.DWORD(len(name))
        return bool(kernel.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(length))
                    and Path(name.value).name.lower() == "pen.exe")
    finally:
        kernel.CloseHandle(handle)


def hotkey(argv):
    user, kernel = ctypes.windll.user32, ctypes.windll.kernel32
    user.GetForegroundWindow.restype = wintypes.HWND
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    expected = Path(argv[argv.index("sync")+1]).name.casefold()
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                                  wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    print("绑定文档", argv[argv.index("sync") + 1], next(
        (arg[8:] for arg in argv if arg.startswith("--board=")), "单画板"), flush=True)
    print("仅在 Pen 前台且标题与绑定文件名相同时启用 Ctrl+Alt+F9。快捷键同步上面绑定的文档。保存后再按，回到本窗口按 Ctrl+C 结束。", flush=True)
    msg, bound = wintypes.MSG(), False
    try:
        while True:
            active = foreground_pen(user, kernel, expected)
            if active and not bound:
                bound = bool(user.RegisterHotKey(None, 1, 0x4003, 0x78))  # ALT + CTRL + NOREPEAT
                if not bound:
                    raise RuntimeError("Ctrl+Alt+F9 注册失败，请确认是否已被占用。")
            elif bound and not active:
                user.UnregisterHotKey(None, 1)
                bound = False
            if user.PeekMessageW(ctypes.byref(msg), None, 0x312, 0x312, 1):
                if bound and msg.wParam == 1 and foreground_pen(user, kernel, expected):
                    user.UnregisterHotKey(None, 1)
                    bound = False
                    print("同步中…", flush=True)
                    print(run(argv), flush=True)
            time.sleep(0.12)
    finally:
        if bound:
            user.UnregisterHotKey(None, 1)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    make = sub.add_parser("panel", help="Create a local AE script bound to this Python installation")
    make.add_argument("--out", required=True, type=Path)
    make.add_argument("--file", type=Path)
    keys = sub.add_parser("hotkey", help="Ctrl+Alt+F9 in Pen until Ctrl+C")
    keys.add_argument("file", type=Path)
    for action in (make, keys):
        action.add_argument("--board", default="")
        action.add_argument("--mode", choices=MODES, default="smart")
        action.add_argument("--duration", type=float, default=2.5)
    sub.add_parser("launch").add_argument("payload")
    job = sub.add_parser("dispatch")
    job.add_argument("ticket")
    job.add_argument("payload")
    args = cli.parse_args()
    if sys.platform != "win32":
        cli.error("Requires Windows")
    if args.action == "dispatch":
        dispatch(args.ticket, args.payload)
    elif args.action == "launch":
        launch(args.payload)
    elif args.action == "panel":
        panel(args.out, args.file, args.board, args.mode, args.duration)
    else:
        hotkey(command("sync", args.file.absolute(), args.board, args.mode, args.duration))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, RuntimeError) as err:
        raise SystemExit(str(err))
