"""Regression tests for board-local glass, protected artwork and copy-only output."""

import contextlib
import io
import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image

import pen_glass as glass
from pen_materials import effects
from pen_scene import compile_scene


def plate(key, x):
    return dict(type="rectangle", id=key, x=x, y=1, width=6, height=6, fill="#141414", cornerRadius=2)


def artwork():
    group = dict(type="group", id="stack", x=1, y=1, width=16, height=8,
                 children=[plate("west", 1), plate("east", 9),
                           dict(type="text", id="label", content="ABC", fill="#fff", x=2, y=1,
                                width=4, height=5, fontSize=4, fontFamily="Arial")])
    board = dict(type="frame", id="panel", layout="none", width=18, height=10, x=850, y=-240,
                 children=[dict(plate("brand", 4), fill="#00AAFF"), group])
    other = dict(type="frame", id="other", layout="none", width=18, height=10,
                 children=[plate("west", 9)])
    return dict(version="2.28", children=[dict(type="page", id="page", children=[other, board])])


class Glass(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source, self.out = self.root / "panel.pen", self.root / "copy.pen"
        self.back = self.root / "background.png"
        self.doc = artwork()
        self.board = self.doc["children"][0]["children"][1]
        self.stack = self.board["children"][1]
        self.west, self.east, self.label = self.stack["children"]
        self.save()
        im = Image.new("RGBA", (18, 10), (0, 0, 0, 0))
        im.paste((15, 58, 105, 255), (2, 2, 8, 8))
        im.paste((145, 50, 15, 255), (10, 2, 16, 8))
        im.save(self.back)

    def save(self):
        self.source.write_text(json.dumps(self.doc), encoding="utf-8")

    def run_plan(self, ids=("west",), frames=None, **kwargs):
        return glass.plan(self.source, "panel", list(ids), [self.back] if frames is None else frames, **kwargs)

    def test_preview_board_coordinates_and_disjoint_colours(self):
        old = self.source.read_bytes()
        plan = self.run_plan(["west", "east"])
        self.assertEqual(plan["status"], "preview")
        self.assertEqual({self.source, self.back}, set(self.root.iterdir()))
        self.assertEqual(self.source.read_bytes(), old)
        a, b = plan["plates"]
        self.assertEqual(a["bounds"], (2, 2, 8, 8))
        self.assertEqual(a["samples"][0]["mean"], [15, 58, 105])
        self.assertEqual(b["samples"][0]["mean"], [145, 50, 15])
        self.assertGreater(int(a["fill"][5:7], 16), int(a["fill"][1:3], 16))
        self.assertGreater(int(b["fill"][1:3], 16), int(b["fill"][5:7], 16))
        self.assertIn("opaque-original-fill", a["warnings"])

    def test_sibling_copy_native_effects_and_unchanged_art(self):
        original = self.source.read_bytes()
        row = self.run_plan(out=self.out)["plates"][0]
        self.assertEqual(original, self.source.read_bytes())
        actual = json.loads(self.out.read_text(encoding="utf-8"))
        candidate = actual["children"][0]["children"][1]["children"][1]["children"][0]
        self.assertEqual(candidate["fill"], row["fill"])
        self.assertEqual(effects(candidate)["background_blur"], row["controls"]["blur"])
        self.assertIn("shadow", effects(candidate))
        scene = compile_scene(dict(board="panel", revision="V01", source="example", assets={}, nodes=[
            dict(id="panel", type="frame", parent=None, bounds=dict(x=0, y=0, width=18, height=10)),
            dict(candidate, parent="panel", bounds=dict(x=2, y=2, width=6, height=6))]))
        self.assertEqual(scene["nodes"][1]["fx"]["background_blur"], 23)
        self.assertEqual(scene["nodes"][1]["kind"], "rectangle")
        self.west.update({k: candidate[k] for k in ("fill", "stroke", "strokeWidth", "strokeAlignment", "effect")})
        self.assertEqual(actual, self.doc)

    def test_same_result_when_reapplied(self):
        self.run_plan(out=self.out)
        again = self.root / "second.pen"
        glass.plan(self.out, "panel", ["west"], [self.back], out=again)
        self.assertEqual(self.out.read_bytes(), again.read_bytes())

    def test_adaptive_brightest_frame_and_custom_transmission(self):
        white = self.root / "white.png"
        Image.new("RGB", (18, 10), "white").save(white)
        normal = self.run_plan()["plates"][0]
        mixed = self.run_plan(frames=[white, self.back])["plates"][0]
        reverse = self.run_plan(frames=[self.back, white])["plates"][0]
        self.assertLess(mixed["controls"]["transmission"], normal["controls"]["transmission"])
        self.assertEqual(mixed["fill"], reverse["fill"])
        self.assertGreaterEqual(mixed["whiteContrastEstimate"], 4.5)
        self.assertIn("reduced-transmission-for-white-type", mixed["warnings"])
        override = self.run_plan(frames=[white, self.back], transmission=84)["plates"][0]
        self.assertEqual(override["controls"]["transmission"], 84)
        self.assertIn("review-white-type", override["warnings"])

    def test_black_stays_dark_with_diagnostic(self):
        Image.new("RGB", (18, 10), "black").save(self.back)
        report = self.run_plan()["plates"][0]
        self.assertIn("near-black-backdrop", report["warnings"])
        self.assertEqual(report["samples"][0]["luma"], [0, 0])

    def test_mostly_dark_backdrop_with_bright_speck(self):
        im = Image.new("RGB", (18, 10), "black")
        im.putpixel((3, 4), (255, 255, 255))
        im.save(self.back)
        result = self.run_plan()["plates"][0]
        self.assertIn("near-black-backdrop", result["warnings"])
        self.assertAlmostEqual(result["samples"][0]["darkFraction"], 35 / 36, places=6)
        self.assertGreaterEqual(result["whiteContrastEstimate"], 4.5)

    def test_reject_invalid_border_on_second_target_without_partial_file(self):
        for bad in (dict(strokeWidth=6), dict(strokeAlignment="right"),
                    dict(strokeDashPattern=[1, 1]), dict(strokeDash=[1, 2])):
            self.east.clear()
            self.east.update(plate("east", 9), **bad)
            self.save()
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.run_plan(["west", "east"], out=self.out)
        self.assertFalse(self.out.exists())

    def test_highlight_repairs_zero_width_only_when_applied(self):
        self.west.update(stroke="#2E64FF", strokeWidth=0)
        self.east.update(strokeWidth=0)
        self.save()
        for tag, controls, expected in (("default", {}, 0), ("enabled", {"highlight": 70}, 1),
                                         ("off", {"highlight": 0}, 0)):
            with self.subTest(tag=tag):
                out = self.root / (tag + ".pen")
                rows = self.run_plan(["west", "east"], out=out, **controls)["plates"]
                board = json.loads(out.read_text(encoding="utf-8"))["children"][0]["children"][1]
                west, east, _ = board["children"][1]["children"]
                self.assertEqual(rows[0]["controls"]["highlight"], controls.get("highlight"))
                self.assertEqual(west["strokeWidth"], expected)
                self.assertEqual(east["strokeWidth"], expected if controls else 1)
                if controls:
                    self.assertEqual(west["stroke"], east["stroke"])
                    self.assertEqual(west["stroke"], "#FFFFFFB2" if expected else "#FFFFFF00")
                else:
                    self.assertEqual(west["stroke"], "#2E64FF")
                    self.assertEqual(east["stroke"], "#FFFFFF66")

    def test_dash_variants_are_protected_even_with_highlight_override(self):
        for key in ("strokeDash", "strokeDashPattern"):
            self.west.update(stroke="#123456", **{key: [1, 2]})
            self.save()
            out = self.root / (key + ".pen")
            with self.subTest(key=key):
                with self.assertRaisesRegex(ValueError, "styled borders"):
                    self.run_plan(out=out, highlight=70)
                self.assertFalse(out.exists())
            self.west.pop(key)

    def test_preserve_shadow_and_branded_stroke_update_existing_blur(self):
        self.west.update(stroke="#2E64FF", strokeWidth=2, effect=[
            dict(type="shadow", shadowType="outer", offset=dict(x=1, y=2), color="#647E9955", blur=17),
            dict(type="background_blur", radius=10)])
        self.save()
        self.run_plan(out=self.out, blur=28)
        item = json.loads(self.out.read_text(encoding="utf-8"))["children"][0]["children"][1]["children"][1]["children"][0]
        self.assertEqual(item["stroke"], self.west["stroke"])
        self.assertEqual(item["strokeWidth"], 2)
        self.assertEqual(item["effect"][0], self.west["effect"][0])
        self.assertEqual(item["effect"][1]["radius"], 28)
        self.assertEqual(len(item["effect"]), 2)

    def test_presets_and_override_limits(self):
        for preset in ("adaptive", "clear", "frost", "dark", "light"):
            self.assertEqual(self.run_plan(preset=preset)["preset"], preset)
        modified = self.run_plan(preset="custom", transmission=0, tint=0, blur=0, highlight=0, shadow=0)
        self.assertIn("opaque-result", modified["plates"][0]["warnings"])
        for opts in ({"preset": "custom"}, {"preset": "brand"}, {"shadow": 101}, {"blur": float("nan")},
                     {"highlight": -1}, {"tint": True}, {"hue": 50}):
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                self.run_plan(out=self.out, **opts)
        self.assertFalse(self.out.exists())

    def test_reject_invisible_or_non_literal_target(self):
        original = deepcopy(self.west)
        for change in ({"enabled": False}, {"locked": True}, {"mask": True}, {"fill": "$brand"},
                       {"fill": {"type": "image", "url": self.back.name}}, {"rotation": 90}, {"x": -5},
                       {"cornerRadius": [1, 2, 3, 4]}, {"opacity": .6}, {"width": "fill_container"},
                       {"effect": {"type": "shadow", "shadowType": "inner"}},
                       {"effect": [{"type": "background_blur", "radius": 10}]*2}):
            self.west.clear()
            self.west.update(original, **change)
            self.save()
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.run_plan(out=self.out)
        self.assertFalse(self.out.exists())

    def test_reject_auto_layout_clips_components_and_missing_ids(self):
        for ids in ([], ["west", "west"], ["unknown"], ["label"], ["stack"]):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                self.run_plan(ids, out=self.out)
        for prop in (dict(layout="vertical"), dict(clip=True, height=3), dict(type="ref"),
                     dict(reusable=True), dict(enabled=False), dict(rotation=3)):
            doc = deepcopy(self.doc)
            doc["children"][0]["children"][1]["children"][1].update(prop)
            self.source.write_text(json.dumps(doc), encoding="utf-8")
            with self.subTest(prop=prop), self.assertRaises(ValueError):
                self.run_plan(out=self.out)
        self.assertFalse(self.out.exists())

    def test_reject_bad_plate_and_any_transparent_hole(self):
        for frame in (Image.new("RGB", (8, 10)), Image.new("L", (18, 10))):
            frame.save(self.back)
            with self.assertRaises(ValueError):
                self.run_plan(out=self.out)
        im = Image.new("RGBA", (18, 10), "white")
        im.putpixel((7, 7), (0, 0, 0, 254))
        im.save(self.back)
        with self.assertRaisesRegex(ValueError, "Missing backdrop"):
            self.run_plan(out=self.out)
        with self.assertRaises(ValueError):
            self.run_plan(frames=[], out=self.out)
        self.assertFalse(self.out.exists())

    def test_reject_wrong_target_paths_and_overwrite(self):
        self.out.write_bytes(b"preserve")
        old = self.source.read_bytes()
        for path in (self.source, self.out, self.root / "nested" / "copy.pen",
                     self.root / "doc.txt", self.root / "x.pen:stream.pen"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.run_plan(out=path)
        self.assertEqual(self.source.read_bytes(), old)
        self.assertEqual(self.out.read_bytes(), b"preserve")

    def test_reject_ambiguous_json_and_active_content(self):
        self.source.write_text('{"children":[],"children":[]}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
            self.run_plan(out=self.out)
        self.doc["children"].append(dict(type="script", id="active"))
        self.save()
        with self.assertRaises(ValueError):
            self.run_plan(out=self.out)
        self.assertFalse(self.out.exists())

    def test_detect_source_change(self):
        real = glass.sample

        def edit(*a):
            self.source.write_text("{}", encoding="utf-8")
            return real(*a)
        with patch.object(glass, "sample", side_effect=edit), self.assertRaisesRegex(ValueError, "changed"):
            self.run_plan(out=self.out)
        self.assertFalse(self.out.exists())

    def test_cli_preview_then_new_sibling(self):
        args = [str(self.source), "--board", "panel", "--id", "west", "--id", "east",
                "--background", str(self.back)]
        preview, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(preview):
            self.assertEqual(glass.main(args), 0)
        self.assertEqual(len(json.loads(preview.getvalue())["plates"]), 2)
        self.assertFalse(self.out.exists())
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(glass.main(args + ["--out", str(self.out)]), 0)
        with contextlib.redirect_stderr(err):
            self.assertEqual(glass.main(args + ["--out", str(self.out)]), 2)
        self.assertEqual(json.loads(err.getvalue())["status"], "error")


if __name__ == "__main__":
    unittest.main()
