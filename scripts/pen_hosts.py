"""Read-only Windows host discovery. Registry values are hints, never commands."""
from functools import lru_cache
import json
import os
from pathlib import Path
import re
import subprocess

PEN_PUBLISHERS = ("High Agency Inc.",)
ADOBE_PUBLISHERS = ("Adobe Inc.", "Adobe Systems Incorporated")
MCP_DIR = Path("resources/app.asar.unpacked/out")
SERVER_ENV = "AE_LAYOUT_QC_PEN_SERVER"


def _powershell(script, **env):
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    # A parent PowerShell 7 may export a module path incompatible with Windows PowerShell.
    command = ("$ErrorActionPreference='Stop';[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
               "$env:PSModulePath=$PSHOME+'\\Modules';" + script)
    result = subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-Command", command],
                            env={**os.environ, **env}, stdin=subprocess.DEVNULL, capture_output=True,
                            timeout=20, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    return result.stdout.decode("utf-8-sig").strip()


def _local(path):
    # Reject network, device, relative and redirected paths before using a registry hint.
    if (not path.is_absolute() or path.drive.startswith(("//", "\\\\"))
            or ".." in path.parts or ":" in str(path)[len(path.drive):]):
        return False
    try:
        return path.resolve(strict=True) == path
    except (OSError, ValueError, RuntimeError):
        return False


@lru_cache(maxsize=64)
def _identity(path, stat_key):
    # Do not interpolate paths into PowerShell. Index the cache by file identity and times.
    data = _powershell(
        "$f=$env:AE_QC_CHECK_FILE;"
        "$s=Get-AuthenticodeSignature -LiteralPath $f;"
        "if ($s.Status -eq 'Valid'){"
        "$v=[System.Diagnostics.FileVersionInfo]::GetVersionInfo($f);"
        "ConvertTo-Json -Compress -InputObject @($s.SignerCertificate.GetNameInfo('SimpleName',$false),"
        "$v.ProductName,$v.OriginalFilename)}", AE_QC_CHECK_FILE=str(path))
    values = json.loads(data) if data else None
    if (isinstance(values, list) and len(values) == 3 and
            all(v is None or isinstance(v, str) for v in values)):
        return tuple(values)
    return "", "", ""


def _publisher_info(path):
    if os.name == "nt" and _local(path) and path.is_file():
        try:
            st = path.stat()
            return _identity(path, (st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns))
        except (OSError, KeyError, ValueError, subprocess.SubprocessError):
            pass
    return "", "", ""


def signed_by(path, publishers):
    """Check the Authenticode trust chain and exact publisher common name."""
    publisher = _publisher_info(Path(path))[0]
    return bool(publisher and publisher in publishers)


def is_ae(path):
    exe = Path(path)
    if (exe.name.lower() != "afterfx.exe" or exe.parent.name.lower() != "support files"
            or not _local(exe) or not exe.is_file()):
        return False
    scripts = exe.parent / "Scripts"
    if not _local(scripts) or not scripts.is_dir():
        return False
    panels = scripts / "ScriptUI Panels"
    if os.path.lexists(panels) and (not _local(panels) or not panels.is_dir()):
        return False
    publisher, product, original = _publisher_info(exe)
    return (publisher in ADOBE_PUBLISHERS and (product or "").startswith("Adobe After Effects")
            and (original or "").lower() == "afterfx.exe")


def is_pen(path):
    exe = Path(path)
    if exe.name.lower() != "pen.exe" or not _local(exe) or not exe.is_file():
        return False
    publisher, product, _ = _publisher_info(exe)
    return publisher in PEN_PUBLISHERS and (product or "").lower() in ("pen", "pen.dev")


def is_server(path):
    exe = Path(path)
    return bool(re.fullmatch(r"mcp-server-windows-(x64|arm64)\.exe", exe.name, re.I)
                and _local(exe) and exe.is_file() and signed_by(exe, PEN_PUBLISHERS))


