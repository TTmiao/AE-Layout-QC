"""Offline integration tests for Skill and ScriptUI deployment.

A synthetic release, client home and two fake AE installations live under one
disposable directory. None of the test paths come from an actual application.
"""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import pen_install as setup
import pen_setup


@unittest.skipUnless(sys.version_info >= (3, 10), "Windows installer requires Python 3.10+")
class InstallTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="layout-install-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root / "用户"
        self.release = self.root / "release"
        self.dest = self.home / ".agents" / "skills" / setup.NAME
        self.backups = self.root / "backups"
        self.ae = self.root / "AE 旧版" / "Support Files" / "AfterFX.exe"
        self.other = self.root / "Custom AE" / "Support Files" / "AfterFX.exe"
        for exe in (self.ae, self.other):
            (exe.parent / "Scripts").mkdir(parents=True)
            exe.write_bytes(b"fixture")
        self.panel = setup.panel_path(self.ae)
        self.second = setup.panel_path(self.other)
        self.receipt = self.dest / setup.RECEIPT
        self.entry = self.dest / "SKILL.md"
        self.helper = self.dest / "scripts" / "pen_shortcut.py"
        for rel in (*setup.FILES, *setup.REQUIRED):
            path = self.release / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("---\nname: ae-layout-qc\n---\n" if rel == "SKILL.md" else rel, encoding="utf-8")
        env = {key: "" for key in ("CODEX_HOME", "CODEX_THREAD_ID", "CODEX_CI", "CLAUDECODE",
                                     "CURSOR_AGENT", "CURSOR_TRACE_ID")}
        env.update(APPDATA=str(self.root / "data"), LOCALAPPDATA=str(self.root / "local"))
        self.use(patch.dict(os.environ, env))
        self.use(patch.object(Path, "home", return_value=self.home))
        self.hosts = self.use(patch.object(setup, "hosts"))
        self.hosts.running_ae.return_value = []
        self.hosts.find_ae.return_value = [self.ae]
        self.hosts.is_ae.side_effect = lambda exe: exe in (self.ae, self.other)
        self.deps = self.use(patch.object(setup, "ensure_deps", return_value=None))
        self.use(patch.object(setup, "deps_ok", return_value=True))
        self.pen = self.use(patch.object(pen_setup, "setup_pen", return_value={"mcp": "unchecked"}))
        self.use(patch.object(setup.subprocess, "Popen", side_effect=AssertionError("Unexpected process")))

    def use(self, scope):
        self.addCleanup(scope.stop)
        return scope.start()

    def deploy(self, action, panel=None, **opts):
        return setup.deploy(action, self.dest, panel or self.panel, self.backups,
                            source=self.release, **opts)

    def cli(self, *args):
        # Emulate the supported platform without changing pathlib's native path type.
        output = io.StringIO()
        manifest = setup.skill_files(self.release)
        with patch.object(setup, "os", SimpleNamespace(name="nt", environ=os.environ)), \
                patch.object(setup, "skill_files", return_value=manifest), redirect_stdout(output):
            code = setup.main([*args, "--agent", "codex"])
        return code, json.loads(output.getvalue())

    def snapshot(self):
        return {p.relative_to(self.root): p.read_bytes() if p.is_file() else None
                for p in self.root.rglob("*")}

    def test_client_detection_and_existing_codex_location(self):
        with self.assertRaises(ValueError):
            setup.agent_target()
        for var, root in (("CODEX_THREAD_ID", ".agents"), ("CLAUDECODE", ".claude"), ("CURSOR_AGENT", ".cursor")):
            with patch.dict(os.environ, {var: "active"}):
                self.assertEqual(setup.agent_target(), self.home / root / "skills" / setup.NAME)
        with patch.dict(os.environ, {"CODEX_CI": "1", "CLAUDECODE": "active"}):
            with self.assertRaises(ValueError):
                setup.agent_target()
        older = self.home / ".codex" / "skills" / setup.NAME
        older.mkdir(parents=True)
        self.assertEqual(setup.agent_target("codex"), older)
        self.dest.mkdir(parents=True)
        with self.assertRaises(ValueError):
            setup.agent_target("codex")
        self.assertEqual(setup.agent_target(parent=self.dest.parent), self.dest)

    def test_ae_version_selected_from_running_or_explicit_path(self):
        self.hosts.find_ae.return_value = [self.ae, self.other]
        self.assertIsNone(setup.resolve_ae()[0])
        self.hosts.running_ae.return_value = [self.other]
        self.assertEqual(setup.resolve_ae()[0], self.other)
        self.hosts.running_ae.return_value = [self.ae, self.other]
        self.assertIsNone(setup.resolve_ae()[0])
        self.assertEqual(setup.resolve_ae(self.ae)[0], self.ae)
        with self.assertRaises(ValueError):
            setup.resolve_ae(self.ae.parent / "unknown.exe")
        self.assertEqual(self.panel, self.ae.parent / "Scripts" / "ScriptUI Panels" / setup.PANEL)

    def test_plan_is_read_only_and_verify_does_not_install(self):
        before = self.snapshot()
        code, result = self.cli("plan")
        self.assertEqual((code, result["status"]), (0, "plan"))
        self.assertTrue(result["changes"])
        self.assertEqual(result["panel"], str(self.panel))
        self.pen.assert_called_once_with(install=False, launch=False, verify=False, server=None)
        code, result = self.cli("verify")
        self.assertEqual((code, result["status"]), (2, "pending"))
        self.deps.assert_not_called()
        self.assertEqual(self.snapshot(), before)

    def test_plan_refuses_effectful_flags(self):
        for command in (["plan", "--with-pen"], ["plan", "--launch-pen"],
                        ["verify", "--replace"], ["install", "--smoke-dir", str(self.root)]):
            with self.subTest(command=command), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                setup.options(command)

    def test_cli_multiple_versions_installs_skill_only_until_selected(self):
        self.hosts.find_ae.return_value = [self.ae, self.other]
        code, result = self.cli("install")
        self.assertEqual((code, result["panelFile"]), (2, "pending"))
        self.assertTrue(self.entry.is_file())
        self.assertFalse(self.panel.exists() or self.second.exists())
        self.pen.return_value = {"mcp": "connected"}
        code, result = self.cli("repair", "--ae", str(self.other), "--launch-pen")
        self.assertEqual(code, 0)
        self.assertTrue(self.second.is_file())
        self.assertFalse(self.panel.exists())
        self.assertEqual(result["menu"], "not-tested")
        self.assertEqual(result["sync"], "not-tested")
        self.assertEqual(result["agentLoaded"], "not-tested")

    def test_smoke_requires_exactly_one_running_target_and_explicit_opt_in(self):
        self.pen.return_value = {"mcp": "connected"}
        roundtrip = Mock(return_value="fixture")
        smoke = self.root / "smoke"
        with patch.dict(sys.modules, {"pen_smoke": SimpleNamespace(roundtrip=roundtrip)}):
            self.cli("install")
            self.cli("verify")
            for running in ([], [self.ae, self.ae], [self.other]):
                self.hosts.running_ae.return_value = running
                code, report = self.cli("verify", "--ae", str(self.ae), "--smoke-dir", str(smoke))
                self.assertEqual((code, report["status"]), (2, "pending"))
            roundtrip.assert_not_called()
            self.hosts.running_ae.return_value = [self.ae]
            code, report = self.cli("verify", "--smoke-dir", str(smoke))
            self.assertEqual((code, report["sync"]), (0, "fixture"))
            roundtrip.assert_called_once_with(smoke, self.ae, None)

    def test_verify_uses_the_same_server_as_the_installed_panel(self):
        chosen = self.root / "Other Pen" / "bridge.exe"
        self.hosts.is_server.return_value = True
        self.cli("install")
        self.pen.reset_mock()
        code, result = self.cli("verify", "--server", str(chosen))
        self.assertEqual(code, 2)
        self.assertIn("repair --server", result["next"])
        self.pen.assert_not_called()
        self.cli("repair", "--server", str(chosen))
        self.cli("verify", "--server", str(chosen))
        self.assertEqual(self.pen.call_args.kwargs["server"], chosen)

    def test_incomplete_sync_bundle_is_rejected_before_deployment(self):
        for name in ("pen_capture.py", "pen_canvas.jsxinc", "pen_bridge.py", "run_qc.py",
                     *setup.pen_shortcut.PANEL_PARTS):
            with self.subTest(name=name):
                path = self.release / "scripts" / name
                before = path.read_bytes()
                path.write_bytes(b"")
                with self.assertRaisesRegex(ValueError, "Incomplete release"):
                    self.deploy("install")
                self.assertFalse(self.dest.exists() or self.panel.exists())
                path.write_bytes(before)

    def test_custom_bridge_rechecked_and_repaired_when_missing(self):
        chosen = self.root / "Custom Pen" / "bridge.exe"
        self.hosts.is_server.return_value = True
        self.cli("install", "--server", str(chosen))
        self.cli("verify")
        self.assertEqual(self.pen.call_args.kwargs["server"], chosen)
        self.pen.reset_mock()
        self.hosts.is_server.return_value = False
        code, _ = self.cli("verify")
        self.assertEqual(code, 2)
        self.pen.assert_not_called()
        self.cli("repair")
        self.assertIsNone(self.pen.call_args.kwargs["server"])
        self.assertIsNone(json.loads(self.receipt.read_bytes())["server"])

    def test_partial_release_and_local_settings_do_not_leak(self):
        (self.release / "maintenance.local.json").write_bytes(b"do not install")
        (self.release / "scripts" / "generated.jsx").write_bytes(b"local script")
        files = setup.skill_files(self.release)
        self.assertNotIn("maintenance.local.json", files)
        self.assertNotIn("scripts/generated.jsx", files)
        (self.release / "scripts" / "pen_hosts.py").unlink()
        with self.assertRaises(ValueError):
            self.deploy("install")
        self.assertFalse(self.dest.exists() or self.panel.exists())

    def test_git_checkout_protected_even_with_replace(self):
        (self.dest / ".git").mkdir(parents=True)
        self.entry.write_bytes(b"custom checkout")
        before = self.snapshot()
        with self.assertRaises(ValueError):
            self.deploy("install", replace=True)
        self.assertEqual(self.snapshot(), before)

    def test_git_checkout_removes_only_installed_panel_and_untracked_receipt(self):
        shutil.copytree(self.release, self.dest)
        (self.dest / ".git").mkdir()
        self.deploy("install")
        self.assertTrue(self.panel.exists())
        self.assertEqual(json.loads(self.receipt.read_bytes())["files"], {})
        before = self.snapshot()
        with patch.object(setup.subprocess, "run") as git:
            git.return_value.stdout = self.receipt.name.encode()
            with self.assertRaises(ValueError):
                self.deploy("uninstall")
            self.assertEqual(self.snapshot(), before)
            self.assertIn("ls-files", git.call_args.args[0])
            git.return_value.stdout = b""
            self.deploy("uninstall")
        self.assertFalse(self.panel.exists() or self.receipt.exists())
        self.assertEqual(setup.skill_files(self.release), setup.skill_files(self.dest))

    def test_install_twice_and_repair_missing_files(self):
        first = self.deploy("install")
        self.assertEqual(first["status"], "installed")
        for rel, data in setup.skill_files(self.release).items():
            self.assertEqual((self.dest / rel).read_bytes(), data)
        self.assertIn(str(self.helper).encode().hex(), self.panel.read_text("ascii"))
        before = self.snapshot()
        again = self.deploy("install")
        self.assertEqual((again["status"], again["changes"]), ("unchanged", 0))
        self.assertEqual(self.snapshot(), before)
        self.helper.unlink()
        self.panel.unlink()
        self.assertEqual(self.deploy("verify")["changes"], 2)
        self.assertEqual(self.deploy("repair")["changes"], 2)
        self.assertEqual(self.snapshot(), before)

    def test_modified_files_stop_all_writes_and_replacement_gets_backup(self):
        self.deploy("install")
        self.entry.write_bytes(b"custom skill")
        self.panel.write_bytes(b"edited panel")
        self.helper.unlink()
        before = self.snapshot()
        self.assertEqual(self.deploy("repair")["status"], "conflict")
        self.assertEqual(self.snapshot(), before)
        repaired = self.deploy("repair", replace=True)
        backup = Path(repaired["backup"])
        self.assertEqual((backup / "skill" / self.entry.name).read_bytes(), b"custom skill")
        self.assertEqual((backup / "panel" / self.panel.name).read_bytes(), b"edited panel")
        self.assertEqual(self.deploy("verify")["changes"], 0)

    def test_uninstall_keeps_unmanaged_and_edited_files(self):
        self.dest.mkdir(parents=True)
        self.entry.write_bytes((self.release / self.entry.name).read_bytes())
        private = self.dest / "my-settings.json"
        private.write_bytes(b"custom")
        self.deploy("install")
        self.helper.write_bytes(b"local edit")
        self.panel.write_bytes(b"user panel")
        removed = self.deploy("uninstall")
        self.assertEqual(removed["panelFile"], "preserved")
        self.assertTrue(self.entry.exists())
        self.assertEqual(self.helper.read_bytes(), b"local edit")
        self.assertEqual(self.panel.read_bytes(), b"user panel")
        self.assertEqual(private.read_bytes(), b"custom")
        self.assertFalse(self.receipt.exists())

    def test_two_ae_versions_keep_skill_until_last_panel_is_removed(self):
        self.deploy("install")
        self.deploy("install", self.second)
        self.assertEqual(self.deploy("uninstall")["skill"], "shared")
        self.assertFalse(self.panel.exists())
        self.assertTrue(self.entry.exists() and self.second.exists())
        self.assertEqual(list(json.loads(self.receipt.read_bytes())["panels"]), [str(self.second)])
        self.deploy("uninstall", self.second)
        self.assertFalse(self.entry.exists() or self.second.exists())

    def test_reject_unknown_record_before_deleting(self):
        self.deploy("install")
        state = json.loads(self.receipt.read_bytes())
        state["files"]["../unexpected"] = "invalid"
        self.receipt.write_text(json.dumps(state), encoding="utf-8")
        before = self.snapshot()
        with self.assertRaises(ValueError):
            self.deploy("uninstall")
        self.assertEqual(self.snapshot(), before)

    def test_reject_nested_link_even_without_symlink_privileges(self):
        before = self.snapshot()
        original = Path.is_symlink
        linked = self.dest.parent
        with patch.object(Path, "is_symlink", lambda p: p == linked or original(p)):
            with self.assertRaises(ValueError):
                self.deploy("install")
        with self.assertRaises(ValueError):
            setup.local(self.root / ".." / "elsewhere")
        self.assertEqual(self.snapshot(), before)

    def test_failure_at_receipt_restores_previous_files(self):
        self.panel.parent.mkdir(parents=True)
        self.panel.write_bytes(b"previous panel")
        atomic = setup.atomic

        def fail_receipt(path, data):
            if path == self.receipt:
                raise OSError("fixture: write denied")
            atomic(path, data)

        with patch.object(setup, "atomic", side_effect=fail_receipt), self.assertRaises(RuntimeError):
            self.deploy("install", replace=True)
        self.assertEqual(self.panel.read_bytes(), b"previous panel")
        self.assertFalse(self.receipt.exists() or self.entry.exists())
        self.assertFalse(list(self.dest.rglob("*.tmp")))

    def test_concurrent_edit_survives_rollback(self):
        atomic = setup.atomic

        def edit_after_first_write(path, data):
            atomic(path, data)
            if path == self.entry:
                self.entry.write_bytes(b"concurrent")

        with patch.object(setup, "atomic", side_effect=edit_after_first_write), self.assertRaises(RuntimeError):
            self.deploy("install")
        self.assertEqual(self.entry.read_bytes(), b"concurrent")
        self.assertFalse(self.panel.exists() or self.receipt.exists())


if __name__ == "__main__":
    unittest.main()
