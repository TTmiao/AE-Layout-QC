"""Small in-memory ledgers and isolated synthetic design projects. No desktop needed."""
import hashlib
from copy import deepcopy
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
        self.book.record_preview(key, "movie", guard)
        self.book.decide(key, action, note, guard, context="movie")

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
        self.assertRaises(ValueError, self.book.decide, "cut2", "approve", "", "forged", context="movie")

    def test_legacy_has_no_implicit_approval(self):
        book = RevisionBook(None, {"a": None, "b": "a"}, "b")
        self.assertIsNone(book.confirmed)
        self.assertEqual(book.versions["a"]["status"], "legacy")
        self.assertRaises(ValueError, RevisionBook, book.data, {"a": None}, "a")

    def test_only_reviewable_tips_count_across_branches(self):
        self.book.add("alt", "cut1", fork="方案乙")
        self.assertFalse(self.book.can_review("alt"))
        self.book.add("cut2", "alt")
        self.assertEqual(self.book.pending_count(), 2)
        self.decision("cut1", "approve")
        self.assertEqual(self.book.current, "cut2")
        self.assertEqual(self.book.pending_count(), 1)
        self.decision("cut2", "reject", "需要复核")
        self.assertEqual(self.book.pending_count(), 0)
        self.assertEqual(self.book.confirmed, "cut1")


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
        preview = self.action("review")
        self.assertTrue(preview["reviewBlocked"])
        self.assertIn("请同步新版本", preview["message"])
        self.assertNotIn("提交审核决定", Path(preview["report"]).read_text("utf8"))
        self.assertRaisesRegex(ValueError, "另存修改", self.action, "reject", note="继续调整")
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

    def test_status_counts_only_actionable_rows_and_marks_diverged_history(self):
        book = self.modern()
        for rev, parent in (("V02","V01"), ("V03","V01"), ("V04","V03"), ("V05","V04")):
            book.add(rev, parent, fork="备用" if rev=="V04" else None)
            self.state["history"][rev] = dict(previous=parent)
        self.state["current"] = "V05"
        self.record("layout.json").with_name("V05_layout.json").write_bytes(self.record("layout.json").read_bytes())
        self.save()
        original = self.state_path.read_bytes()
        response = canvas.run("status", self.file)
        rows = {r["revision"]: r for r in response["history"]}
        self.assertEqual(response["versionState"], dict(branch="备用", current="V05", confirmed=None, pending=2))
        self.assertEqual([k for k,r in rows.items() if r["canReview"]], ["V05","V03"])
        self.assertEqual(rows["V01"]["status"], "已有新版")
        self.assertEqual(rows["V01"]["latest"], "V03")
        self.assertEqual(rows["V02"]["status"], "非当前末版")
        self.assertEqual(rows["V04"]["status"], "起始副本")
        self.assertEqual(original, self.state_path.read_bytes())
        self.assertEqual(book.versions["V01"]["status"], "pending")
        self.assertRaises(ValueError, book.decide, "V01", "approve", "", "old", context=BOARD)
        book.archive("V03")
        self.save()
        result = canvas.run("status", self.file)
        self.assertEqual(result["versionState"]["pending"], 1)
        self.assertTrue(all(row["status"] == "已归档" for row in result["history"] if row["archived"]))

    def test_no_phantom_moves_or_per_revision_art_changes(self):
        a = dict(id="a", art=dict(checksum="art", url="work/V01/a.png"))
        b = dict(a, art=dict(checksum="art", url="work/V02/a.png"))
        rows = adapter.change_rows(dict(nodes=[a]), dict(nodes=[dict(id="new"), b]))
        self.assertEqual([row["id"] for row in rows], ["new"])
        b["motion"] = {"position": [20, 30]}
        self.assertIn("动效", adapter.change_rows(dict(nodes=[a]), dict(nodes=[b]))[0]["fields"])

    def test_native_evidence_with_identical_stills_keeps_curve_expression_and_effect_edits(self):
        keys = [[0, 5, "in", "out", [33]], [0.6, 9, "in", "out", [20]]]
        layer = dict(id=19, role="user", name="标志", range=[0,0,8,100],
                     transform=[dict(type="ADBE Position", name="位置", timing=["", keys])],
                     effects=[dict(name="滑块", type="fx", parts=[dict(name="数值", timing=["", 17])])])
        a = dict(nodes=[], revision="V01", review=dict(schema=1,layers=[layer],unreadable=[]))
        b = deepcopy(a)
        b["revision"] = "V02"
        changed = b["review"]["layers"][0]
        changed["transform"][0]["timing"][1][0][4] = [78]
        rows = adapter.change_rows(a, b)
        self.assertEqual(len(rows), 1)
        self.assertIn("缓动", rows[0]["fields"])
        self.assertIn("位置", rows[0]["fields"])
        changed["transform"][0]["expression"] = [True, "private-expression()"]
        changed["effects"][0]["parts"][0]["timing"][1] = 47
        changed["range"][2] = 7
        fields = adapter.change_rows(a, b)[0]["fields"]
        for word in ("表达式", "时段", "效果", "滑块", "17 → 47"):
            self.assertIn(word, fields)
        self.assertNotIn("private-expression", fields)
        self.assertFalse(adapter.change_rows(a, deepcopy(a)))

    def test_missing_native_evidence_does_not_invent_additions(self):
        old = dict(revision="V01", nodes=[])
        new = dict(revision="V02", nodes=[], review=dict(
            schema=1, layers=[dict(id=5, name="新增", role="user")], unreadable=["纹理 / 专有属性"]))
        self.assertEqual(adapter.change_rows(old, new), [])
        coverage = adapter.coverage(old, new)
        self.assertIn("V01", coverage["missing"])
        self.assertIn("纹理", coverage["unreadable"])
        self.assertTrue(coverage["manual"])

    def test_insert_remove_reorder_and_master_switch_of_effect_stack(self):
        blur = dict(name="高斯模糊", type="blur")
        hue = dict(name="色相", type="hue")
        a = dict(nodes=[], revision="V01", review=dict(layers=[
            dict(id=9, role="user", name="样例", effectsActive=True, effects=[blur, hue])]))
        b = deepcopy(a)
        layer = b["review"]["layers"][0]
        layer["effects"] = [hue]
        self.assertEqual(adapter.change_rows(a, b)[0]["fields"], "效果 / 高斯模糊 移除")
        self.assertEqual(adapter.change_rows(b, a)[0]["fields"], "效果 / 高斯模糊 新增")
        layer["effects"] = [hue, blur]
        self.assertIn("顺序变化", adapter.change_rows(a, b)[0]["fields"])
        layer["effects"] = [blur, hue]
        layer["effectsActive"] = False
        self.assertIn("整层效果", adapter.change_rows(a, b)[0]["fields"])
        del layer["effectsActive"]
        self.assertEqual(adapter.change_rows(a, b), [])
        layer["effects"] = [blur, blur, hue]
        self.assertNotIn("色相", adapter.change_rows(a, b)[0]["fields"])

    def test_effect_on_existing_managed_layer_is_not_a_new_layer(self):
        old = dict(nodes=[], revision="V01", review=dict(schema=1, layers=[], unreadable=[]))
        new = deepcopy(old)
        new["review"]["layers"].append(dict(id=44, name="标志", node="penNode", role="node",
                                             effects=[dict(name="亮度",type="brightness")]))
        row, = adapter.change_rows(old, new)
        self.assertEqual(row["kind"], "修改")
        self.assertIn("效果", row["fields"])
        self.assertIn("亮度", row["fields"])
        self.assertEqual(adapter.change_rows(new, old)[0]["kind"], "修改")


if __name__ == "__main__":
    unittest.main()
