"""Install the complete user Skill and the dockable Windows panel from a trusted release."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
from datetime import datetime

import pen_hosts as hosts
import pen_shortcut

VERSION = "1.2.2"
NAME = "ae-layout-qc"
PANEL = "Pen AE Layout QC.jsx"
RECEIPT = ".ae-layout-qc-install.json"
ROOT = Path(__file__).resolve().parent.parent
RUNTIME = "AELayoutQC"
AGENTS = {"codex": ".agents", "claude": ".claude", "cursor": ".cursor"}
# No user settings, saved documents, compiled code, generated JSX, caches or git metadata.
GROUPS = {"scripts": (".py", ".jsxinc"), "references": (".md",), "agents": (".yaml",),
          "docs": (".md", ".svg", ".html", ".png"), "tools": (".py", ".svg")}
FILES = ("SKILL.md", "requirements.txt", "README.md", "README.en.md",
         "examples/manifest.json", "examples/manifest-faults.json",
         "examples/README.md", "examples/pen-demo.pen")


REQUIRED = ("agents/openai.yaml", "references/install.md", "references/glass.md",
            "references/layout-review.md", "references/versions.md", "references/revision-adapter.md",
            "references/knowledge.md", "references/updates.md", "references/layout-plan.md",
            "references/text-motion.md", "references/callouts.md", "references/workflow.md", *(
    "scripts/" + name for name in (
        "pen_install.py", "pen_hosts.py", "pen_setup.py", "pen_smoke.py",
        "pen_shortcut.py", "pen_panel.jsxinc", *pen_shortcut.PANEL_PARTS, "pen_capture.py", "pen_canvas.py",
        "pen_batch.py", "pen_batch.jsxinc", "pen_sync.py", "pen_canvas.jsxinc", "pen_bridge.py", "pen_bridge.jsxinc",
        "pen_artwork.py", "pen_local.py", "pen_glass.py", "pen_exchange.py", "pen_mapping.py", "pen_materials.py",
        "pen_offline_layout.py", "pen_components.py", "pen_paints.py", "pen_mcp.py",
        "revision_book.py", "revision_demo.py", "pen_versions.py", "pen_review.py", "layout_knowledge.py", "layout_plan.py",
        "layout_background.py", "text_motion.jsxinc", "motion_plan.jsxinc", "callouts.jsxinc", "callout_demo.py",
        "timeline_qc.jsxinc", "review_report.jsxinc", "studio_walkthrough.py",
        "pen_paths.py", "pen_pixel_compare.py", "pen_scene.py", "run_qc.py",
        "audit_layout.py", "check_contrast.py", "check_motion.py", "check_pixels.py",
        "collect_ae.jsxinc", "measure_ae.jsxinc", "prepare_ae.py",
    )
))


def sha(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def local(path):
    p = Path(path).expanduser()
    if (not p.is_absolute() or p.drive.startswith("\\\\") or ".." in p.parts or
            p.resolve() != p or any(q.is_symlink() or
            (q.exists() and getattr(q.stat(follow_symlinks=False), "st_file_attributes", 0) & 1024)
            for q in (p, *p.parents))):
        raise ValueError("Choose an absolute local path without links or junctions: " + str(p))
    return p


def agent_target(agent="auto", parent=None):
    if parent:
        return local(parent) / NAME
    home = Path.home()
    codex = Path(os.environ.get("CODEX_HOME") or (home / ".codex"))
    if agent == "auto":
        env = {"codex": ("CODEX_THREAD_ID", "CODEX_CI"), "claude": ("CLAUDECODE",),
               "cursor": ("CURSOR_AGENT", "CURSOR_TRACE_ID")}
        found = [a for a, names in env.items() if any(os.environ.get(k) for k in names)]
        if not found:
            found = [a for a, d in AGENTS.items()
                     if (codex if a == "codex" else home / d).is_dir()]
        if len(found) != 1:
            raise ValueError("Specify the current client with --agent codex, claude or cursor, or --skills-dir")
        agent = found[0]
    dest = home / AGENTS[agent] / "skills" / NAME
    if agent == "codex":
        older = codex / "skills" / NAME
        if older.exists() and dest.exists() and older != dest:
            raise ValueError("Two Codex copies detected. Specify the active --skills-dir")
        if older.exists():
            dest = older
    return local(dest)


def resolve_ae(explicit=None):
    if explicit:
        exe = local(explicit)
        if not hosts.is_ae(exe):
            raise ValueError("--ae must name a verified AfterFX.exe")
        return exe, [exe]
    try:
        running = hosts.running_ae()
    except (RuntimeError, OSError) as exc:
        raise RuntimeError("Cannot inspect AE. Select --ae explicitly. " + str(exc)) from exc
    if running:
        paths = list(dict.fromkeys(running))
        if len(paths) == 1 and hosts.is_ae(paths[0]):
            return local(paths[0]), paths
        return None, paths
    found = hosts.find_ae()
    return (local(found[0]) if len(found) == 1 else None), found


def panel_path(exe):
    directory = local(exe.parent / "Scripts")
    if not directory.is_dir():
        raise ValueError("Missing AE Scripts directory: " + str(directory))
    return local(directory / "ScriptUI Panels" / PANEL)


def skill_files(source=ROOT):
    """The source contains only public packaging material. Never mirror an installation."""
    result = {}
    for group, extensions in GROUPS.items():
        for path in (source / group).rglob("*"):
            if path.suffix in extensions and path.is_file():
                rel = path.relative_to(source)
                if any(p.startswith(".") or p == "__pycache__" for p in rel.parts):
                    continue
                if len(rel.parts) > 2 and rel.parts[1] not in ("diagrams", "assets"):
                    continue
                result[rel.as_posix()] = local(path).read_bytes()
    for name in FILES:
        result[name] = local(source / name).read_bytes()
    for name in REQUIRED:
        if not result.get(name):
            raise ValueError("Incomplete release: " + name)
    if b"name: ae-layout-qc" not in result["SKILL.md"].split(b"---", 2)[1]:
        raise ValueError("Skill name mismatch")
    return result


def existing(path):
    return local(path).read_bytes() if path.exists() else None


def atomic(path, data):
    local(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(".aeqc-" + secrets.token_hex(10) + ".tmp")
    with temp.open("xb") as f:
        try:
            f.write(data)
        except BaseException:
            f.close()
            temp.unlink()
            raise
    try:
        temp.replace(path)
    finally:
        if temp.exists():
            temp.unlink()


def transact(tasks, backup_root):
    """Snapshot all replacements before writing. Roll back only our own exact bytes."""
    if not tasks:
        return None
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(4)
    folder = local(backup_root / stamp)
    backups = [(name, before) for _, name, before, _ in tasks if before is not None]
    if backups:
        folder.mkdir(parents=True, exist_ok=False)
        for name, before in backups:
            atomic(folder / name, before)
    done = []
    try:
        for path, _, before, after in tasks:
            if existing(path) != before:
                raise RuntimeError("File changed during setup: " + str(path))
            if after is None:
                path.unlink()
            else:
                atomic(path, after)
            done.append((path, before, after))
            if existing(path) != after:
                raise OSError("Read-back mismatch: " + str(path))
    except BaseException as exc:
        failed = []
        for path, before, after in reversed(done):
            try:
                if existing(path) != after:
                    failed.append(str(path))
                elif before is None:
                    path.unlink()
                else:
                    atomic(path, before)
            except OSError:
                failed.append(str(path))
        raise RuntimeError(f"{exc}. Backup: {folder if backups else 'none'}. "
                           f"Check permissions and retry. Manual review: {failed}") from exc
    return str(folder) if backups else None


def deploy(action, dest, panel, backup_root, *, replace=False, source=ROOT, server=None):
    """The receipt proves ownership, never supplies file paths for writes or deletion."""
    dest = local(dest)
    checkout = (dest / ".git").exists()
    if source == dest and action == "uninstall":
        raise ValueError("Run uninstall from a separate extracted release")
    payload = skill_files(source)
    rec = dest / RECEIPT
    old = existing(rec)
    prior = json.loads(old) if old else {}
    if old and (prior.get("name") != NAME or prior.get("directory") != str(dest)):
        raise ValueError("Install record belongs to another directory")
    managed = prior.get("files", {})
    panels = dict(prior.get("panels", {}))
    remove = action == "uninstall"
    if checkout and rec.exists() and action not in ("verify", "plan"):
        tracked = subprocess.run(["git", "-C", str(dest), "ls-files", "--", RECEIPT],
                                 check=True, capture_output=True)
        if tracked.stdout:
            raise ValueError("Preserve the tracked install record. Check your Git checkout.")
    if remove and not old:
        raise ValueError("No install record. Unmanaged files are kept.")
    panel_only = remove and bool(set(panels) - {str(panel)})
    if panel_only and str(panel) not in panels:
        raise ValueError("Select a previously managed AE target with --ae")
    if remove and set(managed) - set(payload):
        raise ValueError("Use the matching release to uninstall")
    tasks, conflicts, kept = [], [], []
    digests = {}
    def add(path, key, data, known):
        before = existing(path)
        if remove:
            if not known or before is None:
                return
            if sha(before) != known:
                kept.append(key)
                return
            data = None
        elif before == data:
            return
        elif before is not None and sha(before) != known and not replace:
            conflicts.append(key)
        tasks.append((path, key, before, data))
    for rel, data in sorted(payload.items()):
        if not panel_only:
            add(local(dest / rel), "skill/" + rel, data, managed.get(rel))
        digests[rel] = sha(data)
    skill_changes = len(tasks)
    if checkout and (skill_changes or managed) and action not in ("verify", "plan"):
        raise ValueError("Skill is a Git checkout. Preserve local edits and update it through Git.")
    if source == dest and not remove:
        changed = [k for k, v in managed.items() if k not in payload or sha(payload[k]) != v]
        if changed:
            raise ValueError("Local edits detected. Verify or repair from a separate release: "
                             + ", ".join(changed))
    if panel:
        jsx = None if remove else pen_shortcut.panel_source(dest / "scripts").encode("ascii")
        add(panel, "panel/" + PANEL, jsx, panels.get(str(panel)))
        panels[str(panel)] = sha(jsx)
    panel_changes = len(tasks) - skill_changes
    report = dict(directory=str(dest), panel=str(panel) if panel else None,
                  files=len(payload), changes=len(tasks), conflicts=conflicts, preserved=kept,
                  skill="different" if skill_changes else "verified",
                  panelFile=("different" if panel_changes else "verified") if panel else "pending",
                  menu="not-tested", agentLoaded="not-tested")
    if action in ("plan", "verify"):
        return report
    if conflicts:
        return dict(report, status="conflict", next="Review existing files. Back up before --replace.")
    # A new receipt must never claim pre-existing, identical user files for removal.
    if not remove:
        owned = {rel: digests[rel] for rel in payload if rel in managed or
                 any(k == "skill/" + rel for _, k, _, _ in tasks)}
        if panel and not panel_changes and str(panel) not in prior.get("panels", {}):
            panels.pop(str(panel), None)
        state = dict(name=NAME, version=VERSION, directory=str(dest), files=owned, panels=panels,
                     server=str(server) if server else (None if action == "repair" else prior.get("server")))
        data = json.dumps(state, indent=2, ensure_ascii=False, sort_keys=True).encode("utf-8")
    elif panel_only:
        panels.pop(str(panel))
        data = json.dumps(dict(prior, panels=panels), ensure_ascii=False, indent=2,
                          sort_keys=True).encode("utf-8")
    else:
        data = None
    if old != data:
        tasks.append((rec, "skill/" + RECEIPT, old, data))
    backup = transact(tasks, local(backup_root))
    if remove:
        return dict(report, status="removed", skill="shared" if panel_only else "managed-files-removed",
                    panelFile="preserved" if "panel/" + PANEL in kept or str(panel) not in prior.get("panels", {})
                    else "removed", backup=backup)
    return dict(report, status="installed" if tasks else "unchanged", backup=backup,
                skill="verified", panelFile="verified" if panel else "pending")

def deps_ok(exe):
    try:
        return subprocess.run([str(exe), "-B", "-c",
            "from PIL import Image; import PIL,numpy; "
            "assert tuple(map(int,numpy.__version__.split('.')[:2])) >= (1,23); "
            "assert tuple(map(int,PIL.__version__.split('.')[:2])) >= (9,2)"],
            capture_output=True, timeout=40).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def ensure_deps(state, argv):
    """Keep a stable Python for generated JSX. Never change an unrelated environment."""
    exe = local(state / ("py%d%d" % sys.version_info[:2]) / "Scripts" / "python.exe")
    if exe == Path(sys.executable):
        return None
    if not exe.exists() and deps_ok(sys.executable):
        return None
    if not exe.exists():
        subprocess.run([sys.executable, "-B", "-m", "venv", str(exe.parent.parent)], check=True,
                       stdout=sys.stderr)
    if not deps_ok(exe):
        subprocess.run([str(exe), "-B", "-m", "pip", "install", "--only-binary=:all:",
                        "-r", str(ROOT / "requirements.txt")], check=True, stdout=sys.stderr)
    if not deps_ok(exe):
        raise RuntimeError("Python package verification failed")
    return subprocess.call([str(exe), "-B", str(Path(__file__).resolve()), *argv])


def options(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("plan", "install", "repair", "verify", "uninstall"))
    p.add_argument("--agent", choices=["auto", *AGENTS], default="auto")
    p.add_argument("--skills-dir", type=Path, help="Absolute parent directory for ae-layout-qc")
    p.add_argument("--ae", type=Path, help="Explicit path to a signed AfterFX.exe")
    p.add_argument("--server", type=Path, help="Signed Pen desktop MCP executable")
    p.add_argument("--replace", action="store_true", help="Back up and replace reviewed conflicts")
    p.add_argument("--with-pen", action="store_true", help="Fetch and start official Pen setup if missing")
    p.add_argument("--launch-pen", action="store_true", help="Start a verified Pen Desktop")
    p.add_argument("--smoke-dir", type=Path, help="Run a real round trip in a new folder and blank AE")
    args = p.parse_args(argv)
    if args.action not in ("install", "repair") and (args.with_pen or args.replace):
        p.error("--replace and --with-pen require install or repair")
    if args.action in ("plan", "uninstall") and args.launch_pen:
        p.error("--launch-pen requires install, repair or verify")
    if args.smoke_dir and args.action != "verify":
        p.error("--smoke-dir requires verify")
    return args


def main(argv):
    args = options(argv)
    if os.name != "nt" or sys.version_info < (3, 10):
        raise RuntimeError("This installer needs Windows and Python 3.10+")
    state = local(Path(os.environ["LOCALAPPDATA"]) / RUNTIME)
    dest = agent_target(args.agent, args.skills_dir)
    if args.server and not hosts.is_server(local(args.server)):
        raise ValueError("Choose a verified desktop MCP executable")
    changing = args.action in ("install", "repair")
    if changing or args.action == "verify":
        if changing:
            exitcode = ensure_deps(state, argv)
            if exitcode is not None:
                return exitcode
        else:
            runtime = local(state / ("py%d%d" % sys.version_info[:2]) / "Scripts" / "python.exe")
            if runtime.exists() and runtime != Path(sys.executable):
                return subprocess.call([str(runtime), "-B", str(Path(__file__).resolve()), *argv])
    ae, candidates = resolve_ae(args.ae)
    result = dict(version=VERSION, agent=args.agent, action=args.action,
                  python=sys.executable, dependencies=deps_ok(sys.executable),
                  ae=str(ae) if ae else None, candidates=list(map(str, candidates)))
    try:
        running = hosts.running_ae()
        result["aeSession"] = ("not-running" if not running else "multiple" if len(running) != 1
                               else "target" if ae and running[0] == ae else "other")
    except (OSError, RuntimeError):
        result["aeSession"] = "unknown"
    if not ae:
        result["next"] = "Select a signed AfterFX.exe using --ae, then repeat with repair."
    if changing and not result["dependencies"]:
        raise ValueError("Missing required packages")
    report = deploy(args.action, dest, panel_path(ae) if ae else None, state / "backups",
                    replace=args.replace, server=args.server)
    result.update(report)
    if args.action == "uninstall":
        return emit(result, 0)
    if report.get("status") == "conflict":
        return emit(result, 2)
    from pen_setup import setup_pen
    if args.with_pen:
        print("If Windows shows the official Pen setup window, complete setup there.", file=sys.stderr)
    receipt = existing(dest / RECEIPT)
    saved = json.loads(receipt).get("server") if receipt else None
    if args.action == "verify" and args.server and (not saved or args.server != Path(saved)):
        return emit(dict(result, status="pending", next="The AE panel uses a different Pen bridge. "
                         "Run repair --server with the selected path before verification."), 2)
    server = args.server or saved
    if server and not hosts.is_server(local(server)):
        return emit(dict(result, status="pending", next="Saved Pen bridge is stale. Run repair "
                         "to rediscover it, or specify --server."), 2)
    pen = setup_pen(install=args.with_pen, launch=args.launch_pen,
                    verify=args.action == "verify" or (changing and args.launch_pen),
                    server=Path(server) if server else None)
    result.update(pen=pen, sync="not-tested")
    if args.action == "plan":
        return emit(dict(result, status="plan"), 0)
    ready = (ae and report["skill"] == report["panelFile"] == "verified" and
             result["dependencies"] and pen.get("mcp") == "connected")
    if args.smoke_dir and ready and result["aeSession"] != "target":
        return emit(dict(result, status="pending", next="Open just one blank instance of the selected AE."), 2)
    if args.smoke_dir and ready:
        from pen_smoke import roundtrip  # Explicit test only, never run on install.
        try:
            result["sync"] = roundtrip(local(args.smoke_dir), ae, server)
        except Exception as exc:
            result.update(sync="blocked", reason=str(exc), status="pending")
            return emit(result, 2)
    if changing:
        result["filesStatus"] = report["status"]
    result["status"] = ("roundtrip-verified" if args.smoke_dir else "files-and-mcp-verified") if ready else "pending"
    if not ready and not result.get("next"):
        result["next"] = "Check the desktop account and MCP, then run verify. No reinstallation needed."
    return emit(result, 0 if ready else 2)


def emit(result, code):
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return code


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        code = main(sys.argv[1:])
    except Exception as exc:
        code = emit({"status":"blocked", "reason":str(exc)}, 1)
    sys.exit(code)
