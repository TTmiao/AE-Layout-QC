import copy
import tempfile
import unittest
from pathlib import Path

import layout_plan as p


class Breaks(unittest.TestCase):
    def test_keep_manual_line_break(self):
        r = p.wrap("风与光\n复原实验", 9, len)
        self.assertEqual(r["lines"], ["风与光", "复原实验"])
        self.assertIsNone(p.wrap("不许分行\n保留", 3, len))

    def test_semantics_and_full_width_punctuation(self):
        for value, term in (("近地轨道试验室", "轨道试验室"), ("材料测试（春季）", "（春季）"),
                            ("今天发布，明日开幕", "发布，")):
            result = p.wrap(value, 5, len, [term])
            self.assertEqual("".join(result["lines"]), value)
            self.assertTrue(any(term in line for line in result["lines"]))
            self.assertFalse(any(line[0] in p.CLOSE for line in result["lines"]))
        self.assertIsNone(p.wrap("甲乙，丙", 2, len, ["甲乙"]))

    def test_measured_string_and_punctuation_advice(self):
        self.assertEqual(p.wrap("AV", 1.8, lambda s: len(s)-.25 if s=="AV" else len(s))["lines"], ["AV"])
        self.assertIn("punctuation", p.wrap("他说：“看。”", 20, len)["advice"])
        self.assertNotIn("punctuation", p.wrap("看……", 10, len)["advice"])

    def test_units_ids_and_unicode_clusters(self):
        for sample, keep in (("运行速度120 km/h以上", "120 km/h"), ("支持AX-26.7频段", "AX-26.7"),
                             ("最高功率32.5千瓦", "32.5千瓦"), ("组员👩‍🔬展示", "👩‍🔬"),
                             ("类型e\u0301系统", "e\u0301")):
            r = p.wrap(sample, max(3, len(keep)), len)
            self.assertTrue(any(keep in line for line in r["lines"]), sample)
            self.assertEqual("".join(r["lines"]), sample)
        self.assertIsNone(p.wrap("AX-400", 3, len))
        self.assertEqual(p.wrap("南北东西", 5, len)["lines"], ["南北东西"])

    def test_wrong_terms_and_invalid_lines(self):
        for value in ("", "  ", "One\n\nTwo", "one "+chr(0)+" two"):
            with self.assertRaises(ValueError):
                p.wrap(value, 10, len)
        with self.assertRaisesRegex(ValueError, "phrase"):
            p.wrap("天空", 4, len, ["天文"])

    def test_quantities_and_space_after_opening_mark(self):
        for term in ("100 MΩ","30 m²","200万元","35 μm","120 km/h"):
            self.assertIsNone(p.wrap("数值"+term+"以上",len(term)-1,len))
        self.assertIsNone(p.wrap("材料（ 边界）",2,len))
        self.assertEqual(p.wrap("垂直起飞速度120 km/h",7,
                         lambda s:sum(1 if ord(c)>127 else .59 for c in s))["lines"],
                         ["垂直起飞速度","120 km/h"])


class Plan(unittest.TestCase):
    def plan(self, doc, **kw):
        return p.plan(doc, measure=lambda w, size: lambda s: len(s)*size*.91, **kw)

    def test_gives_candidates_and_keeps_original(self):
        doc = p.example()
        original = copy.deepcopy(doc)
        out = self.plan(doc)
        self.assertEqual(out["status"], "candidate")
        self.assertGreaterEqual(len(out["options"]), 2)
        self.assertEqual(doc, original)
        self.assertEqual(out["reading"][0], "Headline")
        self.assertTrue(out["unverified"])
        self.assertEqual(len(out["options"][0]["items"]), len(doc["items"]))

    def test_respect_preference_and_hierarchy(self):
        doc = p.example()
        doc.update(prefer="right")
        self.assertEqual(self.plan(doc)["options"][0]["anchor"], "right")
        doc["items"][0]["size"] = 18
        self.assertIn("hierarchy", self.plan(doc)["advice"])

    def test_no_space_and_invalid_shape(self):
        doc = p.example()
        doc["items"][0]["text"] = "A"*80
        with self.assertRaisesRegex(ValueError, "phrase"):
            self.plan(doc)
        doc["items"][0]["phrases"] = []
        self.assertEqual(self.plan(doc)["status"], "blocked")
        doc = p.example()
        doc["items"][0]["id"] = doc["items"][1]["id"]
        with self.assertRaises(ValueError):
            self.plan(doc)
        doc = p.example()
        for change in (dict(safe=[0, 0, 120, -1]), dict(size=[0, 5]), dict(focus="missing"),
                       dict(prefer="x"), dict(gap=float("nan"))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.plan(dict(doc, **change))

    def test_escape_html_and_validate_color(self):
        doc = p.example()
        doc["items"][-1]["text"] = "<script>demo</script>"
        html = p.preview(self.plan(doc))
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        with self.assertRaises(ValueError):
            self.plan(dict(doc, background="bad"))

    def test_stable_pen_ids_and_original_content(self):
        doc = p.example()
        first = self.plan(doc)
        pen = p.pen(first)
        self.assertEqual(pen["version"], "2.28")
        self.assertEqual(pen["children"][0]["layout"], "none")
        nodes = pen["children"][0]["children"]
        self.assertTrue(all(n["type"]=="text" for n in nodes))
        self.assertEqual([n["id"] for n in nodes], [x["id"] for x in doc["items"]])
        with self.assertRaises(ValueError):
            p.pen(first, 100)

    def test_output_preflight(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            old = folder/"existing.html"
            old.write_text("safe",encoding="utf8")
            with self.assertRaises(FileExistsError):
                p.save({folder/"a.json": "new", old:"changed"})
            self.assertFalse((folder/"a.json").exists())
            self.assertEqual(old.read_text("utf8"), "safe")

    def test_reserved_names_are_rejected_in_memory(self):
        for name in ("NUL.pen","con.json","AUX .pen","demo:foo.json","COM1"):
            with self.assertRaises(ValueError):
                p.local_path(Path(name))
        for board in ("NUL","com1","aux"):
            with self.assertRaises(ValueError):
                self.plan(dict(p.example(),board=board))


if __name__ == "__main__":
    unittest.main()
