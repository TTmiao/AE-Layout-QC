"""Synthetic staged patches only. No checkout or Git writes."""
import hashlib
import json
import struct
import unittest
from unittest.mock import patch
import zlib
import review_update as tool


def fixture(name="README.md", line="Example", mode="100644", binary=False):
    meta = f":000000 {mode} 000 abc A\0{name}\0\0diff --git a/{name} b/{name}\n"
    body = "GIT binary patch\nliteral 3\n" if binary else f"--- /dev/null\n+++ b/{name}\n@@ -0,0 +1 @@\n+{line}\n"
    return (meta + body).encode()


def check(data, expect=None):
    return tool.review("origin/main", b"a"*40, data, expect)


def check_asset(name, blob, mode="100644"):
    # Supply the exact object identified by the raw patch, never a checkout file.
    oid = "1" * 40
    patch_data = fixture(name, "Public", mode, name.endswith(".png"))
    patch_data = patch_data.replace(b" abc A", b" " + oid.encode() + b" A")
    with patch.object(tool, "git", side_effect=[str(len(blob)).encode(), blob]) as git:
        result = check(patch_data)
        if git.called:
            git.assert_any_call("cat-file", "-s", oid)
            git.assert_called_with("cat-file", "blob", oid)
    return result


def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))


def png(extra=b"", depth=8):
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, depth, 2, 0, 0, 0))
            + extra + chunk(b"IDAT", zlib.compress(b"\0" + b"\1\2\3" * (depth // 8))) + chunk(b"IEND", b""))


class ReviewTests(unittest.TestCase):
    def test_fingerprint(self):
        data = fixture("docs/guide.zh-CN.md", "使用说明")
        digest = check(data)["sha256"]
        self.assertEqual(check(data, digest)["status"], "review")
        self.assertEqual(check(fixture(line="changed"), digest)["status"], "blocked")
        self.assertEqual(tool.review("main", b"b"*40, data, digest)["status"], "blocked")

    def test_unsafe_updates(self):
        for data in (b"", fixture("tmp/test.md"), fixture("scripts/../bad.py"),
                     fixture(mode="120000"), fixture(binary=True)):
            self.assertEqual(check(data)["status"], "blocked")

    def test_no_echo(self):
        for token in ("a" + "@example.org", "C" + ":/private/name", "ghp_" + "x"*30,
                      "pass" + "word = " + "a"*12, "/" + "home/" + "private"):
            result = check(fixture(line="++ " + token))
            self.assertEqual(result["status"], "blocked")
            self.assertNotIn(token, json.dumps(result))

    @patch.object(tool, "git")
    def test_base_mismatch(self, git):
        git.side_effect = [str(tool.ROOT).encode(), b"a"*40, b"b"*40]
        self.assertRaises(ValueError, tool.staged, "origin/main")
        self.assertEqual(git.call_count, 3)

    def test_staged_png_only(self):
        name = "docs/assets/pen-bridge.png"
        self.assertEqual(check_asset(name, png())["status"], "review")
        for other in ("docs/assets/other.png", "docs/assets/cover-alt.png", "docs/assets/pen-bridge.PNG"):
            self.assertEqual(check_asset(other, png())["status"], "blocked")
        for data in (b"not PNG", png()[:-1], png() + b"payload", png()[:-5] + b"X" * 5,
                     png(chunk(b"tEXt", b"Author\0example")), png(chunk(b"eXIf", b"hidden")),
                     png(chunk(b"iTXt", b"metadata")), png(chunk(b"iCCP", b"profile"))):
            self.assertEqual(check_asset(name, data)["status"], "blocked")
        self.assertEqual(check_asset(name, png(), "120000")["status"], "blocked")

    def test_cover_is_plain_8_bit_png(self):
        name = "docs/assets/cover.png"
        self.assertEqual(check_asset(name, png())["status"], "review")
        cred = png(chunk(b"caBX", b"synthetic"))
        with patch.object(tool, "ILLUSTRATION_SHA256", hashlib.sha256(cred).hexdigest()):
            for data in (cred, png(depth=16), png(chunk(b"sRGB", b"\0")), png(chunk(b"tEXt", b"Author\0example"))):
                self.assertEqual(check_asset(name, data)["status"], "blocked")

    def test_pen_renders_are_metadata_free(self):
        cred = png(chunk(b"caBX", b"synthetic"))
        for name in ("docs/assets/pen-before.png", "docs/assets/pen-after.png"):
            self.assertEqual(check_asset(name, png())["status"], "review")
            with patch.object(tool, "ILLUSTRATION_SHA256", hashlib.sha256(cred).hexdigest()):
                for data in (cred, png(chunk(b"sRGB", b"\0")), png(chunk(b"tEXt", b"Author\0example"))):
                    self.assertEqual(check_asset(name, data)["status"], "blocked")
        self.assertEqual(check_asset("docs/assets/pen-preview.png", png())["status"], "blocked")
        self.assertEqual(check_asset("docs/assets/pen-after.png", png(depth=16))["status"], "review")
        self.assertEqual(check_asset("docs/assets/pen-before.png", png(depth=16))["status"], "blocked")

    def test_content_credentials_are_pinned_to_the_whole_file(self):
        name = "docs/assets/pen-bridge.png"
        cred = chunk(b"caBX", b"synthetic")
        data = png(cred)
        self.assertEqual(check_asset(name, data)["status"], "blocked")
        with patch.object(tool, "ILLUSTRATION_SHA256", hashlib.sha256(data).hexdigest()):
            self.assertEqual(check_asset(name, data)["status"], "review")
            changed = png(chunk(b"sRGB", b"\0") + cred)
            self.assertEqual(check_asset(name, changed)["status"], "blocked")

    def test_studio_figures_are_static_and_local(self):
        clean = b'<svg xmlns="http://www.w3.org/2000/svg"><title>Flow</title></svg>'
        name = "docs/diagrams/studio-en.svg"
        self.assertEqual(check_asset(name, clean)["status"], "review")
        self.assertEqual(check_asset(name, clean.replace(b"<title>", b"<script/><title>"))["status"], "blocked")
        self.assertEqual(check_asset("docs/diagrams/unknown-en.svg", clean)["status"], "blocked")

    def test_artwork_gradients_are_local_and_scoped(self):
        def svg(body):
            return b'<svg xmlns="http://www.w3.org/2000/svg">' + body + b'</svg>'
        simple = svg(b'<defs><linearGradient id="s"><stop offset="0"/></linearGradient></defs>')
        for name in ("docs/assets/cover.svg", "docs/assets/pen-bridge.svg", "tools/wordmark.svg"):
            self.assertEqual(check_asset(name, simple)["status"], "review")
            for item in (b'<linearGradient href="remote.svg"/>', b'<script/>',
                         b'<stop onload="run()"/>', b'<path fill="url(remote.svg)"/>'):
                self.assertEqual(check_asset(name, svg(item))["status"], "blocked")
        self.assertEqual(check_asset("docs/diagrams/workflow-en.svg", simple)["status"], "blocked")
        self.assertEqual(check_asset("docs/assets/unknown.svg", simple)["status"], "blocked")

    def test_self_contained_diagrams(self):
        def svg(body):
            return b'<svg xmlns="http://www.w3.org/2000/svg">' + body + b'</svg>'

        name = "docs/diagrams/pen-bridge-zh-cn.svg"
        html = "docs/diagrams/pen-bridge-en.html"
        ok = svg(b'<path d="M0 0" marker-end="url(#arrow)"/>')
        self.assertEqual(check_asset(name, ok)["status"], "review")
        self.assertEqual(check_asset(html, b'<!doctype html><html><head><meta charset="utf-8"></head>'
                                     + b'<body>' + ok + b'</body></html>')["status"], "review")
        for item in (b'<script/>', b'<g onload="run()"/>', b'<image href="remote.png"/>',
                     b'<g xmlns:unused="https://example.org"/>', b'<text>C&#58;/archive</text>',
                     b'<style>@import "remote.css"</style>', b'<style>g{fill:url(pic.png)}</style>',
                     b'<g fill="url(&#47;&#47;example.org)"/>', b'<text>test&#64;example.org</text>',
                     b'<foreignObject/>', b'<?xml-stylesheet href="remote.css"?>'):
            self.assertEqual(check_asset(name, svg(item))["status"], "blocked", item)
        self.assertEqual(check_asset(html, b'<html><meta http-equiv="refresh"/></html>')["status"], "blocked")

    def test_pen_example(self):
        name = "examples/pen-demo.pen"
        self.assertEqual(check_asset(name, b'{"children":[{"type":"frame"}]}')["status"], "review")
        for data in (b'no JSON', b'[]', b'{"children":[{"url":"remote.png"}]}',
                     b'{"children":[{"url":"remote.png"}],"children":[]}',
                     b'{"children":[{"type":"image"}]}', b'{"children":["user\\u0040example.org"]}'):
            self.assertEqual(check_asset(name, data)["status"], "blocked")



if __name__ == "__main__":
    unittest.main()