def _running(name):
    if os.name != "nt":
        return []
    try:
        output = _powershell(
            "foreach ($p in [Diagnostics.Process]::GetProcessesByName($env:AE_QC_PROCESS)){"
            "if ($p.HasExited){continue};"
            "$f=$p.MainModule.FileName;"
            "if (!$f){throw 'Unreadable process'};"
            "if ($f -notlike '*.com'){[Console]::WriteLine($f)}}",
            AE_QC_PROCESS=name)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        raise RuntimeError("Cannot determine the running " + name + " executable") from exc
    return [Path(p) for p in output.splitlines() if p]


def _ae_snapshot():
    """Collect process identities, never project names or command lines in the result."""
    if os.name != "nt":
        return []
    # A hidden process alone is not evidence of Dynamic Link. Check the live
    # parent, its start time (PID reuse), session and the exact worker switch.
    script = r"""
$rows = @(foreach ($p in [Diagnostics.Process]::GetProcessesByName('AfterFX')) {
    if ($p.HasExited) { continue }
    $exe = $p.MainModule.FileName
    if (!$exe) { throw 'Unreadable AfterFX process' }
    if ($exe -like '*.com') { continue }
    $window = $p.MainWindowHandle -ne [IntPtr]::Zero
    $manager = $null
    if (!$window) {
        $child = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $p.Id)
        if ($child -and $child.ExecutablePath -eq $exe -and
            $child.CommandLine.Trim() -in @('-m', ('"' + $exe + '" -m'), ($exe + ' -m'))) {
            $parent = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $child.ParentProcessId)
            if ($parent -and $parent.Name -eq 'dynamiclinkmanager.exe' -and
                $parent.SessionId -eq $child.SessionId -and $parent.CreationDate -and
                $parent.CreationDate -le $child.CreationDate) {
                $manager = $parent.ExecutablePath
            }
        }
    }
    if ($p.HasExited) { continue }
    [pscustomobject]@{exe=$exe; pid=$p.Id; window=$window; manager=$manager;
        localSession=($p.SessionId -eq [Diagnostics.Process]::GetCurrentProcess().SessionId)}
})
ConvertTo-Json -Compress -InputObject $rows
"""
    try:
        rows = json.loads(_powershell(script))
        if not isinstance(rows, list):
            raise ValueError("Invalid AE inventory")
        return rows
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        raise RuntimeError("无法核实 AE 进程，请检查运行权限") from exc


def ae_desktops():
    """Keep distinct PIDs, including unresolved workers as blockers (PID 0)."""
    targets = []
    for row in _ae_snapshot():
        exe, pid = Path(row["exe"]), row["pid"]
        if type(pid) is not int or pid <= 0:
            raise RuntimeError("无法核实 AE 进程号")
        if row["window"] is True and row["localSession"] is True:
            targets.append((exe, pid))
            continue
        if row["window"] is False and row["localSession"] is True and row["manager"]:
            manager = Path(row["manager"])
            if (manager.name.lower() == "dynamiclinkmanager.exe" and is_ae(exe)
                    and signed_by(manager, ADOBE_PUBLISHERS)):
                continue
        targets.append((exe, 0))
    return targets


def running_ae():
    """Only verified desktop instances may be reported to the installer."""
    targets = ae_desktops()
    if any(not pid for _, pid in targets):
        raise RuntimeError("存在未确认的 AE 进程，请等待 AE 就绪")
    return [exe for exe, _ in targets]


def running_pen():
    """Pen is multi-process. All renderers of one desktop share the same executable."""
    return list(dict.fromkeys(_running("Pen")))


