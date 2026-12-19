"""Offline Pen setup tests. Never open a network connection, installer, or editor."""
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch, MagicMock
from urllib.request import Request

import pen_setup as pen


class Response(io.BytesIO):
    status = 200
    url = pen.APPROVED[1]

    def __init__(self, data, length=None):
        super().__init__(data)
        self.headers = {} if length is None else {"Content-Length": str(length)}

    def geturl(self):
        return self.url


class DownloadTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "installer.exe"
        for name, obj in [("build_opener", pen), ("signed_by", pen.hosts), ("run", subprocess)]:
            scope = patch.object(obj, name)
            self.addCleanup(scope.stop)
            setattr(self, name, scope.start())
        self.opener = self.build_opener.return_value
        self.opener.open.return_value = Response(b"sample", 6)
        self.signed_by.return_value = True

    def test_redirect_allowlist(self):
        handler = pen._OfficialRedirect()
        request = Request(pen.DOWNLOAD)
        allowed = handler.redirect_request(request, None, 302, "Found", {}, pen.APPROVED[1])
        self.assertEqual(allowed.full_url, pen.APPROVED[1])
        for url in ("http://www.pen.dev/download/Pen-win-x64.exe",
                    "https://storage.googleapis.com/another-bucket/Pen-win-x64.exe",
                    "https://www.pen.dev.evil.invalid/download/Pen-win-x64.exe"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                handler.redirect_request(request, None, 302, "Found", {}, url)

    def test_signed_release_url_is_limited_to_the_official_object_and_fields(self):
        query = "?" + "&".join("X-Goog-" + k + "=sample" for k in
                               ("Algorithm", "Credential", "Date", "Expires", "SignedHeaders", "Signature"))
        signed = pen.APPROVED[1] + query
        self.assertTrue(pen._official(signed))
        handler = pen._OfficialRedirect()
        req = handler.redirect_request(Request(pen.DOWNLOAD), None, 302, "Found", {}, signed)
        self.assertEqual(req.full_url, signed)
        for url in (signed + "#fragment", signed + "&next=other", signed + "&X-Goog-Date=sample",
                    signed.replace("Pen-win", "Other-win"), signed.replace("storage.", "other."),
                    signed.replace("Signature=sample", "Signature="), pen.DOWNLOAD + query):
            with self.subTest(url=url):
                self.assertFalse(pen._official(url))

    def test_verified_download_and_no_overwrite(self):
        pen._download(self.path)
        self.assertEqual(self.path.read_bytes(), b"sample")
        self.signed_by.assert_called_once_with(self.path, ("High Agency Inc.",))
        self.assertEqual(self.opener.open.call_args.args[0].full_url, pen.DOWNLOAD)
        self.opener.open.return_value = Response(b"other")
        with self.assertRaises(FileExistsError):
            pen._download(self.path)
        self.assertEqual(self.path.read_bytes(), b"sample")

    def test_reject_invalid_response_before_signing_or_starting(self):
        foreign = Response(b"sample")
        foreign.url = "https://invalid.example/"
        partial = Response(b"abc")
        partial.status = 206
        for answer in (Response(b"", 0), Response(b""), Response(b"small", 90), foreign,
                       partial, Response(b"small", pen.MAX_BYTES + 1), Response(b"too many bytes")):
            self.opener.open.return_value = answer
            with self.subTest(answer=answer), patch.object(pen, "MAX_BYTES", 10), self.assertRaises(ValueError):
                pen._install()
        self.signed_by.assert_not_called()
        self.run.assert_not_called()

    def test_unknown_publisher_cannot_run(self):
        self.signed_by.return_value = False
        with self.assertRaises(ValueError):
            pen._install()
        self.run.assert_not_called()
        self.assertFalse(self.signed_by.call_args.args[0].exists())

    def test_normal_installer_no_silent_flags(self):
        with patch.object(pen.hosts, "pen_candidates", return_value=[]), \
                patch.object(pen.hosts, "running_pen", return_value=[]):
            pen._install()
        cmd = self.run.call_args.args[0]
        self.assertEqual(cmd, [str(self.signed_by.call_args.args[0])])
        self.assertFalse(Path(cmd[0]).exists())
        self.assertTrue(self.run.call_args.kwargs["check"])

    def test_installation_appears_during_download(self):
        with patch.object(pen.hosts, "pen_candidates", return_value=[self.path]):
            pen._install()
        self.run.assert_not_called()


class PenSetupTests(unittest.TestCase):
    def setUp(self):
        self.app = Path.cwd() / "other location" / "Pen.exe"
        self.server = self.app.parent / pen.hosts.MCP_DIR / "mcp-server-windows-x64.exe"
        scopes = [patch.object(pen, "WINDOWS", True),
                  patch.dict(pen.os.environ, {pen.hosts.SERVER_ENV: ""}),
                  patch.object(pen.time, "sleep")]
        for scope in scopes:
            self.addCleanup(scope.stop)
            scope.start()
        for name, obj in [("hosts", pen), ("_install", pen), ("_x64", pen), ("Popen", subprocess),
                          ("desktop", __import__("pen_capture"))]:
            scope = patch.object(obj, name)
            self.addCleanup(scope.stop)
            setattr(self, name, scope.start())
        self.hosts.SERVER_ENV = "AE_LAYOUT_QC_PEN_SERVER"
        self.hosts.pen_candidates.return_value = []
        self.hosts.find_pen.return_value = [self.app]
        self.hosts.find_servers.return_value = [self.server]
        self.hosts.servers_for.return_value = [self.server]
        self.hosts.is_pen.side_effect = lambda path: path == self.app
        self.hosts.is_server.side_effect = lambda path: path == self.server
        self.hosts.running_pen.return_value = []
        self._x64.return_value = True
        self.call = MagicMock(return_value="Sample private filename")
        self._desktop_tools({"execute": {}, "get_app_state": {}})

    def _desktop_tools(self, tools):
        self.desktop.return_value.__enter__.return_value = tools, self.call

    def test_discovery_only_and_repeated_install(self):
        for install in (False, True):
            report = pen.setup_pen(install=install)
            self.assertEqual((report["status"], report["apps"], report["servers"]), ("installed", 1, 1))
            self.assertEqual(report["login"], "unknown")
        self._install.assert_not_called()
        self.Popen.assert_not_called()
        self.desktop.assert_not_called()

    def test_no_installation_until_requested(self):
        self.hosts.find_pen.return_value = []
        self.assertEqual(pen.setup_pen()["status"], "missing")
        self._install.assert_not_called()
        self.hosts.find_pen.side_effect = [[], [self.app]]
        report = pen.setup_pen(install=True)
        self.assertEqual(report["status"], "installed")
        self.assertTrue(report["installed_now"])
        self._install.assert_called_once_with()

    def test_unsupported_platform_or_architecture(self):
        with patch.object(pen, "WINDOWS", False):
            self.assertEqual(pen.setup_pen(install=True)["status"], "unsupported")
        self.hosts.find_pen.return_value = []
        self._x64.return_value = False
        self.assertEqual(pen.setup_pen(install=True)["status"], "unsupported")
        self._install.assert_not_called()

    def test_unverified_candidate_is_not_a_missing_install(self):
        self.hosts.find_pen.return_value = []
        self.hosts.pen_candidates.return_value = [self.app]
        self.assertEqual(pen.setup_pen(install=True)["status"], "blocked")
        self._install.assert_not_called()

    def test_install_failure_and_cancel(self):
        self.hosts.find_pen.return_value = []
        for exc, expected in ((ValueError("signature"), "blocked"), (OSError("private text"), "error"),
                              (None, "pending")):
            self._install.side_effect = exc
            report = pen.setup_pen(install=True, launch=True)
            self.assertEqual(report["status"], expected)
            self.assertNotIn("private text", json.dumps(report))
        self.Popen.assert_not_called()

    def test_missing_mcp_and_multiple_bridges(self):
        for bridges, expected in (([], "missing"), ([self.server, Path("another.exe")], "ambiguous")):
            self.hosts.find_servers.return_value = bridges
            self.assertEqual(pen.setup_pen(install=True, verify=True)["mcp"], expected)
        self._install.assert_not_called()
        self.desktop.assert_not_called()

    def test_explicit_server_resolves_custom_install(self):
        self.hosts.find_pen.return_value = []
        report = pen.setup_pen(install=True, server=self.server)
        self.assertEqual(report["status"], "installed")
        self._install.assert_not_called()
        self.assertEqual(pen.setup_pen(server=Path("unknown.exe"))["status"], "blocked")
        self.hosts.servers_for.return_value = []
        self.assertEqual(pen.setup_pen(server=self.server)["status"], "blocked")

    def test_no_duplicate_process_or_session_access(self):
        self.hosts.running_pen.return_value = [self.app]
        report = pen.setup_pen(launch=True, verify=True)
        self.Popen.assert_not_called()
        self.call.assert_called_once_with("get_app_state", {})
        self.assertEqual((report["status"], report["mcp"]), ("connected", "connected"))
        self.assertEqual(report["login"], "unknown")
        self.assertNotIn("private filename", json.dumps(report))
        self.hosts.running_pen.return_value = [Path("other") / "Pen.exe"]
        self.assertEqual(pen.setup_pen(launch=True)["status"], "ambiguous")
        self.Popen.assert_not_called()

    def test_start_only_on_request_and_wait_for_verification(self):
        self.assertEqual(pen.setup_pen(verify=True)["status"], "pending")
        self.desktop.assert_not_called()
        self.Popen.assert_not_called()
        self.hosts.running_pen.side_effect = [[], [], [self.app]]
        self.assertEqual(pen.setup_pen(launch=True, verify=True)["status"], "connected")
        self.assertEqual(self.Popen.call_args.args[0], [str(self.app)])

    def test_handshake_and_errors_are_not_connectivity(self):
        self.hosts.running_pen.return_value = [self.app]
        self._desktop_tools({"execute": {}})
        self.assertEqual(pen.setup_pen(verify=True)["mcp"], "handshake")
        self.call.assert_not_called()
        self._desktop_tools({"execute": {}, "get_app_state": {}})
        self.call.side_effect = RuntimeError("private filename")
        report = pen.setup_pen(verify=True)
        self.assertEqual((report["status"], report["mcp"]), ("pending", "failed"))
        self.assertNotIn("private filename", json.dumps(report))

    def test_delayed_start_does_not_claim_success(self):
        self.assertEqual(pen.setup_pen(launch=True)["status"], "pending")
        self.hosts.running_pen.side_effect = [[], [Path("unknown")]]
        self.assertEqual(pen.setup_pen(launch=True)["status"], "ambiguous")
        self.hosts.running_pen.side_effect = [[], [self.app]]
        report = pen.setup_pen(launch=True)
        self.assertEqual(report["status"], "launched")
        self.assertTrue(report["running"])
        self.desktop.assert_not_called()


if __name__ == "__main__":
    unittest.main()
