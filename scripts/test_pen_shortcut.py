"""Exercise the ScriptUI launcher without AE, a keyboard hook, or desktop access."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

import pen_shortcut as ui


class PanelTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.doc = self.root / "文档 & 50% #1.pen"
        self.doc.write_text("{}", encoding="utf-8")
        self.hex = "\n".join(("diff", str(self.doc), "Frame_15", "locked", "2.5")).encode("utf-16-be").hex()

    def test_input_is_one_argument(self):
        args = ui.request(self.hex)
        self.assertEqual(args[args.index("diff") + 1], str(self.doc))
        self.assertIn("--board=Frame_15", args)
        self.assertIn("locked", args)
        with self.assertRaises(ValueError):
            ui.request(self.hex + "&")
        for values in [("other", "", "smart", 2.5), ("diff", "bad&x", "smart", 1),
                       ("status", "", "auto", 2), ("sync", "", "manual", 3.1)]:
            action, board, mode, seconds = values
            with self.assertRaises(ValueError):
                ui.command(action, self.doc, board, mode, seconds)

    def test_panel_is_local_portable_jsx_and_exclusive(self):
        out = self.root / "PenSync.jsx"
        with patch.object(ui, "cache", return_value=self.root), redirect_stdout(io.StringIO()):
            ui.panel(out, self.doc, "Frame_15")
            code = out.read_text(encoding="ascii")
            self.assertIn("Frame_15", code)
            self.assertIn("app.scheduleTask", code)
            self.assertNotIn("__PEN_PANEL__", code)
            self.assertNotIn("#1.pen", code)
            self.assertNotIn("eval(", code)
            with self.assertRaises(FileExistsError):
                ui.panel(out)

    def test_async_fork_uses_fixed_worker_and_ticket(self):
        with patch.object(ui.subprocess, "Popen") as popen, redirect_stdout(io.StringIO()) as log:
            ui.launch(self.hex)
            args = popen.call_args[0][0]
            self.assertNotIn("shell", popen.call_args[1])
            self.assertEqual(args[-3:], ["dispatch", log.getvalue().strip()[6:], self.hex])
            self.assertEqual(popen.call_args[1]["stdout"], subprocess.DEVNULL)
            with self.assertRaises(ValueError):
                ui.dispatch("../fake", self.hex)

    def test_success_and_error_feedback(self):
        ticket = "e" * 32
        result = dict(status="pass", revision="V03", board="Frame_15",
                      diff=dict(added=["a", "b"], removed=["c"], moved=[], changed=["d"]))
        with patch.object(ui, "cache", return_value=self.root), patch.object(ui.subprocess, "run") as call:
            call.return_value = subprocess.CompletedProcess([], 0, json.dumps(result).encode())
            ui.dispatch(ticket, self.hex)
            text = (self.root / (ticket + ".txt")).read_text("utf-8")
            self.assertIn("V03", text)
            self.assertIn("新增 2", text)
            self.assertIn("移除 1", text)
            with self.assertRaises(FileExistsError):
                ui.dispatch(ticket, self.hex)
            call.return_value = subprocess.CompletedProcess([], 1, b'{"message":"conflict"}')
            self.assertIn("conflict", ui.run(ui.request(self.hex)))
            call.return_value = subprocess.CompletedProcess([], 1, b"not json")
            self.assertIn("未完成", ui.run(ui.request(self.hex)))

    def test_shortcut_only_fires_in_pen_and_releases_registration(self):
        api = Mock()
        user = api.user32
        args = ui.command("sync", self.doc, "Frame_15", "smart", 2.5)

        def event(msg, *rest):
            msg._obj.wParam = 1
            return True

        user.PeekMessageW.side_effect = event
        active = [False, True, True, True, KeyboardInterrupt()]
        with patch.object(ui.ctypes, "windll", api, create=True), redirect_stdout(io.StringIO()), \
                patch.object(ui, "foreground_pen", side_effect=active), patch.object(ui.time, "sleep"), \
                patch.object(ui, "run") as run, self.assertRaises(KeyboardInterrupt):
            ui.hotkey(args)
        run.assert_called_once_with(args)
        self.assertEqual(user.RegisterHotKey.call_count, 2)
        self.assertEqual(user.UnregisterHotKey.call_count, 2)

    def test_shortcut_conflict_is_not_stolen(self):
        api = Mock()
        api.user32.RegisterHotKey.return_value = False
        with patch.object(ui.ctypes, "windll", api, create=True), redirect_stdout(io.StringIO()), \
                patch.object(ui, "foreground_pen", return_value=True), self.assertRaises(RuntimeError):
            ui.hotkey(ui.command("sync", self.doc, "", "smart", 2.5))
        api.user32.UnregisterHotKey.assert_not_called()


if __name__ == "__main__":
    unittest.main()
