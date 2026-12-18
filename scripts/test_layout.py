"""Run with python -B test_layout.py. Synthetic cases, no AE or file writes."""
import unittest

from audit_layout import audit


def sample():
    rows = []
    for index in range(1, 4):
        t = 20 + (index-1)*37
        rows.append(dict(
            id=str(index), index=index, role="product", panel="A", text="模块",
            font="Example-Regular", fontSize=10, leading=14, tracking=0, color=[1, 1, 1],
            frame=[5, t, 195, t+32], cell=[4, t-1, 196, t+33], style={"strokeWidth": 1},
            textBox=[40, t+11, 60, t+21], imageBox=[7, t+2, 35, t+30],
            imageCenter=[21, t+16], imageScale=[50, 50]))
    panels = [dict(id="A", group="top", screen="master", bounds=[0, 0, 200, 140],
                   placed=[0, 0, 200, 140], style={"fill": [0, 0, 0]})]
    return dict(version=1, panels=panels, rows=rows, warnings=[],
                policy=dict(gap=5, tolerance=1, rightPadding=5, minBottom=8, seams=[220]))


class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.data = sample()
        self.row = self.data["rows"][1]

    def codes(self):
        return {item["code"] for item in audit(self.data)["issues"]}

    def test_clean(self):
        result = audit(self.data)
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["stats"]["gaps"], 2)

    def test_width_and_center(self):
        self.row.update(text="模块\r（100M）", textBox=[40, 61, 85, 85], singleWidth=150)
        self.assertEqual(self.codes(), {"wrap.unnecessary"})
        self.row["singleWidth"] = 150.1
        self.assertEqual(audit(self.data)["status"], "pass")
        self.row["singleWidth"] = None
        self.assertEqual(audit(self.data)["status"], "incomplete")
        self.row.update(keepBreak=True, textBox=[40, 60, 85, 83])
        self.assertEqual(self.codes(), {"text.centerY"})

    def test_torn_units(self):
        self.row.update(text="输出 120\rΩ", singleWidth=160)
        self.assertIn("wrap.punctuationOrUnit", self.codes())

    def test_spacing_range_not_mean(self):
        self.row["frame"] = [5, 56, 195, 88]
        self.assertIn("rows.gapSpread", self.codes())

    def test_stroke_and_safety(self):
        self.data["rows"][-1]["cell"][3] = 126
        self.data["policy"]["minBottom"] = 14
        self.assertEqual(self.codes(), {"frame.clipCell", "panel.bottom"})

    def test_style_and_alignment(self):
        self.row.update(textBox=[44, 68, 64, 78], fontSize=12, font="Example-Bold",
                        style={"strokeWidth": 1, "radius": 4})
        self.assertEqual(self.codes(), {"different.font", "different.fontSize", "font.displaySize",
                                        "different.style", "text.anchorSpread"})

    def test_image(self):
        self.row.update(imageScale=[50, 51], imageCenter=[23, 73])
        self.assertEqual(self.codes(), {"image.contentX", "image.distortion"})

    def test_screen(self):
        panel = dict(self.data["panels"][0], id="B", placed=[210, 2, 410, 142])
        self.data["panels"].append(panel)
        self.data["rows"].append(dict(self.data["rows"][0], panel="B"))
        self.assertEqual(self.codes(), {"screen.seam", "panels.top"})

    def test_scaled_card_and_first_row(self):
        panel = dict(self.data["panels"][0], id="B", placed=[240, 0, 340, 70])
        self.data["panels"].append(panel)
        self.data["rows"].append(dict(self.row, panel="B", index=1))
        self.assertEqual(self.codes(), {"font.displaySize", "frame.topInset"})

    def test_incomplete_or_invalid(self):
        self.assertEqual(audit(dict(version=1, rows=[], panels=[]))["status"], "incomplete")
        self.data["warnings"] = ["unmapped"]
        self.assertEqual(audit(self.data)["status"], "incomplete")
        self.row["panel"] = "unknown"
        with self.assertRaises(ValueError):
            audit(self.data)


if __name__ == "__main__":
    unittest.main()
