"""Offline orchestration tests. Never start Pen or AE."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import uuid
from types import SimpleNamespace

import pen_sync as sync


def board(key, rows):
    return dict(type="frame", id=key, name=key, children=[
        dict(type="frame", id=key+"list", name="A.list", children=[
            dict(type="frame", name="A.row."+str(i), id=row, children=[
                dict(type="text", name="product", id=row+"label", content=label)])
            for i, (row, label) in enumerate(rows, 1)])])


def capture(doc, revision, selected, server, snapshot_assets=None):
    raw = doc.read_bytes()
    _, nodes = sync.board_nodes(json.loads(raw), selected)
    dest = sync.layout_path(doc.parent, revision)
    sync.bridge.write_new(dest, json.dumps(dict(
        nodes=list(nodes.values()), board=selected, revision=revision,
        source=hashlib.sha256(raw).hexdigest(), assets=snapshot_assets or {})))
    return dest


class OneClick(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.doc = self.root / "sky.pen"
        self.source = board("frame", [("a", "North"), ("b", "South")])
        self.save(self.source)
        self.steps = []
        for mock in (patch.object(sync, "MUTEX", "Local\\test-" + uuid.uuid4().hex),
                     patch.object(sync, "capture", capture),
                     patch.object(sync.bridge, "prepare", return_value=Path("stub.jsx")),
                     patch.object(sync.bridge, "check", return_value=dict(status="pass"))):
            mock.start()
            self.addCleanup(mock.stop)

    def save(self, *frames):
        self.doc.write_text(json.dumps(dict(children=frames)), encoding="utf8")

    def invoke(self, action="sync", **kwargs):
        def driver(root, lease, rev, last, stage, job, ae, timeout):
            self.assertEqual(lease[0].read_text("ascii"), lease[1])
            self.steps.append((stage, rev, last))
            if stage == "import":
                sync.bridge.write_new(sync.project_path(root, rev), "stub")
        return sync.run(action, self.doc, driver=driver, **kwargs)

    def test_diff_by_id_and_idempotence_after_save_as(self):
        self.assertEqual(self.invoke("diff")["diff"]["added"], ["a", "b"])
        self.assertFalse((self.root / "核验").exists())
        self.assertEqual(self.invoke()["revision"], "V01")
        self.doc = self.root / "another.pen"
        self.save(self.source)
        repeated = self.invoke()
        self.assertEqual(repeated["status"], "unchanged")
        self.assertIn("未操作 AE", repeated["message"])
        self.assertEqual(self.steps, [("import", "V01", None), ("reopen", "V01", "V01")])
        self.save(board("frame", [("b", "New title"), ("c", "South")]))
        report = self.invoke()
        self.assertEqual(report["diff"], dict(added=["c"], removed=["a"], moved=["b"], changed=["b"]))
        self.assertEqual(report["previous"], "V01")
        self.assertEqual(self.invoke(mode="locked")["revision"], "V03")

    def test_distinct_pointer_per_board(self):
        self.save(self.source, board("other", [("z", "Zenith")]))
        with self.assertRaises(ValueError):
            self.invoke()
        self.assertEqual(self.invoke(board="frame")["revision"], "V01")
        self.assertEqual(self.invoke(board="other")["revision"], "V02")
        self.save(self.source, board("other", [("z", "Horizon")]))
        self.assertEqual(self.invoke(board="frame")["status"], "unchanged")
        self.assertEqual(self.invoke("status", board="other")["revision"], "V02")
        with self.assertRaisesRegex(ValueError, "Wrong board"):
            self.invoke(board="frame", previous="V02")
        with self.assertRaises(ValueError):
            self.invoke("rollback", board="frame", target="V02")

    def sync_with_late_edit(self, edit):
        def driver(root, lease, rev, last, stage, job, ae, timeout):
            self.steps.append(stage)
            if stage == "import":
                sync.bridge.write_new(sync.project_path(root, rev), "stub")
                edit()
        result = sync.run("sync", self.doc, driver=driver)
        self.assertEqual(self.steps, ["import", "reopen"])
        self.assertEqual((result["revision"], result["status"]), ("V01", "pass"))
        state = next((self.root / "核验").glob("pen-sync-*.json"))
        self.assertEqual(sync.bridge.load(state)["current"], "V01")
        self.assertIn(result["sourceMessage"], result["message"])
        return result

    def test_save_during_import_keeps_verified_snapshot(self):
        expected = hashlib.sha256(self.doc.read_bytes()).hexdigest()
        result = self.sync_with_late_edit(lambda: self.save(board("frame", [("a", "Night")])))
        self.assertEqual(result["sourceStatus"], "changed")
        self.assertIn("源稿", result["sourceMessage"])
        self.assertEqual(sync.bridge.load(sync.layout_path(self.root, "V01"))["source"], expected)
        self.assertEqual(self.invoke()["revision"], "V02")

    def test_disappearing_source_does_not_turn_success_into_failure(self):
        result = self.sync_with_late_edit(self.doc.unlink)
        self.assertEqual(result["sourceStatus"], "unknown")
        self.assertIn("无法复核", result["sourceMessage"])

    def test_same_name_replacement_does_not_auto_publish_again(self):
        image = self.root / "art.png"
        image.write_bytes(b"before")
        self.source["children"][0]["children"][0]["fill"] = {"url": image.name}
        self.save(self.source)
        result = self.sync_with_late_edit(lambda: image.write_bytes(b"second"))
        self.assertEqual(result["sourceStatus"], "changed")
        self.assertIn("素材", result["sourceMessage"])
        self.assertEqual(self.invoke("diff")["diff"]["changed"], ["a"])
        new = self.invoke()
        self.assertEqual((new["revision"], new["sourceStatus"]), ("V02", "current"))
        self.assertEqual(new["diff"]["changed"], ["a"])
        self.assertFalse(self.invoke("diff")["diff"]["changed"])
        self.assertEqual(self.invoke()["status"], "unchanged")

    def test_failure_does_not_advance_pointer_or_reuse_partial_outputs(self):
        self.invoke()
        self.save(board("frame", [("a", "West")]))
        with patch.object(sync.bridge, "check", side_effect=[{"status": s} for s in ("pass","fail","pass")]):
            with self.assertRaisesRegex(RuntimeError, "已重新打开同步前的验收版 V01"):
                self.invoke()
        self.assertEqual(self.steps[-1], ("recover", "V01", "V02"))
        self.assertEqual(self.invoke("status")["revision"], "V01")
        self.assertEqual(self.invoke()["revision"], "V03")
        before = self.doc.read_bytes()
        self.assertEqual(self.invoke("rollback")["revision"], "V01")
        self.assertEqual(self.doc.read_bytes(), before)
        self.assertEqual(self.steps[-1], ("rollback", "V01", "V03"))
        self.assertEqual(self.invoke("rollback", target="V03")["revision"], "V03")

    def test_existing_verified_baseline_and_abort(self):
        (self.root / "核验").mkdir()
        capture(self.doc, "V04", "frame", None)
        sync.bridge.write_new(sync.project_path(self.root, "V04"), "baseline")
        self.assertEqual(self.invoke(previous="V04")["revision"], "V05")
        with self.assertRaisesRegex(RuntimeError, "AE busy"):
            sync.run("rollback", self.doc, driver=lambda *args: self.fail_sync())
        self.assertEqual(self.invoke("status")["revision"], "V05")
        self.assertEqual(self.invoke("rollback")["revision"], "V04")

    @staticmethod
    def fail_sync():
        raise RuntimeError("AE busy")

    def test_open_verified_head_without_reimport_or_pointer_change(self):
        with self.assertRaisesRegex(ValueError, "尚无"):
            self.invoke("open")
        self.invoke()
        self.save(board("frame", [("a", "Revised")]))
        report = self.invoke("open")
        self.assertEqual(self.steps[-1], ("open", "V01", "V01"))
        self.assertEqual(report["revision"], "V01")
        with self.assertRaises(ValueError):
            self.invoke("open", previous="V01")
        with patch.object(sync.bridge, "check", return_value={"status": "fail"}):
            with self.assertRaisesRegex(ValueError, "verified"):
                self.invoke("open")
        self.assertEqual(len(self.steps), 3)

    def test_pre_save_error_or_timeout_leaves_ae_untouched_by_recovery(self):
        self.invoke()
        self.save(board("frame", [("b", "Sky")]))
        stages = []
        def fail(root, lease, rev, last, stage, job, ae, timeout):
            stages.append(stage)
            if rev == "V02":
                raise RuntimeError("Source conflict")
            sync.bridge.write_new(sync.project_path(root, rev), "pending")
            raise TimeoutError("Busy")
        for error in ("Source conflict", "Busy"):
            with self.assertRaisesRegex(RuntimeError, "勿覆盖前版.*" + error):
                sync.run("sync", self.doc, driver=fail)
        self.assertEqual(stages, ["import", "import"])
        self.assertEqual(self.invoke("status")["revision"], "V01")

    def test_recovery_refusal_preserves_both_errors_and_head(self):
        self.invoke()
        self.save(board("frame", [("a", "Horizon")]))
        def reject(root, lease, rev, last, stage, job, ae, timeout):
            if stage == "import":
                sync.bridge.write_new(sync.project_path(root, rev), "candidate")
            elif stage == "reopen":
                raise RuntimeError("Readback failed")
            else:
                self.assertEqual((stage, rev, last), ("recover", "V01", "V02"))
                raise RuntimeError("Dirty")
        with self.assertRaisesRegex(RuntimeError, "未能恢复前版 Dirty.*Readback failed"):
            sync.run("sync", self.doc, driver=reject)
        self.assertEqual(self.invoke("status")["revision"], "V01")

    def test_mutual_exclusion_and_revision_guard(self):
        with sync.exclusive(self.root):
            with self.assertRaises(RuntimeError):
                self.invoke()
        self.assertEqual(self.invoke()["revision"], "V01")
        with self.assertRaises(ValueError):
            self.invoke(previous="../another")
        (self.root / "Pen_V99.aep").touch()
        with self.assertRaisesRegex(ValueError, "V99"):
            sync.reserve(self.root)

    def test_unicode_in_ae_expression_and_dirty_guard(self):
        example = "星 空' #include🎈.jsx"
        expr = sync.ae_expression(example)
        self.assertRegex(expr, r"^\$\.evalFile\(File\('(?:\\u[0-9a-f]{4})+'\)\);$")
        self.assertIn(r"\ud83c\udf88", expr)
        lease = ("lock", "nonce", {"aePID": 42})
        script = sync.wrapper(lease, "V01", "V02", example, "marker")
        self.assertIn(r"^\s*42\s*$", script)
        self.assertLess(script.index("system.callSystem"), script.index("p.close("))
        self.assertLess(script.index("system.callSystem"), script.index("$.evalFile("))
        self.assertTrue(script.isascii())
        self.assertNotIn("#include", script)
        self.assertLess(script.index("!p.dirty"), script.index("p.close("))
        self.assertLess(script.index("Another AE project"), script.index("p.close("))
        self.assertLess(script.index("Candidate is not open"), script.index("p.close("))
        opening = sync.wrapper(lease, "V01", None, None, "marker", "open")
        self.assertIn('target=null,job=null,stage="open"', opening)
        self.assertIn('else if(prior&&!p.file)', opening)

    def test_open_rollback_recovery_verify_saved_board_before_success(self):
        self.invoke()
        layout = sync.layout_path(self.root, "V01")
        evidence = layout.with_name("V01_AE.json")
        report = dict(board=48, revision="V01", source=sync.bridge.load(layout)["source"])
        evidence.write_text(json.dumps(report), encoding="utf8")
        identity = sync.board_identity(self.root, "V01")
        self.assertEqual(identity, ("PenQC.frame", 48))
        for stage in ("open", "rollback", "recover"):
            target = None if stage == "open" else "V01"
            script = sync.wrapper(("lease", "nonce", {"aePID": 42}), "V01", target, None, "result", stage, identity)
            self.assertIn("stage==='" + stage + "'", script)
            self.assertIn('var expected=["PenQC.frame", 48]', script)
            self.assertIn("Duplicate target board", script)
            self.assertIn("match.id===id[1]", script)
            self.assertLess(script.index("app.open(target)"), script.index("checkBoard(p,expected)"))
            self.assertLess(script.index("checkBoard(p,expected)"), script.rindex("finish('DONE')"))
        for change in (dict(board=True), dict(board="48"), dict(board=0),
                       dict(source="other"), dict(revision="V02")):
            evidence.write_text(json.dumps({**report, **change}), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "target board evidence"):
                sync.board_identity(self.root, "V01")

    def test_wrong_target_cannot_publish_rollback(self):
        self.invoke()
        self.save(board("frame", [("a", "Edited")]))
        self.invoke()
        def reject(*args):
            raise RuntimeError("Wrong or missing target board")
        with self.assertRaisesRegex(RuntimeError, "Wrong or missing target board"):
            sync.run("rollback", self.doc, driver=reject)
        self.assertEqual(self.invoke("status")["revision"], "V02")

    def test_roll_back_the_host_if_pointer_publication_fails(self):
        self.invoke()
        self.save(board("frame", [("a", "Edited")]))
        self.invoke()
        with patch.object(Path, "replace", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(RuntimeError, "已恢复.*V02.*disk full"):
                self.invoke("rollback")
        self.assertEqual(self.steps[-2:], [("rollback", "V01", "V02"), ("recover", "V02", "V01")])
        self.assertFalse(list((self.root / "核验").glob("*.tmp")))
        self.assertEqual(self.invoke("status")["revision"], "V02")

    def test_ticket_cannot_repeat_a_completed_operation(self):
        with patch.dict(sync.os.environ, PENQC_TICKET="b" * 32):
            self.invoke()
            self.save(board("frame", [("a", "Edited")]))
            with self.assertRaisesRegex(RuntimeError, "票据"):
                self.invoke()
            self.assertEqual(self.invoke("status")["revision"], "V01")

    def test_rollback_timeout_never_launches_a_second_operation(self):
        self.invoke()
        self.save(board("frame", [("a", "Edited")]))
        self.invoke()
        def late(*args):
            self.steps.append(args[4])
            raise TimeoutError("late")
        with self.assertRaisesRegex(TimeoutError, "late"):
            sync.run("rollback", self.doc, driver=late)
        self.assertEqual(self.steps[-1], "rollback")
        self.assertEqual(self.invoke("status")["revision"], "V02")

    def test_dirty_recovery_on_publish_error_keeps_original_error_and_head(self):
        self.invoke()
        self.save(board("frame", [("a", "Edited")]))
        self.invoke()
        def switch(*args):
            if args[4] == "recover":
                raise RuntimeError("Dirty")
        with patch.object(Path, "replace", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(RuntimeError, "V02.*V01.*disk full.*Dirty"):
                sync.run("rollback", self.doc, driver=switch)
        self.assertEqual(self.invoke("status")["revision"], "V02")

    def test_terminal_marker_wins_even_after_wait_deadline(self):
        marker = self.root / "late.txt"
        marker.write_text("DONE\n")
        sync.wait_for_ae(None, marker, None, None, False, "V01", 0)

    def test_incomplete_pending_ticket_never_claims_ae(self):
        path = self.root / "pending.json"
        def full(data, stream, **kwargs):
            stream.write('{"')
            raise OSError("no space")
        with patch.object(sync.json, "dump", side_effect=full), self.assertRaises(OSError):
            sync.mark_pending(path, dict(key="x"))
        self.assertFalse(path.exists())
        self.assertFalse(list(self.root.glob("*.tmp")))
        sync.mark_pending(path, dict(key="fresh"))
        with patch.object(Path, "unlink", side_effect=PermissionError("busy")):
            with self.assertRaisesRegex(TimeoutError, "版本记录未更新"):
                sync.clear_pending(path)
        self.assertEqual(sync.bridge.load(path), dict(key="fresh"))

    def test_standalone_inspection_does_not_create_pending_publication(self):
        lease = (self.root / "lock", "nonce", {"aePID": 42})
        with patch.object(sync, "desktop_ae", return_value="AfterFX"), \
                patch.object(sync.subprocess, "Popen"), \
                patch.object(sync.subprocess, "CREATE_NO_WINDOW", 0, create=True), \
                patch.object(sync, "wait_for_ae", side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):
                sync.dispatch(self.root, lease, "V00", None, "inspect", "job", None, 1)
        self.assertFalse(sync.pending_path(self.root).exists())

    def test_retry_only_probes_late_operation_and_refuses_mismatched_project(self):
        self.invoke()
        self.save(board("frame", [("a", "Edited")]))
        def fake_desktop(override, lease):
            lease[2]["aePID"] = 42
            return Path("AfterFX")
        with patch.object(sync, "desktop_ae", side_effect=fake_desktop), \
                patch.object(sync.subprocess, "Popen"), \
                patch.object(sync.subprocess, "CREATE_NO_WINDOW", 0, create=True), \
                patch.object(sync, "wait_for_ae", side_effect=TimeoutError):
            with self.assertRaisesRegex(RuntimeError, "待核实"):
                sync.run("sync", self.doc)
        pending = sync.pending_path(self.root)
        old = sync.bridge.load(pending)
        self.assertEqual((old["head"], old["revision"]), ("V01", "V02"))
        lane = self.root / "work" / "V02"
        (lane / (old["key"] + ".txt")).write_text("DONE\n")
        sync.project_path(self.root, "V02").touch()
        self.assertEqual(self.invoke("status")["revision"], "V01")
        with patch.object(sync, "dispatch", side_effect=RuntimeError("Another AE project")) as probe:
            with self.assertRaisesRegex(RuntimeError, "已有 Pen_V02.aep.*暂停写入"):
                self.invoke()
            self.assertEqual(probe.call_args.args[2:5], ("V01", "V01", "probe"))
        self.assertTrue(pending.exists())
        with patch.object(sync, "dispatch") as probe, patch.dict(sync.os.environ, PENQC_TICKET="d" * 32):
            with self.assertRaisesRegex(RuntimeError, "本次仅核对"):
                self.invoke()
            with self.assertRaisesRegex(RuntimeError, "票据"):
                self.invoke()
            self.assertEqual(probe.call_count, 1)
        self.assertFalse(pending.exists())
        self.assertEqual(self.invoke("status")["revision"], "V01")
        self.assertEqual(len(self.steps), 2)


class RunningHostTest(unittest.TestCase):
    def target(self, observations, override=None, trusted=True, lease=None):
        rows = [([(exe, i+1) for i, exe in enumerate(obs)] if isinstance(obs, list) else obs)
                for obs in observations]
        with patch.object(sync, "os", SimpleNamespace(name="nt")), \
                patch.object(sync.pen_hosts, "ae_desktops", side_effect=rows), \
                patch.object(sync.pen_hosts, "is_ae", return_value=trusted), \
                patch.object(sync.time, "sleep"):
            return sync.desktop_ae(override, lease)

    def test_pin_desktop_for_entire_request(self):
        path = Path("AE/Support Files/AfterFX.exe")
        lease = ("lock", "nonce", {})
        self.assertEqual(self.target([[path]], lease=lease), path)
        self.assertEqual(lease[2]["aePID"], 1)
        with self.assertRaisesRegex(RuntimeError, "窗口已更换"):
            self.target([[path]], lease=("lock", "nonce", {"aePID": 2}))
        for pid in (0, None, -1, "42", True):
            with self.assertRaises(ValueError):
                sync.wrapper(("lock", "nonce", {"aePID": pid}), None, None, None, "marker")

    def test_different_version_and_transient_sender(self):
        path = Path("自定义目录/AE 2024/Support Files/AfterFX.exe")
        self.assertEqual(self.target([[path, path], [path]]), path)
        self.assertEqual(self.target([[path]], path), path)

    def test_manual_path_cannot_override_different_or_unsigned_process(self):
        path = Path("AE 2024/Support Files/AfterFX.exe")
        with self.assertRaises(ValueError):
            self.target([[path]], Path("AE 2025/Support Files/AfterFX.exe"))
        with self.assertRaises(ValueError):
            self.target([[path]], trusted=False)

    def test_no_instance_two_pids_and_process_access_failure_are_not_guesses(self):
        path = Path("AE 2024/Support Files/AfterFX.exe")
        for observations in ([[]] * 3, [[path, path]] * 3, [RuntimeError("access denied")]):
            with self.subTest(observations=observations), self.assertRaises(RuntimeError):
                self.target(observations, path)


if __name__ == "__main__":
    unittest.main()
