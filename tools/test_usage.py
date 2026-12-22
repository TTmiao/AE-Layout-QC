"""Keep bilingual examples copyable and replay both documented glass commands."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import re
import runpy
import shlex
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from unittest.mock import patch

from PIL import Image

from check_homepage import ROOT, FENCE, anchors


def blocks(path, language):
    return [m[2].strip() for m in FENCE.finditer((ROOT / path).read_text("utf-8"))
            if m[1] == language]


# Capture parsers only from reviewed entry points. Keep the example arguments out of dispatch.
SCRIPTS = ROOT / "scripts"
CLIS = {
    "audit_layout", "callout_demo", "check_contrast", "check_motion", "check_pixels",
    "layout_knowledge", "layout_plan", "pen_bridge", "pen_canvas", "pen_capture", "pen_glass",
    "pen_install", "pen_lab_demo", "pen_roundtrip_demo", "pen_shortcut", "pen_studio_demo",
    "pen_sync", "prepare_ae", "run_qc", "studio_walkthrough",
}


@lru_cache(maxsize=None)
def cli_parser(name):
    """Capture argparse before dispatch. No example arguments reach the scripts."""
    if name not in CLIS:
        raise AssertionError(f"Review the new CLI before adding it to the examples: {name}")

    class ParserReady(Exception):
        pass

    def stop(parser, *args, **kwargs):
        raise ParserReady(parser)

    with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
        if name == "pen_install":
            from pen_install import options
            return options  # Also checks cross-option constraints, without running setup.
        path = SCRIPTS / (name + ".py")
        try:
            with patch.object(sys, "argv", [str(path)]), patch.object(argparse.ArgumentParser, "parse_args", stop):
                runpy.run_path(str(path), run_name="__main__")
        except ParserReady as ready:
            return ready.args[0].parse_args
    raise AssertionError(f"{name} did not expose a parser")


def parse_example(command):
    """Tokenize simple examples, keeping quoted paths and placeholders intact."""
    parts = shlex.split(command.replace("\\", "/"))
    index = 4 if parts[2:4] == ["-X", "utf8"] else 3 if parts[2:3] == ["-S"] else 2
    script = Path(parts[index])
    if parts[:2] != ["python", "-B"] or script.suffix != ".py" or script.parent.as_posix() not in (
            "scripts", "$s", "$skill/scripts"):
        raise AssertionError(f"Unexpected command: {command}")
    if script.stem.startswith("test_") or script.stem == "revision_demo":
        if not (SCRIPTS / script.name).is_file() or parts[index + 1:]:
            raise AssertionError(f"Unexpected no-argument command: {command}")
        return script.stem, None
    return script.stem, cli_parser(script.stem)(parts[index + 1:])


class UsageTests(unittest.TestCase):
    def test_documented_arguments_use_real_parsers_without_dispatch(self):
        pages = [ROOT / p for p in ("README.md", "README.en.md", "examples/README.md")]
        for directory in ("references", "docs"):
            pages.extend((ROOT / directory).glob("*.md"))
        checked = set()
        for page in pages:
            source = page.read_text("utf-8")
            for command in re.findall(r"`(python -B scripts/pen_[^`\n]*?\.py [^`\n]+)`", source):
                with self.subTest(page=page.name, command=command):
                    parse_example(command)
            for block in FENCE.finditer(source):
                if block[1] not in ("sh", "powershell", "bash"):
                    continue
                for line in block[2].splitlines():
                    line = line.strip()
                    if not line.startswith("python ") or ".py" not in line or "tools/" in line:
                        continue
                    with self.subTest(page=page.name, command=line):
                        script, _ = parse_example(line)
                        checked.add(script)
        self.assertTrue({"pen_canvas", "pen_sync", "pen_install", "pen_shortcut",
                         "pen_bridge", "pen_capture", "studio_walkthrough"} <= checked)

    def test_installer_has_one_action_per_block_in_both_languages(self):
        guides = (ROOT / "references/install.md").read_text("utf-8").split("## English")
        self.assertEqual(len(guides), 2)
        for guide in guides:
            actions = []
            for block in FENCE.finditer(guide):
                if block[1] != "powershell":
                    continue
                commands = [line for line in block[2].splitlines() if "pen_install.py" in line]
                self.assertEqual(len(commands), 1)
                _, args = parse_example(commands[0])
                if args.smoke_dir:
                    self.assertIn("Read-Host", block[2])
                    self.assertEqual(args.smoke_dir, Path("$check"))
                actions.append(args.action)
            self.assertEqual(actions, ["plan", "install", "verify", "verify", "repair", "uninstall"])

    def test_new_practice_directories_and_rebound_poster(self):
        listeners = []
        for page in ("references/studio.md", "references/workflow.md", "references/callouts.md"):
            for block in blocks(page, "powershell"):
                self.assertNotIn("$HOME", block)
                if "_demo.py" in block or "studio_walkthrough.py prepare" in block:
                    self.assertIn("Read-Host", block)
                    self.assertIn("Join-Path $baseDir", block)
                if "pen_shortcut.py hotkey" in block:
                    assign, command = block.splitlines()
                    _, args = parse_example(command)
                    self.assertEqual((str(args.file), args.mode), ("$doc", "canvas"))
                    self.assertEqual(shlex.split(assign), ["$doc", "=", "Join-Path", "$posterDir", "poster-1.pen"])
                    listeners.append(command)
        self.assertEqual(len(listeners), 2)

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
