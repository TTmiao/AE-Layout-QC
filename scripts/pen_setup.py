"""Pen desktop setup for Windows. No session files or IDE configuration are read.

Download and launch are separately opt-in. The account check belongs to Pen's
Settings > Account. A successful desktop RPC proves connectivity, not sign-in.
"""
from http.client import HTTPException
import os
from pathlib import Path
import platform
import subprocess
import tempfile
import time
from urllib.parse import parse_qsl
from urllib.request import build_opener, HTTPRedirectHandler, Request

import pen_hosts as hosts

WINDOWS = os.name == "nt"
DOWNLOAD = "https://www.pen.dev/download/Pen-win-x64.exe"
DOWNLOADS = "https://www.pen.dev/downloads"
# Accept only the Windows link on the official download page and its release object.
APPROVED = (DOWNLOAD, "https://storage.googleapis.com/pencil-desktop-releases/Pen-win-x64.exe")
MAX_BYTES = 512 * 1024 * 1024
SIGN_IN = "Open Pen. If prompted, sign in there. Check Settings > MCP and rerun verification."


def _official(url):
    if url in APPROVED:
        return True
    # The official endpoint issues short-lived signed URLs for this one object.
    base, _, query = url.partition("?")
    if base != APPROVED[1] or "#" in query or len(query) > 4096:
        return False
    expected = {"X-Goog-" + name for name in
                ("Algorithm", "Credential", "Date", "Expires", "SignedHeaders", "Signature")}
    try:
        pairs = parse_qsl(query, strict_parsing=True, keep_blank_values=True,
                          max_num_fields=len(expected))
    except ValueError:
        return False
    return len(pairs) == len(expected) and {key for key, value in pairs if value} == expected


class _OfficialRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _official(newurl):
            raise ValueError("Unexpected Pen download redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _download(path):
    """Stream into a new file. Verify the exact signed publisher before execution."""
    start = time.monotonic()
    request = Request(DOWNLOAD, headers={"Accept-Encoding": "identity"})
    with build_opener(_OfficialRedirect()).open(request, timeout=30) as response:
        if response.status != 200 or not _official(response.geturl()):
            raise ValueError("Unexpected Pen download response")
        size = response.headers.get("Content-Length")
        size = int(size) if size is not None else None
        if size is not None and not 0 < size <= MAX_BYTES:
            raise ValueError("Invalid Pen installer size")
        count = 0
        with path.open("xb") as stream:
            while True:
                block = response.read(1024 * 1024)
                if not block:
                    break
                count += len(block)
                if count > MAX_BYTES or time.monotonic() - start > 600:
                    raise ValueError("Pen installer size or time limit exceeded")
                stream.write(block)
        if not count or (size is not None and count != size):
            raise ValueError("Incomplete Pen installer")
    if not hosts.signed_by(path, hosts.PEN_PUBLISHERS):
        raise ValueError("Pen installer publisher could not be verified")


def _install():
    # Use the normal Windows installer UI. Never force/kill a pending user decision.
    with tempfile.TemporaryDirectory(prefix="ae-layout-qc-pen-") as folder:
        target = Path(folder).resolve() / "Pen-win-x64.exe"
        _download(target)
        if hosts.pen_candidates() or hosts.running_pen():
            return  # Another installation appeared while downloading.
        subprocess.run([str(target)], cwd=folder, check=True, stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _probe(server):
    from pen_capture import desktop

    with desktop(server) as (tools, call):
        if "get_app_state" in tools and call("get_app_state", {}).strip():
            return "connected"  # Do not store/print document names or addresses.
        return "handshake"


def _x64():
    native = os.environ.get("PROCESSOR_ARCHITEW6432") or platform.machine()
    return native.lower() in {"amd64", "x86_64", "x64"}


def setup_pen(*, install=False, launch=False, verify=False, server=None):
    """Return JSON-safe diagnostics. A plain call only discovers local programs."""
    report = dict(apps=0, servers=0, login="unknown", mcp="unchecked",
                  installed_now=False, running=False)

    def result(status, instruction):
        return dict(report, status=status, next=instruction)

    if not WINDOWS:
        return result("unsupported", "Pen setup in this package requires Windows.")

    explicit = server or os.environ.get(hosts.SERVER_ENV)
    try:
        if explicit:
            if not hosts.is_server(explicit):
                return result("blocked", "Check --server. Select an official signed Pen MCP executable.")
            explicit = Path(explicit)

        apps = hosts.find_pen()
        if explicit:
            # A custom install can be outside registry and standard drive locations.
            for parent in list(explicit.parents)[:4]:
                app = parent / "Pen.exe"
                if hosts.is_pen(app) and explicit in hosts.servers_for(app) and app not in apps:
                    apps.append(app)
        if not apps:
            if hosts.pen_candidates() or hosts.running_pen() or explicit:
                return result("blocked", "Pen files already exist. Verify the installation before retrying.")
            if not install:
                return result("missing", "Install Pen desktop from " + DOWNLOADS + " or enable Pen setup.")
            if not _x64():
                return result("unsupported", "Automatic Pen installation requires Windows x64. See " + DOWNLOADS)
            try:
                _install()
            except ValueError:
                return result("blocked", "Installer verification failed. Check the official download at " + DOWNLOADS)
            except (OSError, HTTPException, subprocess.SubprocessError):
                return result("error", "Pen download or setup did not finish. Check " + DOWNLOADS + " and retry.")
            apps = hosts.find_pen()
            if not apps:
                return result("pending", "Complete Pen setup. Start Pen and rerun verification.")
            report["installed_now"] = True

        servers = [explicit] if explicit else hosts.find_servers()
        report.update(apps=len(apps), servers=len(servers))
        if not servers:
            report["mcp"] = "missing"
            return result("pending", "Check Pen's desktop MCP installation or provide --server.")
        if len(servers) > 1:
            report["mcp"] = "ambiguous"
            return result("ambiguous", "Multiple Pen bridges found. Choose the desired --server.")
        bridge = servers[0]
        matches = [app for app in apps if bridge in hosts.servers_for(app)]
        if len(matches) != 1:
            return result("blocked", "Select the MCP executable bundled with the target Pen installation.")
        app = matches[0]
        active = hosts.running_pen()
        if any(path != app for path in active):
            return result("ambiguous", "Another Pen installation is running. Check the chosen desktop and MCP.")
        report["running"] = bool(active)
        if launch and not active:
            subprocess.Popen([str(app)], cwd=str(app.parent), stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for _ in range(6):
                time.sleep(1)
                started = hosts.running_pen()
                if started:
                    if set(started) != {app}:
                        return result("ambiguous", "Check which Pen installation opened.")
                    report["running"] = True
                    break
            if not report["running"]:
                return result("pending", "Waiting for Pen to start. " + SIGN_IN)
        if not verify:
            return result("launched" if launch and not active else "installed", SIGN_IN)
        if not report["running"]:
            return result("pending", SIGN_IN)
        try:
            report["mcp"] = _probe(bridge)
        except (OSError, ImportError, ValueError, RuntimeError, KeyError, subprocess.SubprocessError):
            report["mcp"] = "failed"
            return result("pending", SIGN_IN)
        if report["mcp"] == "connected":
            return result("connected", "Desktop MCP responded. Check Account in Pen if needed. Run the sample sync.")
        return result("pending", "MCP started but the desktop did not confirm. " + SIGN_IN)
    except (OSError, RuntimeError, KeyError, ValueError, subprocess.SubprocessError):
        return result("error", "Cannot verify Pen or access its process. Check Windows permissions and retry.")
