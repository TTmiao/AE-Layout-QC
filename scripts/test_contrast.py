"""Run with python -B test_contrast.py. All plates and masks stay in memory."""
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

from check_contrast import audit, luminance, read_png


class ContrastTest(unittest.TestCase):
    def setUp(self):
        self.sample = dict(id="title@30", plate="a.png", rgb=[255]*3, inkBox=[1, 1, 3, 3])
        self.data = dict(version=1, threshold=4.5, colorSpace="sRGB", size=[4, 4],
                         plateConfirmed=True, opaqueText=True, samples=[self.sample])
        self.bg = np.zeros((4, 4, 3), dtype=np.uint8)
        self.mask = np.zeros((4, 4), dtype=np.uint8)

    def check(self):
        def read(name, size, mask):
            f = BytesIO()
            Image.fromarray(self.mask if mask else self.bg).save(f, format="PNG")
            f.seek(0)
            with patch.object(Path, "open", return_value=f):
                return read_png(Path.cwd(), name, size, mask)
        return audit(self.data, read)

    def test_black_white(self):
        self.data["threshold"] = 21
        result = self.check()
        self.assertEqual(result["status"], "pass")
        self.assertAlmostEqual(result["measurements"][0]["minimum"], 21)
        self.assertAlmostEqual(luminance([255, 0, 0]), .2126)
        self.assertAlmostEqual(luminance([10]*3), 10 / 255 / 12.92)
        self.assertAlmostEqual(luminance([128]*3), .2158605)

    def test_low_region(self):
        self.bg[1, 2] = 255
        result = self.check()
        self.assertEqual(result["status"], "issues")
        m = result["measurements"][0]
        self.assertEqual((m["worstXY"], m["belowFraction"], m["minimum"]), ([2, 1], .25, 1))
        self.assertAlmostEqual(m["p05"], 4)

    def test_mask(self):
        self.bg[1, 2] = 255
        self.sample["mask"] = "mask.png"
        self.assertEqual(self.check()["status"], "incomplete")
        self.mask[2, 1] = 255
        result = self.check()
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["measurements"][0]["pixels"], 1)

    def test_needs_evidence(self):
        for key, bad in [("plateConfirmed", False), ("opaqueText", False), ("colorSpace", "P3")]:
            with self.subTest(key=key), patch.dict(self.data, {key: bad}):
                self.assertEqual(self.check()["status"], "incomplete")
        self.bg = np.zeros((4, 4, 4), dtype=np.uint8)
        self.assertEqual(self.check()["status"], "incomplete")
        self.data["threshold"] = None
        with self.assertRaises(ValueError):
            self.check()

    def test_bad_inputs(self):
        self.sample["plate"] = "../outside.png"
        self.assertEqual(self.check()["status"], "incomplete")
        self.sample["plate"] = "a.png"
        self.sample["inkBox"] = [0, 0, 5, 4]
        self.assertEqual(self.check()["status"], "incomplete")


if __name__ == "__main__":
    unittest.main()
