"""Synthetic staged patches only. No checkout or Git writes."""
import json
import unittest
from unittest.mock import patch
import review_update as tool


def fixture(name="README.md", line="Example", mode="100644", binary=False):
    meta = f":000000 {mode} 000 abc A\0{name}\0\0diff --git a/{name} b/{name}\n"
    body = "GIT binary patch\nliteral 3\n" if binary else f"--- /dev/null\n+++ b/{name}\n@@ -0,0 +1 @@\n+{line}\n"
    return (meta + body).encode()


def check(data, expect=None):
    return tool.review("origin/main", b"a"*40, data, expect)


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


if __name__ == "__main__":
    unittest.main()
