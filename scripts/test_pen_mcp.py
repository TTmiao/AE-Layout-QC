"""End-to-end local scene and MCP request tests without a Pen or AE session."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pen_local
import pen_mcp
import pen_scene
import pen_sync


class OfflineTools(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.root = Path(home.name).resolve()
        self.file = self.root / "demo.pen"
        self.master = dict(type="frame", id="Chip", width=70, height=35, reusable=True, layout="none",
                           fill="$color", children=[dict(type="text", id="T", x=6, y=5, content="OK",
                            fontFamily="Arial", fontSize=16, fill="#ffffff")])
        self.board = dict(type="frame", id="Bar", width=190, height=67, padding=16, gap=18,
                          children=[dict(type="ref", id=k, ref="Chip", descendants={"T":{"content":k}})
                                    for k in ["One", "Two"]])
        self.doc = dict(version="2.28", variables={"color":{"type":"color", "value":"#345678"}},
                        children=[self.master, self.board])
        self.save()

    def save(self):
        self.file.write_text(json.dumps(self.doc), "utf8")
        self.stamp = pen_mcp._read(self.root, self.file)[4]

    def inspect(self, **kw):
        return pen_mcp._board(self.root, self.file, "Bar", **kw)

    def test_default_horizontal_and_component_text(self):
        result = self.inspect(fresh=True)
        rows = result["layers"]
        self.assertEqual([r["bounds"]["x"] for r in (rows[1], rows[3])], [16, 104])
        self.assertEqual([r["text"] for r in rows if r["kind"] == "text"], ["One", "Two"])
        self.assertEqual(len(set(r["id"] for r in rows)), 5)
        self.assertEqual(result["revision"], self.stamp)
        self.assertEqual([self.file], list(self.root.iterdir()))

    def test_read_pages(self):
        self.assertEqual(self.inspect(offset=1, limit=2)["nextOffset"], 3)
        self.assertIsNone(self.inspect(offset=3, limit=2)["nextOffset"])
        with self.assertRaises(ValueError):
            self.inspect(limit=0)

    def test_source_and_copy(self):
        before = self.file.read_bytes()
        result = pen_mcp._edit(self.root, self.file, "Bar", self.stamp, {"Bar":{"height":99}})
        self.assertEqual(self.file.read_bytes(), before)
        self.assertEqual(pen_mcp._board(self.root, result["copy"], "Bar")["height"], 99)
        self.assertNotEqual(result["revision"], self.stamp)

    def test_stale_document_or_unsafe_edit(self):
        stale = self.stamp
        self.board["padding"] = 8
        self.save()
        with self.assertRaises(ValueError):
            pen_mcp._edit(self.root, self.file, "Bar", stale, {"Bar":{"height":99}})
        for patch_data in ({"Bar":{"script":"x"}}, {"Two":{"x":13}}, {"T":{"content":"x"}}):
            with self.assertRaises(ValueError):
                pen_mcp._edit(self.root, self.file, "Bar", self.stamp, patch_data)
        self.assertEqual([self.file], list(self.root.iterdir()))

    def test_workspace_boundary(self):
        for name in (self.root / ".." / self.root.name / self.file.name, self.root.parent / "other.pen",
                     "not-absolute.pen", self.root / "app.py", self.root / "work" / "bad:stream.pen"):
            with self.assertRaises(ValueError):
                pen_mcp._path(self.root, name)
        folder = self.root / "work" / "V01" / "pen"
        folder.mkdir(parents=True)
        path = folder / "input.pen"
        path.write_bytes(self.file.read_bytes())
        with self.assertRaises(ValueError):
            pen_mcp._path(folder, path)

    def test_no_pen_calls(self):
        for event, args in (("socket.connect", ()), ("socket.getaddrinfo", ()), ("os.system", ()),
                            ("subprocess.Popen", ["Pen.exe"])):
            with self.assertRaises(PermissionError):
                pen_mcp.offline(event, args)
        with patch("pen_artwork.desktop", side_effect=AssertionError), \
             patch("pen_capture.desktop", side_effect=AssertionError):
            self.assertEqual(self.inspect()["count"], 5)
            self.board["children"][0]["type"] = "shader"
            self.file.write_text(json.dumps(self.doc), "utf8")
            with self.assertRaises(ValueError):
                self.inspect()

    def test_paint_and_opacity(self):
        self.master["fill"] = dict(type="gradient", gradientType="linear", rotation=180,
                                   colors=[dict(color="#fff", position=0), dict(color="#123", position=1)])
        self.master["effect"] = {"type":"shadow", "shadowType":"inner", "blur":5}
        self.save()
        self.assertEqual(self.inspect()["layers"][1]["art"], "inner shadow")
        self.assertEqual(pen_scene.paint(dict(type="color", color="#123", opacity=.5), "test"), "11223380")

    def test_uses_approved_font_before_layout(self):
        text = dict(self.master["children"][0], fontFamily="MissingTestFace", content="iiiiii")
        self.board["children"] = [text, dict(type="rectangle", id="box", width=5, height=5, fill="#fff")]
        self.save()
        choice = {pen_scene.font_key(pen_scene.face("MissingTestFace",400)):"arial"}
        raw = self.file.read_bytes()
        def emulate_font(family, weight, pixels):
            class Font:
                def getlength(self, value):
                    return len(value) * .25 * pixels
            return Font() if family == "Arial" else None
        with patch("pen_offline_layout._font", side_effect=emulate_font):
            data = pen_local.plan(self.file, raw, self.doc, ["Bar"], {}, choice)["Bar"][0]
        text_row, box = data["resolved"][1:]
        self.assertEqual(text_row["fontFamily"], "MissingTestFace")
        self.assertEqual(box["bounds"]["x"], 16 + 24 + 18)

    def test_information_board_stays_local(self):
        self.board["children"] = [dict(type="rectangle", id="a", width=20, height=8, fill="#ffffff")]
        self.save()
        with patch("pen_capture.desktop", side_effect=AssertionError):
            layout = pen_sync.template_local(self.file, "V01", "Bar", self.doc, self.file.read_bytes(), {})
        data = json.loads(layout.read_bytes())
        self.assertEqual(data["nodes"][1]["bounds"]["x"], 16)
        self.assertTrue(data["localDirect"])

    def test_no_stale_mapping_on_invalid_request(self):
        self.board["children"] = [dict(type="ref", id="Broken", ref="absent")]
        self.save()
        with self.assertRaises(ValueError):
            self.inspect(fresh=True)
