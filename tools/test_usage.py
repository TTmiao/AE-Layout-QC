"""Keep bilingual examples copyable and replay both documented glass commands."""
from pathlib import Path
import json
import re
import subprocess
import sys
import tempfile
import unicodedata
import unittest

from PIL import Image

from check_homepage import ROOT, FENCE, anchors


def blocks(path, language):
    return [m[2].strip() for m in FENCE.finditer((ROOT / path).read_text("utf-8"))
            if m[1] == language]


class UsageTests(unittest.TestCase):
    def test_copyable_bilingual_prompts(self):
        for edition, guide in (("README.md", "docs/guide.zh-CN.md"),
                               ("README.en.md", "docs/guide.en.md")):
            with self.subTest(guide=guide):
                source = (ROOT / guide).read_text("utf-8")
                self.assertTrue({"prompts", "ask-glass", "ask-layout", "ask-motion"} <= anchors(source))
                self.assertIn(guide + "#prompts", (ROOT / edition).read_text("utf-8"))
                samples = [s for s in blocks(guide, "text") if s.startswith("$ae-layout-qc\n")]
                self.assertEqual(len(set(samples)), 12)
                self.assertEqual([s for s in blocks(edition, "text") if s.startswith("$ae-layout-qc\n")],
                                 [samples[i] for i in (0, 5, 8)])
                for prompt in samples:
                    self.assertRegex(source, re.escape(prompt) + r"\n```\n\n[^#<\s]")
                    for line in prompt.splitlines():
                        width = sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in line)
                        self.assertLessEqual(width, 47, line)

    def test_replay_instructions(self):
        zh, en = blocks("references/glass.md", "powershell")
        self.assertEqual(zh, en)
        plan, apply = zh.splitlines()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            board = dict(type="frame", layout="none", id="main", width=96, height=54, children=[
                dict(type="rectangle", id=key, x=x, y=8, width=30, height=20, fill="#111111")
                for key, x in [("side", 10), ("foot", 50)]])
            data = json.dumps(dict(version="2.28", children=[board]))
            original, copy = root / "poster.pen", root / "poster-glass.pen"
            original.write_text(data, encoding="utf-8")
            for file, color in [("clean.png", "#234370"), ("bright.png", "#efd393")]:
                Image.new("RGB", (96, 54), color).save(root / file)
            for command, status in [(plan, "preview"), (apply, "written")]:
                args = command.split()
                self.assertEqual(args[:3], ["python", "-B", "scripts/pen_glass.py"])
                result = subprocess.run([sys.executable, "-B", str(ROOT / args[2]), *args[3:]],
                                        capture_output=True, cwd=root)
                self.assertEqual(result.returncode, 0, result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(report["status"], status)
                self.assertEqual(len(report["plates"]), 2)
                self.assertEqual(copy.exists(), status == "written")
                self.assertEqual(original.read_text("utf-8"), data)
