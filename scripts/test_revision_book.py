"""Independent editor contract. No Pen, Pillow, AE, file storage or editor globals."""
import unittest

from revision_demo import Poster, example


class PosterContract(unittest.TestCase):
    def setUp(self):
        self.p = Poster(dict(document="annual", pages={}, current=None))
        self.p.add("one", None, title="初版")
        self.p.add("fork", "one", fork="英文")
        self.p.add("two", "fork", title="Hello")

    def test_example_roundtrip(self):
        result = example()
        self.assertEqual(result["summary"], dict(current="blue", branch="蓝色",
                                                confirmed="draft", pending=0))
        self.assertEqual(result["comparison"]["changes"], {"color": ["白", "蓝"]})
        self.assertEqual(result["comparison"]["baseline"], "draft")
        self.assertEqual([e["action"] for e in result["decisions"]], ["approve", "reject"])
        self.assertEqual(result["decisions"][1]["note"], "保留白色背景")

    def test_stale_after_annotation_and_another_document(self):
        preview = self.p.compare("one")
        renamed = self.p.snapshot()
        renamed["document"] = "another"
        with self.assertRaises(ValueError):
            Poster(renamed).decide(preview, "approve")
        self.p.book.annotate("one", "修订版", "工具")
        with self.assertRaises(ValueError):
            self.p.decide(preview, "approve")
        self.assertIsNone(self.p.book.confirmed)

    def test_editor_input_and_fields_are_isolated(self):
        state = self.p.snapshot()
        edit = Poster(state)
        edit.fields("two")["title"] = "tampered"
        edit.add("three", "two", title="Hello again")
        self.assertEqual(state, self.p.snapshot())
        self.assertEqual(edit.fields("two")["title"], "Hello")
        with self.assertRaises(ValueError):
            edit.add("invalid", "two", unknown=None)
        self.assertNotIn("invalid", edit.book.versions)

    def test_changed_source_cannot_seed_a_fork_or_successor(self):
        self.p.decide(self.p.compare("one"), "approve")
        self.p.pages["one"]["fields"]["title"] = "unexpected"
        state = self.p.snapshot()
        for branch in (None, "新方案"):
            with self.assertRaisesRegex(ValueError, "快照"):
                self.p.add("copy", "one", fork=branch)
            self.assertEqual(state, self.p.snapshot())

    def test_blocked_preview_revokes_permission(self):
        view = self.p.compare("two")
        book = self.p.book
        self.assertFalse(book.record_preview("two", "annual", view["token"], blocked=True))
        with self.assertRaises(ValueError):
            self.p.decide(view, "approve")
        self.assertFalse(self.p.compare("fork")["canReview"])
        self.assertEqual(book.summary()["pending"], 2)

    def test_changed_evidence_or_missing_reason(self):
        preview = self.p.compare("two")
        with self.assertRaises(ValueError):
            self.p.decide(preview, "reject", "   ")
        state = self.p.snapshot()
        for key in ("two", "fork"):
            with self.subTest(key=key):
                bad = Poster(self.p.snapshot())
                bad.pages[key]["fields"]["title"] = "变更"
                with self.assertRaises(ValueError):
                    bad.decide(preview, "approve")
        self.assertEqual(self.p.snapshot(), state)

    def test_other_preview_does_not_void_decision_or_move_editor(self):
        one = self.p.compare("one")
        two = self.p.compare("two")
        self.p.decide(one, "approve")
        self.assertEqual(self.p.book.current, "two")
        self.assertEqual(self.p.book.confirmed, "one")
        with self.assertRaises(ValueError):
            self.p.decide(two, "approve")
        self.assertFalse(self.p.book.can_archive("one"))
        self.p.add("three", "two", title="Hi")
        self.assertFalse(self.p.compare("two")["canReview"])
        self.assertEqual(self.p.book.pending_count(), 1)


if __name__ == "__main__":
    unittest.main()
