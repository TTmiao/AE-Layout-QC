"""Offline regression fixtures for the published bilingual homepage."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

import check_homepage as qc


class HomepageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="ae-layout-home-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / "guide.md").write_text(
            "# Pen Desktop\n## 改稿与自检\n## Pen Desktop\n```text\n## Not a heading\n```\n",
            encoding="utf-8")

    def test_local_links_respect_heading_slug_case_and_checkout(self):
        for ref in ("guide.md#pen-desktop", "guide.md#pen-desktop-1", "guide.md#改稿与自检",
                    "guide.md#%E6%94%B9%E7%A8%BF%E4%B8%8E%E8%87%AA%E6%A3%80", "#pen-desktop"):
            qc.local_link(self.root, "guide.md", ref)
        for ref in ("guide.md#not-a-heading", "Guide.md", "guide.md#wrong", "../guide.md", "/guide.md"):
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                qc.local_link(self.root, "guide.md", ref)

    def test_invalid_readme_reports_all_relevant_locations(self):
        (self.root / "README.md").write_text(
            "# Title\n### Skip\n![Cover](docs/image.png)\n[](#wrong)\nv0.6.1\n", encoding="utf-8")
        issues = []
        qc.readme(self.root, "README.md", "zh-cn", "0.6.2", issues)
        for detail in ("installation prompt", "v0.6.2", "heading hierarchy", "README.md:3:",
                       "README.md:4:", "five SVGs"):
            self.assertTrue(any(detail in item for item in issues), detail)

    def test_validation_route_rejects_diagonal_zero_length_and_overflow(self):
        qc.connector("M20 10 H14 Q10 10 10 6 V4", 20, 10)
        for route in ("M20 10 L19 9", "M10 10 H10", "M10 10 H21", "M20 10 V-1", "M1 1 Q1 2 3"):
            with self.subTest(route=route), self.assertRaises(ValueError):
                qc.connector(route, 20, 10)

    def test_real_bilingual_homepage_and_sources(self):
        self.assertEqual(qc.audit(), [])

    def test_mobile_prompt_length_and_required_steps(self):
        text = (qc.ROOT / "README.md").read_text("utf-8")
        (self.root / "README.md").write_text(text.replace("--smoke-dir", "过长" * 16), encoding="utf-8")
        issues = []
        qc.readme(self.root, "README.md", "zh-cn", "0.6.2", issues)
        self.assertTrue(any("missing installation step --smoke-dir" in item for item in issues))
        self.assertTrue(any("mobile installation prompt" in item for item in issues))

    def test_card_geometry_rejects_previous_layout_and_spacing_regression(self):
        qc.equal_row([(x, 502, 324, 88) for x in (66, 478, 890)])
        for row in ([(72, 502, 324, 88), (490, 502, 300, 88), (908, 502, 300, 88)],
                    [(x, 502, 324, 88) for x in (66, 478, 891)]):
            with self.subTest(row=row), self.assertRaises(ValueError):
                qc.equal_row(row)

    def test_svg_catches_shifted_type_missing_arrow_and_bad_viewbox(self):
        source = (qc.ROOT / "docs/diagrams/validation-zh-cn.svg").read_text("utf-8")
        for old, new in (('x="228" y="542"', 'x="229" y="542"'),
                         ('font-size="18"', 'font-size="7"'), ('x="55" y="63"', 'x="1279" y="63"'),
                         ('y="676"', 'y="721"'),
                         ('H476', 'H469'), ('0 0 1280 720', '0 0 1180 720'),
                         ('marker-end="url(#', 'marker-end="url(#lost-')):
            with self.subTest(old=old), self.assertRaises(ValueError):
                self.assertIn(old, source)
                qc.diagram(ET.fromstring(source.replace(old, new, 1)), "validation", "0.6.2")

    def test_bilingual_image_order_and_stale_generator_are_reported(self):
        with patch.object(qc, "readme", side_effect=[["a", "b"], ["b", "a"]]), \
                patch.object(qc.subprocess, "run") as run:
            run.return_value.returncode = 1
            run.return_value.stderr = "stale"
            errors = qc.audit()
        self.assertTrue(any("image order" in err for err in errors))
        self.assertEqual(run.call_count, len(qc.BUILDERS))
        for name in qc.BUILDERS:
            self.assertTrue(any(f"tools/{name}.py --check" in err for err in errors))


if __name__ == "__main__":
    unittest.main()
