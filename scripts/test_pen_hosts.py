"""Offline Windows discovery fixtures. No Adobe, Pen or registry access."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pen_hosts as hosts


AE = ("Adobe Inc.", "Adobe After Effects 2024", "AfterFX.exe")
PEN = ("High Agency Inc.", "Pen", "Pen.exe")
MCP = ("High Agency Inc.", None, None)


class HostDiscoveryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="host-check-")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve() / "影片 工具"
        self.trusted = {}
        self.processes, self.registry = {"AfterFX": [], "Pen": []}, {"ae": [], "pen": []}
        for key, stub in (("_running", self.processes.__getitem__),
                          ("_ae_snapshot", lambda: [dict(exe=str(path), pid=i+1, window=True,
                                                       localSession=True, manager=None)
                                                    for i, path in enumerate(self.processes["AfterFX"])]),
                          ("_registry", self.registry.__getitem__),
                          ("_roots", lambda: [self.root]),
                          ("_publisher_info", lambda p: self.trusted.get(p, ("", "", "")))):
            replaced = patch.object(hosts, key, stub)
            replaced.start()
            self.addCleanup(replaced.stop)
        env = patch.dict(os.environ, {hosts.SERVER_ENV: ""})
        env.start()
        self.addCleanup(env.stop)

    def file(self, path, identity=None):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
        if identity:
            self.trusted[path] = identity
        return path

    def ae(self, where, trusted=AE):
        path = self.file(self.root / where / "Support Files/AfterFX.exe", trusted)
        (path.parent / "Scripts").mkdir()
        return path

    def pen(self, where="Pen"):
        app = self.file(self.root / where / "Pen.exe", PEN)
        server = self.file(app.parent / hosts.MCP_DIR / "mcp-server-windows-x64.exe", MCP)
        return app, server

    def test_process_registry_and_fixed_volume_are_deduplicated(self):
        active = self.ae("Adobe/Adobe After Effects 2024")
        custom = self.ae("制作组 1/AE")
        other = self.ae("Adobe After Effects 2025")
        self.processes["AfterFX"] = [active, active]
        self.registry["ae"] = [str(active.parent), str(custom.parent.parent), str(custom),
                               str(self.root / "stale"), "", '"%s"' % active]
        self.assertEqual(hosts.running_ae(), [active, active])
        self.assertEqual(hosts.find_ae(), [active, custom, other])

    def test_dynamic_link_does_not_hide_a_second_desktop_or_untrusted_worker(self):
        exe = self.ae("Adobe/Adobe After Effects 2027")
        parent = self.file(self.root / "Premiere/dynamiclinkmanager.exe",
                           ("Adobe Inc.", "Dynamic Link", "dynamiclinkmanager.exe"))
        desk = dict(exe=str(exe), pid=42, window=True, localSession=True, manager=None)
        worker = dict(desk, pid=23, window=False, manager=str(parent))
        with patch.object(hosts, "_ae_snapshot", return_value=[worker, desk]):
            self.assertEqual(hosts.ae_desktops(), [(exe, 42)])
            self.assertEqual(hosts.running_ae(), [exe])
        with patch.object(hosts, "_ae_snapshot", return_value=[worker]):
            self.assertEqual(hosts.running_ae(), [])
        with patch.object(hosts, "_ae_snapshot", return_value=[dict(worker, window=True), desk]):
            self.assertEqual(hosts.running_ae(), [exe, exe])
        for change in (dict(manager=None), dict(manager=str(self.root / "dynamiclinkmanager.exe")),
                       dict(manager=str(exe)), dict(localSession=False), dict(exe=str(self.root / "AfterFX.exe"))):
            with self.subTest(change=change), patch.object(hosts, "_ae_snapshot",
                                                         return_value=[desk, dict(worker, **change)]):
                self.assertEqual(hosts.ae_desktops()[1][1], 0)
                with self.assertRaises(RuntimeError):
                    hosts.running_ae()

    def test_invalid_installations_are_not_a_fallback(self):
        self.ae("Adobe/Adobe After Effects 2027", None)
        self.ae("Adobe After Effects 2025", ("Adobe Inc.", "Other", "AfterFX.exe"))
        invalid = self.file(self.root / "Adobe After Effects 2024/Support Files/AfterFX.exe", AE)
        misplaced = self.file(self.root / "elsewhere/AfterFX.exe", AE)
        self.registry["ae"] = [str(misplaced)]
        self.assertFalse(hosts.is_ae(invalid))
        self.assertFalse(hosts.is_ae(misplaced))
        self.assertEqual(hosts.find_ae(), [])

    def test_panel_folder_rejects_file_and_redirection(self):
        ae = self.ae("Adobe After Effects 2024")
        folder = ae.parent / "Scripts" / "ScriptUI Panels"
        self.file(folder)
        self.assertFalse(hosts.is_ae(ae))
        second = self.ae("Adobe After Effects 2025")
        redirect = second.parent / "Scripts" / "ScriptUI Panels"
        redirect.mkdir()
        resolve = Path.resolve
        with patch.object(Path, "resolve", lambda p, **kw: self.root if p == redirect else resolve(p, **kw)):
            self.assertFalse(hosts.is_ae(second))

    def test_does_not_crawl_arbitrary_project_directories(self):
        self.ae("Other/Customer/Adobe After Effects 2024")
        self.pen("Other/Unused/Pen")
        self.assertEqual(hosts.find_ae(), [])
        self.assertEqual(hosts.find_pen(), [])

    def test_inaccessible_process_does_not_break_install_inventory(self):
        ae = self.ae("Adobe After Effects 2024")
        with patch.object(hosts, "running_ae", side_effect=RuntimeError("unknown")):
            self.assertEqual(hosts.find_ae(), [ae])

    def test_missing_mcp_and_invalid_desktop_signature_are_distinct(self):
        app = self.file(self.root / "Pen/Pen.exe", PEN)
        untrusted = self.file(self.root / "Other/Pen.exe")
        self.registry["pen"] = [str(untrusted)]
        self.assertEqual(hosts.pen_candidates(), [untrusted, app])
        self.assertEqual(hosts.find_pen(), [app])
        self.assertEqual(hosts.find_servers(), [])
        with self.assertRaises(RuntimeError):
            hosts.select_server()

    def test_custom_desktop_location_and_duplicate_renderers(self):
        app, server = self.pen("工作组/[design] & tools")
        self.processes["Pen"] = [app, app, app]
        self.registry["pen"] = [str(app), str(app.parent)]
        self.assertEqual(hosts.running_pen(), [app])
        self.assertEqual(hosts.find_pen(), [app])
        self.assertEqual(hosts.find_servers(), [server])
        self.assertEqual(hosts.select_server(), server)

    def test_ambiguous_server_needs_override_and_cli_takes_priority(self):
        _, one = self.pen()
        _, two = self.pen("pen.dev")
        with self.assertRaises(RuntimeError):
            hosts.select_server()
        os.environ[hosts.SERVER_ENV] = str(one)
        self.assertEqual(hosts.select_server(), one)
        self.assertEqual(hosts.select_server(two), two)

    def test_unsigned_wrong_binary_and_relative_paths_rejected_even_if_explicit(self):
        _, server = self.pen()
        self.trusted[server] = AE
        other = self.file(self.root / "other.exe", MCP)
        self.assertEqual(hosts.find_servers(), [])
        for p in (server, other, Path(server.name), self.root / "no-file.exe"):
            with self.subTest(p=p), self.assertRaises(ValueError):
                hosts.select_server(p)

    def test_server_cannot_route_to_another_running_desktop(self):
        first, server = self.pen()
        second, other = self.pen("pen.dev")
        self.processes["Pen"] = [first, second]
        with self.assertRaises(RuntimeError):
            hosts.select_server(server)
        self.processes["Pen"] = [second]
        with self.assertRaises(RuntimeError):
            hosts.select_server(server)
        self.assertEqual(hosts.select_server(other), other)

    def test_signature_result_does_not_drop_empty_version_fields(self):
        fake = '["High Agency Inc.",null,null]'
        filename = self.root / "installer [1].exe"
        with patch.object(hosts, "_powershell", return_value=fake) as ps:
            self.assertEqual(hosts._identity(filename, (0,)), MCP)
            args, kwargs = ps.call_args
            self.assertNotIn(str(filename), args[0])
            self.assertEqual(kwargs["AE_QC_CHECK_FILE"], str(filename))
            self.assertIn("-InputObject", args[0])


if __name__ == "__main__":
    unittest.main()
