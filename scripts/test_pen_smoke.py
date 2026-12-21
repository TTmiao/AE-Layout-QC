"""Disposable host integration contract. These tests never start desktop applications."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pen_canvas
import pen_smoke as smoke
import pen_sync


class SetupRoundTrip(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve() / "Example"
        self.calls = []
        for module, name, effect in ((pen_sync, "desktop_ae", None),
                                     (pen_sync, "dispatch", self.dispatch),
                                     (pen_canvas, "run", self.canvas)):
            mock = patch.object(module, name, side_effect=effect)
            setattr(self, "mock_" + name, mock.start())
            self.addCleanup(mock.stop)
        self.bad_text = False

    def dispatch(self, root, lease, revision, prior, stage, job, ae, timeout):
        self.assertEqual(root, self.root)
        self.assertEqual(stage, "inspect")
        self.calls.append(revision)
        if revision == "V00":
            self.assertIsNone(prior)
            probe = job.read_text("utf-8")
            self.assertIn("getFontsByPostScriptName", probe)
            self.assertNotIn("save(", probe)
            return
        body = job.read_text("utf-8-sig")
        self.assertEqual(prior, revision)
        self.assertIn("Pen_" + revision + ".aep", body)
        self.assertIn("PenArt|QCText|node", body)
        self.assertIn("!p.dirty", body)
        self.assertIn("setValueAtTime" if revision == "V01" else "k.numKeys===2", body)
        if revision == "V03":
            self.assertNotIn("p.save(", body)
            self.assertIn('t.text==="Returned from AE"', body)

    def canvas(self, action, source, **options):
        self.calls.append(action)
        self.assertEqual(source.parent, self.root)
        self.assertEqual(options["board"], smoke.BOARD)
        doc = json.loads(source.read_text("utf-8"))
        accepted = source.name.startswith("Pen-from-AE-")
        second = source.name == "setup-1.pen" or accepted
        if not accepted:
            self.assertEqual(doc, smoke.fixture(second))
        if action == "sync":
            rev = "V03" if accepted else "V02" if second else "V01"
            if accepted and getattr(self, "skip_resync", False):
                return dict(status="unchanged", revision="V02")
            (self.root / "work" / rev).mkdir(parents=True)
            record = pen_canvas.record(self.root, rev, "scene.json")
            record.parent.mkdir(exist_ok=True)
            x = 72 if second and not getattr(self, "stale_position", False) else 44
            scene = dict(nodes=[dict(id=smoke.LABEL, b=dict(x=x),
                                     text=doc["children"][0]["children"][1]["content"])])
            if accepted:
                scene["nodes"][0].update(getattr(self, "stale_resync", {}))
            record.write_text(json.dumps(scene), encoding="utf-8")
            return dict(status="pass", revision=rev)
        self.assertEqual(action, "pull")
        copy = self.root / "Pen-from-AE-V02-ffee3322.pen"
        if not self.bad_text:
            doc["children"][0]["children"][1]["content"] = "Returned from AE"
        copy.write_text(json.dumps(doc), encoding="utf-8")
        return dict(copy=str(copy), status="pass", revision="V02")

    def test_guard_precedes_every_write_to_app(self):
        self.mock_dispatch.side_effect = RuntimeError("Another AE project is open")
        with self.assertRaisesRegex(RuntimeError, "Another AE"):
            smoke.roundtrip(self.root, "ae")
        self.mock_run.assert_not_called()
        self.assertFalse(list(self.root.glob("*.pen")))

    def test_existing_folder_refused(self):
        self.root.mkdir()
        with self.assertRaises(ValueError):
            smoke.roundtrip(self.root, "ae")
        self.mock_desktop_ae.assert_not_called()

    def test_return_copy_is_resynced_and_verified(self):
        result = smoke.roundtrip(self.root, "ae")
        self.assertEqual(self.calls, ["V00", "sync", "V01", "sync", "V02", "pull", "sync", "V03"])
        self.assertEqual(result["reopen"], 3)
        self.assertEqual(result["keys"], 2)
        self.assertEqual(result["text"], "editable")
        self.assertTrue(Path(result["copy"]).exists())

    def test_skipped_resync_does_not_count_as_success(self):
        self.skip_resync = True
        with self.assertRaisesRegex(RuntimeError, "resync"):
            smoke.roundtrip(self.root, "ae")

    def test_stale_layout_does_not_pass(self):
        self.stale_position = True
        with self.assertRaisesRegex(RuntimeError, "position"):
            smoke.roundtrip(self.root, "ae")

    def test_stale_resync_position_does_not_pass(self):
        self.stale_resync = dict(b=dict(x=100))
        with self.assertRaisesRegex(RuntimeError, "resync changed"):
            smoke.roundtrip(self.root, "ae")

    def test_stale_resync_text_does_not_pass(self):
        self.stale_resync = dict(text="Layout 02")
        with self.assertRaisesRegex(RuntimeError, "resync changed"):
            smoke.roundtrip(self.root, "ae")

    def test_stale_copy_does_not_pass(self):
        self.bad_text = True
        with self.assertRaisesRegex(RuntimeError, "editable text"):
            smoke.roundtrip(self.root, "ae")

    def test_no_mutations_on_failed_reopen(self):
        self.mock_run.side_effect = lambda *a, **k: dict(status="fail", revision="V01")
        with self.assertRaisesRegex(RuntimeError, "reopen"):
            smoke.roundtrip(self.root, "ae")
        self.assertEqual(self.calls, ["V00"])


if __name__ == "__main__":
    unittest.main()
