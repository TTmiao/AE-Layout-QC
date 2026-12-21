"""Small in-memory ledgers and isolated synthetic design projects. No desktop needed."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

import pen_canvas as canvas
import pen_versions as adapter
from pen_smoke import fixture, BOARD
from revision_book import RevisionBook


class PortableHistory(unittest.TestCase):
    def setUp(self):
        self.book = RevisionBook(None, {}, None)
        self.book.add("cut1", None, title="第一版")

    def decision(self, key, action, note=""):
        guard = self.book.guard(key, "movie")
        self.book.data.setdefault("previews", {})[key] = guard
        self.book.decide(key, action, note, guard)

    def test_decision_never_moves_cursor(self):
        self.book.add("trial", "cut1", fork="试剪")
        self.decision("cut1", "approve")
        self.assertEqual(self.book.current, "trial")
        self.book.add("cut2", "trial")
        self.assertEqual(self.book.baseline("cut2"), "cut1")
        self.decision("cut2", "reject", "恢复原结尾")
        self.assertEqual(self.book.confirmed, "cut1")
        self.assertEqual(self.book.data["events"][-1]["note"], "恢复原结尾")
        self.assertRaises(ValueError, self.book.annotate, "cut2", "覆盖", "")
        self.assertRaises(ValueError, self.decision, "cut2", "approve")

    def test_archive_and_fork(self):
        self.book.add("try", "cut1", fork="A")
        self.assertRaises(ValueError, self.book.archive, "try")
        self.book.current = "cut1"
        self.book.archive("try")
        self.assertRaises(ValueError, self.book.add, "bad", "try")
        self.assertRaises(ValueError, self.book.add, "bad", "try", fork=" a ")
        self.book.add("alt", "try", fork="B")
        self.assertFalse(self.book.branch("alt")["archived"])
        self.assertTrue(self.book.branch("try")["archived"])

    def test_stale_guards_and_required_reason(self):
        old = self.book.guard("cut1", "movie")
        self.book.annotate("cut1", "缩短开场", "人工")
        self.assertRaises(ValueError, self.book.check, "cut1", "movie", old)
        self.assertRaises(ValueError, self.decision, "cut1", "reject", "  ")
        self.book.add("cut2", "cut1")
        self.assertRaises(ValueError, self.decision, "cut1", "approve")
        self.assertRaises(ValueError, self.book.decide, "cut2", "approve", "", "forged")

    def test_legacy_has_no_implicit_approval(self):
        book = RevisionBook(None, {"a": None, "b": "a"}, "b")
        self.assertIsNone(book.confirmed)
        self.assertEqual(book.versions["a"]["status"], "legacy")
        self.assertRaises(ValueError, RevisionBook, book.data, {"a": None}, "a")


class LocalHistory(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.rev = "V01"
        self.file = self.root / "board.pen"
        self.file.write_text(json.dumps(fixture()), encoding="utf-8")
        self.work = self.root / "work" / self.rev / "pen"
        self.work.mkdir(parents=True)
        (self.root / "核验").mkdir()
        self.source = self.work / "input.pen"
        self.source.write_bytes(self.file.read_bytes())
        self.state = dict(board=BOARD, current=self.rev, history={"V01": dict(previous=None)})
        self.state_path = self.root / "核验" / ("canvas-" + canvas.digest(BOARD)[:20] + ".json")
        self.scene = dict(board=BOARD, source=adapter.checksum(self.source), revision=self.rev,
                          nodes=[], previous=None, width=60, height=48)
        self.project = adapter.project_path(self.root, self.rev)
        self.project.write_bytes(b"synthetic")
        self.proof = dict(board=4, source=self.scene["source"], revision=self.rev, users=[],
                          usersBefore=[], layers=[], before=[])
        for kind in ("AE", "reopen", "Pen"):
            Image.new("RGB", (60, 48)).save(self.record(kind + ".png"))
        for kind in ("AE", "reopen"):
            self.record(kind + ".json").write_text(json.dumps(self.proof))
        self.record("scene.json").write_text(json.dumps(self.scene))
        self.record("layout.json").write_text(json.dumps(dict(self.scene, assets={})))
        self.save()

    def save(self):
        self.state_path.write_text(json.dumps(self.state), encoding="utf-8")

    def record(self, name):
        return adapter.record(self.root, self.rev, name)

    def modern(self):
        book = RevisionBook(None, {}, None)
        adapter.add_version(book, self.root, self.file, self.scene, None, None)
        self.state["workflow"] = book.data
        self.save()
        return book

    def status(self):
        return canvas.run("status", self.file)["history"][0]

    def action(self, name, **kwargs):
        return canvas.run(name, self.file, target=self.rev, guard=self.status()["token"], **kwargs)

    def test_legacy_read_only_status_and_upgrade(self):
        old = self.state_path.read_bytes()
        self.assertEqual(self.status()["status"], "历史版本")
        self.assertEqual(old, self.state_path.read_bytes())
        self.action("review")
        self.assertTrue(Path(self.status()["thumbnail"]).is_file())
        self.assertFalse(self.status()["confirmed"])

    def test_persistent_review_and_stale_receipt(self):
        self.modern()
        self.assertRaises(ValueError, self.action, "approve")
        preview = self.action("review")
        self.assertTrue(Path(preview["report"]).is_file())
        self.action("annotate", title="更换主标题", author="人工")
        self.assertRaises(ValueError, self.action, "approve")
        self.action("review")
        self.action("approve", note="可用")
        self.assertTrue(self.status()["confirmed"])
        self.assertEqual(self.status()["note"], "可用")

    def test_animation_edit_cannot_be_signed_as_original(self):
        book = self.modern()
        self.action("review")
        self.project.write_bytes(b"manual edits")
        self.assertRaisesRegex(ValueError, "另存修改", self.action, "approve")
        adapter.validate_snapshot(self.root, self.rev, book)
        self.assertTrue(adapter.modified(self.root, self.rev, book))
        self.assertEqual(adapter.frozen(self.root, self.rev).read_bytes(), b"synthetic")

    def test_changed_evidence_is_not_approved(self):
        self.modern()
        self.action("review")
        self.source.write_bytes(b"changed")
        self.assertRaisesRegex(ValueError, "核验文件", self.action, "approve")
        self.assertFalse(self.status()["confirmed"])

    def test_independent_fork_media_and_tamper_detection(self):
        art = self.work / "hero.png"
        Image.new("RGB", (8, 8), "orange").save(art)
        image = art.read_bytes()
        self.source.write_text(json.dumps({"url": "hero.png"}))
        self.scene["source"] = adapter.checksum(self.source)
        data = dict(self.scene, assets={"hero.png": hashlib.sha256(image).hexdigest()})
        self.record("layout.json").write_text(json.dumps(data))
        (self.root / "hero.png").write_bytes(b"replaced")
        new = adapter.fork_file(self.root, self.rev, BOARD, self.scene)
        self.assertNotEqual(new, self.file)
        copy = self.root / canvas.load(new)["url"]
        self.assertEqual(copy.read_bytes(), image)
        copy.write_bytes(b"fork edit")
        self.assertEqual(art.read_bytes(), image)
        art.write_bytes(b"tampered")
        self.assertRaises(ValueError, adapter.fork_file, self.root, self.rev, BOARD, self.scene)

    def test_wrong_branch_and_traversal(self):
        book = self.modern()
        book.add("V02", self.rev, fork="A", file="branch.pen")
        self.assertRaises(ValueError, adapter.check_source, book, "V02", self.file, None)
        self.assertRaises(ValueError, adapter.check_source, book, "V01", self.root / "branch.pen", None)
        for path in ("../outside.pen", "x.jsx", "other:stream.pen"):
            self.assertRaises(ValueError, adapter.stored_file, self.root, path)

    def test_no_phantom_moves_or_per_revision_art_changes(self):
        a = dict(id="a", art=dict(checksum="art", url="work/V01/a.png"))
        b = dict(a, art=dict(checksum="art", url="work/V02/a.png"))
        rows = adapter.change_rows(dict(nodes=[a]), dict(nodes=[dict(id="new"), b]))
        self.assertEqual([row["id"] for row in rows], ["new"])
        b["motion"] = {"position": [20, 30]}
        self.assertIn("动效", adapter.change_rows(dict(nodes=[a]), dict(nodes=[b]))[0]["fields"])


if __name__ == "__main__":
    unittest.main()
