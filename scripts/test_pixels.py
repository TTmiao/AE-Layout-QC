"""In-memory regressions, no user project, PNG or cache writes with python -B."""
import unittest
from pathlib import Path
from unittest.mock import patch
from io import BytesIO

import numpy as np
from PIL import Image

from check_pixels import audit, load_panel


class RenderTest(unittest.TestCase):
    def setUp(self):
        self.px = np.zeros((120, 200, 4), dtype=np.uint8)
        self.bg = (54, 77, 91, 191)
        self.face = (34, 53, 68, 209)
        self.stroke = (97, 118, 128, 211)
        self.ink = (254, 254, 254, 255)
        self.px[3:117, 3:197] = self.bg
        p = dict(id="test", bounds=[3, 3, 197, 117], width=200, height=120, png="card.png")
        self.data = dict(version=1, panels=[p], policy=dict(tolerance=1, gap=5, minBottom=8), rows=[])
        for k, (t, b) in enumerate([(32, 62), (66, 106)]):
            self.px[t:b, 8:192] = self.face
            self.px[[t, b-1], 8:192] = self.stroke
            self.px[t+4:b-4, 10:35] = self.ink  # image content is excluded
            y0, y1 = t + 8, b - 8
            self.px[y0:y1, 40:172:3] = self.ink
            if k:
                self.px[84:88, 40:172] = self.face
            self.data["rows"].append(dict(id=f"r{k}", panel="test", frame=[8, t+.5, 192, b-.5],
                                          textBox=[40, y0, 170, y1], imageBox=[9, t, 36, b]))

    def run_audit(self):
        return audit(self.data, lambda p: self.px)

    def test_pass_single_and_double(self):
        result = self.run_audit()
        self.assertEqual(result["status"], "pass", result)
        self.assertEqual(result["stats"]["measuredRows"], 2)
        self.assertEqual(result["measurements"][1]["gap"], 5)

    def test_miscentered(self):
        self.px[67:105, 38:] = np.roll(self.px[67:105, 38:], 3, axis=0)
        self.assertIn("centerOffset", [i["code"] for i in self.run_audit()["issues"]])

    def test_cropped_and_missing_stroke(self):
        self.px[102:106, 8:192] = self.bg
        labels = {i["code"] for i in self.run_audit()["issues"]}
        self.assertTrue({"frameBottom", "edgeContrast"}.issubset(labels))

    def test_gaps(self):
        self.px[65:112] = np.roll(self.px[65:112], 3, axis=0)
        self.assertIn("gap", [i["code"] for i in self.run_audit()["issues"]])

    def test_opaque(self):
        self.px[..., 3] = 255
        self.assertEqual(self.run_audit()["status"], "incomplete")

    def test_no_ink_or_bands(self):
        self.px[33:61, 38:192] = self.face
        self.assertEqual(self.run_audit()["status"], "incomplete")
        self.px[32:62] = self.bg
        self.assertEqual(self.run_audit()["status"], "incomplete")

    def test_missing_strokes_ambiguous(self):
        self.px[[32, 61], 8:192] = self.face
        self.assertEqual(self.run_audit()["status"], "incomplete")

    def test_empty(self):
        self.data["rows"] = []
        with self.assertRaises(ValueError):
            self.run_audit()

    def test_png_reader(self):
        p = self.data["panels"][0]
        img = BytesIO()
        Image.fromarray(self.px).save(img, format="PNG")
        img.seek(0)
        with patch("builtins.open", return_value=img):
            self.assertTrue(np.array_equal(load_panel(Path.cwd(), p), self.px))
        p["png"] = "../card.png"
        with self.assertRaises(ValueError):
            load_panel(Path.cwd(), p)


if __name__ == "__main__":
    unittest.main()
