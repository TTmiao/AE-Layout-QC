"""Regression fixtures for free canvas export and type handoff."""
from io import BytesIO
from pathlib import Path
import json
import shutil
import subprocess
import tempfile
from unittest.mock import patch
import unittest

from PIL import Image

import pen_capture
import pen_scene
import pen_shortcut


class Compatibility(unittest.TestCase):
    def test_stroke_bounds(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.png"
            im = Image.new("RGBA", (33, 25), "navy")
            im.putpixel((16, 12), (255, 255, 255, 255))
            im.save(path)
            bounds = dict(width=32, height=24)
            line = dict(stroke="#123", strokeWidth=1)
            read = pen_capture.reference_png
            self.assertEqual(read(path, dict(width=33, height=25)), path.read_bytes())
            for wrong in ({}, dict(line, strokeWidth=2), dict(line, strokeAlignment="inner"),
                          dict(line, effect={"type": "shadow"}), dict(line, strokeWidth=0)):
                with self.assertRaises(ValueError):
                    read(path, bounds, wrong)
            with self.assertRaises(ValueError):
                read(path, dict(width=32, height=25), line)
            fixed = Image.open(BytesIO(read(path, bounds, line)))
            self.assertEqual(fixed.size, (32, 24))
            self.assertEqual(fixed.getpixel((15, 11)), fixed.getpixel((16, 12)))
            self.assertGreater(fixed.getpixel((15, 11))[0], 0)
            im.save(path)
            with self.assertRaises(ValueError):
                read(path, dict(width=32.5, height=24), line)

    def test_variable_weight(self):
        self.assertEqual(pen_scene.face("Example", "550")["style"], "Medium")
        self.assertEqual(pen_scene.face("Example", 551)["style"], "SemiBold")
        self.assertEqual(pen_scene.face("Example", "bold")["style"], "Bold")
        self.assertEqual(pen_scene.face("Example", 1000)["style"], "Black")
        for w in (0, True, -1, "wide", 1001):
            with self.assertRaises(ValueError):
                pen_scene.face("Example", w)

    def test_large_and_odd_strokes(self):
        root = dict(stroke="#abc", strokeWidth=1, bounds=dict(width=28, height=20))
        self.assertEqual(pen_capture.reference_scale(root), 2)
        large = dict(root, bounds=dict(width=3000, height=3000))
        self.assertEqual(pen_capture.reference_scale(large), 1)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "edge.png"
            img = Image.new("RGBA", (58, 42), "red")
            img.paste("black", (1, 1, 57, 41))
            img.paste("white", (1, 1, 3, 3))
            img.save(path)
            raw = pen_capture.reference_png(path, root["bounds"], root, scale=2)
            fixed = Image.open(BytesIO(raw))
            self.assertEqual(fixed.size, (28, 20))
            self.assertEqual(fixed.getpixel((0, 0)), (255, 255, 255, 255))
            self.assertEqual(fixed.getpixel((27, 19)), (0, 0, 0, 255))

    def test_confirmed_mapping_only(self):
        original = pen_scene.face("Sample", "550")
        other = pen_scene.face("Sample", 700)
        scene = {"nodes": [dict(kind="text", face=f) for f in (original, other)]}
        key = pen_scene.font_key(original)
        pen_scene.apply_fonts(scene, pen_scene.font_choices(key + "=inter"))
        self.assertEqual(scene["nodes"][0]["face"]["post"], "Inter-Medium")
        self.assertEqual(scene["nodes"][1]["face"], other)
        self.assertEqual(pen_scene.font_notes(scene["nodes"]), ["Sample 550 → Inter Medium"])
        for bad in ("oops=inter", key + "=bad", key + "=arial," + key + "=inter"):
            with self.assertRaises(ValueError):
                pen_scene.font_choices(bad)
        with self.assertRaises(ValueError):
            pen_scene.apply_fonts(scene, {key: "arial"})

    @unittest.skipUnless(shutil.which("node"), "Node required for panel simulation")
    def test_panel_confirmation_and_dispatch(self):
        with tempfile.TemporaryDirectory() as home:
            root = Path(home).resolve()
            doc = root / "example.pen"
            label = dict(type="text", id="label", fontFamily="Sample", fontWeight="550", content="9")
            doc.write_text(json.dumps(dict(children=[dict(type="frame", id="board",
                                                          children=[label])])), encoding="utf8")
            data = pen_shortcut.panel_faces((str(doc)+"\nboard").encode("utf-16-be").hex())
            source = pen_shortcut.panel_template()
            code = (source[source.index("    function encode("):source.index("    function modal(")] +
                    source[source.index("    function chooseFonts("):source.index("    function request(")])
            js = """
const assert = require("node:assert/strict"), trim=s=>s.trim();
let accept=true, installed=["Inter-Medium"], count=0;
const app={fonts:{getFontsByPostScriptName:p=>installed.includes(p)?[{}]:[],allFonts:[]}};
function confirm(msg,cancel){assert(cancel && msg.includes("Inter-Medium"));count++;return accept;}
const helper=()=>""" + json.dumps(data) + ";\n" + code + """
const mapping=chooseFonts("a","b");
assert.match(mapping,/^[a-f0-9]{16}=inter$/);
accept=false;assert.equal(chooseFonts("a","b"),null);
installed=[];assert.throws(()=>chooseFonts("a","b"),/Sample/);
installed=["Sample-Medium"];assert.equal(chooseFonts("a","b"),"");
assert.equal(count,2);console.log(mapping);
"""
            mapping = subprocess.check_output([shutil.which("node"), "-"], input=js,
                                              encoding="utf8").strip()
            fields = ["sync", str(doc), "board", "canvas", "2"] + [""] * 10 + [mapping]
            payload = "\n".join(fields).encode("utf-16-be").hex()
            ticket = "a" * 32
            def worker(argv, rich, stamp, versions):
                self.assertIn("--font-map="+mapping, argv)
                return pen_shortcut.feedback("sync", '{"status":"pass"}', 0, rich, versions)
            with patch.object(pen_shortcut, "ticket_folder", return_value=root), \
                    patch.object(pen_shortcut, "run", side_effect=worker):
                pen_shortcut.dispatch(ticket, payload, versions=True)
            self.assertTrue((root/(ticket+".txt")).read_text("utf8").startswith("PENQC/6"))
