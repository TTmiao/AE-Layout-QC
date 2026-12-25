"""The library is local. Use short invented examples, never tutorial transcripts."""
import json
from pathlib import Path
import tempfile
import unittest

import layout_knowledge as k


class Learning(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = Path(d.name).resolve()

    def test_formats_and_multiline(self):
        blocks = "1\n00:00:01,240 --> 00:00:03,000\n第一行\n行距\n"
        for value in (blocks, "WEBVTT\n\n"+blocks.replace(",", ".")):
            self.assertEqual(k.cues(value), [(1.24, 3., "第一行 行距")])
        for body in ({"body": [{"from": 1, "to": 2, "content": "A"}]},
                     {"segments": [{"start": 1, "end": 2, "text": "A"}]}):
            self.assertEqual(k.cues(json.dumps(body)), [(1., 2., "A")])

    def test_untrusted_and_invalid_times(self):
        for x in ("", "no captions", "00:90:00.000 --> 00:90:01.000\nX",
                  '{"body":[{"from":2,"to":1,"content":"bad"}]}',
                  '{"body":[{"from":0,"to":NaN,"content":"bad"}]}'):
            with self.subTest(x=x), self.assertRaises(ValueError):
                k.cues(x)

    def test_duplicate_and_budget(self):
        rows = [(0, 1, "先看图像，视觉落点"), (1, 3, "先看图像，视觉落点"),
                (3, 5, "再看文字的阅读顺序"), (37, 40, "行距")]
        out = k.select(rows, 1)
        self.assertEqual(len(out), 1)
        self.assertIn("reading", out[0]["topics"])
        self.assertEqual(out[0]["excerpt"].count("先看"), 1)
        self.assertLessEqual(out[0]["end"]-out[0]["start"], 24)
        self.assertEqual(k.select([(0, 1, "结束")], 2), [])

    def test_tag_search_and_role(self):
        results = k.find("标点挤压", 2)
        self.assertEqual(results[0]["id"], "punctuation")
        self.assertIn("exception", results[0])
        self.assertEqual(k.find("reading", 1)[0]["id"], "reading")
        self.assertEqual(k.find("unsupported-word", 2), [])
        self.assertTrue(all(k.find(r["id"], 1)[0]["id"] == r["id"] for r in k.RULES))
        self.assertGreaterEqual(len(k.RULES), 11)

    def test_typography_advice(self):
        for query, topic in (("中英混排，基线偏低", "mixed"),
                             ("句号影响光学居中", "optical"),
                             ("版面灰度", "density"), ("降部裁切", "density"),
                             ("行尾台阶", "wrap"), ("字体回退", "mixed"),
                             ("标点挤压", "punctuation")):
            with self.subTest(query=query):
                first = k.find(query, 1)[0]
                self.assertEqual(first["id"], topic)
                self.assertEqual(first["mode"], "advice")
                self.assertTrue(first["exception"] and first["check"])
        self.assertEqual(k.find("参数表已确认", 3), [])
        self.assertIn("动态", k.find("optical", 1)[0]["exception"])

    def test_review_a_short_example_even_without_dense_keywords(self):
        rows = [(0, 1, "标题大小"), (40, 42, "挤进"), (81, 83, "这一版")]
        self.assertEqual(k.select(rows, 1, topic="punctuation")[0]["start"], 38)
        window = k.select(rows, 1, at=82)[0]
        self.assertIn(82, window["samples"])
        self.assertEqual(window["excerpt"], "这一版")
        for t in (-1, 84, float("nan")):
            with self.assertRaises(ValueError):
                k.select(rows, 1, at=t)

    def test_confirmed_case_only_and_never_execute(self):
        draft = dict(id="title-case-1", topic="hierarchy", source="Synthetic sample",
                     start=1, end=3, when="标题和图注同样突出", action="降低图注字重",
                     exception="同级标题", check="请读者指出主标题", verified=True)
        file = self.path/"case.json"
        file.write_text(json.dumps(draft), encoding="utf8")
        collection = self.path/"library"
        k.add_case(file, collection)
        case = k.find("hierarchy", 1, collection)[0]["cases"][0]
        self.assertEqual(case["id"], draft["id"])
        with self.assertRaises(FileExistsError):
            k.add_case(file, collection)
        for change in (dict(verified=False),dict(id="../bad"),dict(id="CON"),
                       dict(topic="unknown"),dict(action=""),dict(command="unsafe")):
            file.write_text(json.dumps(dict(draft, **change)), encoding="utf8")
            with self.subTest(change=change), self.assertRaises(ValueError):
                k.add_case(file, collection)
        self.assertEqual(len(list(collection.iterdir())), 1)

    def test_plate_deduplication(self):
        from PIL import Image
        images = [Image.new("RGB", (48, 32), c) for c in ("navy", "navy", "white")]
        kept = k.unique_frames(enumerate(images))
        self.assertEqual([x for x, _ in kept], [0, 2])

    def test_source_and_manifest_are_bounded(self):
        source = self.path/"demo.vtt"
        source.write_text("WEBVTT\n\n00:01.000 --> 00:02.000\n行距和字距\n", encoding="utf8")
        report = k.extract(source, 2)
        self.assertEqual(report["captions"], 1)
        self.assertEqual(report["windows"][0]["topics"][0], "spacing")
        self.assertNotIn(str(self.path), json.dumps(report))
        self.assertIn("sha256", report)
        with self.assertRaises(ValueError):
            k.extract(source, 0)

    def test_excerpt_keeps_the_actual_trigger(self):
        excerpt = k.select([(0, 1, "前"*210), (1, 2, "换行"), (2, 3, "后"*200)], 1)[0]["excerpt"]
        self.assertIn("换行", excerpt)
        self.assertEqual(len(excerpt), 180)

    def test_report_conflict_stops_before_indexing(self):
        from unittest.mock import patch
        report = self.path/"report.json"
        report.write_text("kept", encoding="utf8")
        with patch.object(k, "add_case") as index, self.assertRaises(FileExistsError):
            k.main(["--out", str(report), "index", "in.json", "--library", str(self.path/"lib")])
        index.assert_not_called()
        self.assertEqual(report.read_text("utf8"), "kept")


if __name__ == "__main__":
    unittest.main()