def _registry(kind):
    """Both user and machine installs, including custom locations and display icons."""
    if os.name != "nt":
        return
    import winreg as reg
    software = r"SOFTWARE\Microsoft\Windows\CurrentVersion"
    exe = "AfterFX.exe" if kind == "ae" else "Pen.exe"
    title = r"(?:Adobe )?After Effects\b" if kind == "ae" else r"Pen(?:\.dev)?(?:\s+\d|$)"

    def value(key, name):
        try:
            data = reg.QueryValueEx(key, name)[0]
            if isinstance(data, str):
                return os.path.expandvars(data).strip()
        except OSError:
            pass
        return ""

    for hive in (reg.HKEY_CURRENT_USER, reg.HKEY_LOCAL_MACHINE):
        for view in (reg.KEY_WOW64_64KEY, reg.KEY_WOW64_32KEY):
            access = reg.KEY_READ | view
            try:
                with reg.OpenKey(hive, software + "\\App Paths\\" + exe, 0, access) as key:
                    yield value(key, "")
            except OSError:
                pass
            branches = [software + r"\Uninstall"]
            if kind == "ae":
                branches.append(r"SOFTWARE\Adobe\After Effects")
            for branch in branches:
                try:
                    with reg.OpenKey(hive, branch, 0, access) as root:
                        for i in range(reg.QueryInfoKey(root)[0]):
                            try:
                                with reg.OpenKey(root, reg.EnumKey(root, i), 0, access) as key:
                                    if branch.endswith("After Effects"):
                                        yield value(key, "InstallPath")
                                    elif re.match(title, value(key, "DisplayName"), re.I):
                                        yield value(key, "InstallLocation")
                                        yield re.sub(r",\s*-?\d+$", "", value(key, "DisplayIcon"))
                            except OSError:
                                continue
                except OSError:
                    continue


def _roots():
    if os.name != "nt":
        return
    import ctypes
    for key in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)", "LOCALAPPDATA"):
        if os.environ.get(key):
            base = Path(os.environ[key])
            yield base / "Programs" if key == "LOCALAPPDATA" else base
    kernel = ctypes.WinDLL("kernel32")
    mask = kernel.GetLogicalDrives()
    for i in range(26):
        if mask & (1 << i):
            root = Path(chr(65 + i) + ":/")
            if kernel.GetDriveTypeW(str(root)) == 3:  # only local fixed drives
                for folder in ("", "Program Files", "Programs", "Apps"):
                    yield root / folder


def _candidates(kind):
    """Search known layout slots only. Do not crawl entire drives or user projects."""
    ae = kind == "ae"
    exe = "AfterFX.exe" if ae else "Pen.exe"
    try:
        yield from (running_ae() if ae else running_pen())
    except RuntimeError:
        pass  # an inaccessible process must not block inspection of installed files
    for hint in _registry(kind):
        if not hint:
            continue
        path = Path(hint.strip('"'))
        if path.name.lower() == exe.lower():
            yield path
        else:
            yield path / exe
            if ae:
                yield path / "Support Files" / exe
    for root in dict.fromkeys(_roots()):
        if not ae:
            for folder in ("Pen", "pen.dev"):
                yield root / folder / exe
            continue
        for base in (root / "Adobe", root):
            if not _local(base):
                continue
            try:
                for folder in base.glob("Adobe After Effects*"):
                    yield folder / "Support Files" / exe
            except OSError:
                continue


def find_ae():
    return [p for p in dict.fromkeys(_candidates("ae")) if is_ae(p)]


def pen_candidates():
    """Present but untrusted desktop files must not be mistaken for missing installs."""
    return [p for p in dict.fromkeys(_candidates("pen"))
            if p.name.lower() == "pen.exe" and _local(p) and p.is_file()]


def find_pen():
    return [p for p in pen_candidates() if is_pen(p)]


def servers_for(pen):
    if not is_pen(pen):
        return []
    folder = Path(pen).parent / MCP_DIR
    return [p for p in (folder / ("mcp-server-windows-" + arch + ".exe")
                        for arch in ("x64", "arm64")) if is_server(p)]


def find_servers():
    return [server for exe in find_pen() for server in servers_for(exe)]


def select_server(override=None):
    explicit = override or os.environ.get(SERVER_ENV)
    if explicit:
        if not is_server(explicit):
            raise ValueError("Pass --server with the absolute path to the signed Pen MCP executable")
        selected = Path(explicit)
    else:
        servers = find_servers()
        if len(servers) != 1:
            raise RuntimeError("Expected one signed Pen desktop MCP executable. "
                               "Check Pen or specify --server / " + SERVER_ENV)
        selected = servers[0]
    active = running_pen()
    if len(active) > 1 or (active and selected not in servers_for(active[0])):
        raise RuntimeError("Use the MCP server bundled with the single running Pen installation")
    return selected
