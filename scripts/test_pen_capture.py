"""Offline capture checks. Pen and AE are never launched."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

import pen_capture as pen


def small_png(samples):
    pixels = Image.new("L", (2, 1))
    pixels.putdata(samples)
    output = BytesIO()
    pixels.save(output, format="PNG")
    return output.getvalue()


class CaptureTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="ae-layout-qc-pen-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.doc = self.root / "sample.pen"
        self.children = [{"type": "text", "id": "T", "content": "示例", "fontSize": 9}]
        self.board = {"type": "frame", "id": "Board_1", "children": self.children, "extra": 3}
        self.tree = {"children": [{"type": "page", "children": [self.board]}]}
        self.doc.write_text(json.dumps(self.tree), encoding="utf-8")
        self.bounds = dict(x=0, y=0, width=2, height=1)
        self.live = [["Board_1", None, self.bounds, None, None, None, None],
                     ["T", "Board_1", self.bounds, None, "示例", 9, None]]
        self.calls = []
        mcp = patch.object(pen, "desktop")
        self.addCleanup(mcp.stop)
        self.bridge = mcp.start()
        self.bridge.return_value.__enter__.return_value = ({"open_document": {}}, self.call)

    def call(self, name, args):
        self.assertEqual(args["uri"], self.doc.as_uri())
        self.calls.append(name)
        if name == "open_document":
            self.assertEqual(set(args), {"uri"})
            return ""
        self.assertEqual(name, "execute")
        if args["input"].startswith("Get("):
            return "## Print output\n" + "\n".join(map(json.dumps, self.live))
        self.assertEqual(args["input"], 'Export(["Board_1"],"png","./work/V01",{scale:1})')
        (self.root / "work/V01/Board_1.png").write_bytes(small_png([0, 255]))
        return ""

    def test_capture_and_no_overwrite(self):
        path = pen.capture(self.doc, "V01")
        self.assertEqual(self.calls, ["open_document", "execute", "execute"])
        self.assertEqual(path, self.root / "核验/V01_layout.json")
        document = json.loads(path.read_bytes())
        self.assertEqual(document["source"], hashlib.sha256(self.doc.read_bytes()).hexdigest())
        self.assertEqual(document["nodes"][0]["extra"], 3)
        self.assertEqual(document["nodes"][1]["parent"], "Board_1")
        self.assertEqual(document["nodes"][1]["bounds"], self.bounds)
        self.assertEqual((self.root / "核验/V01_Pen.png").read_bytes(), small_png([0, 255]))
        with self.assertRaises(FileExistsError):
            pen.capture(self.doc, "V01")
        self.bridge.assert_called_once()

    def test_safety_before_launch(self):
        for revision in ("V01/..", "V01\n", "v01", "V001"):
            with self.assertRaises(ValueError):
                pen.capture(self.doc, revision)
        for name in ("../outside.png", "https://example.org/file", "asset.png:extra"):
            with self.assertRaises(ValueError):
                pen.check_assets({"fill": {"url": name}}, self.root)
        for board in ("../sample", "A/1", '");Print(0)', "CON"):
            self.board["id"] = board
            with self.assertRaises(ValueError):
                pen.board_nodes(self.tree, None)
        self.bridge.assert_not_called()

    def test_conflicting_board_or_node_ids(self):
        self.tree["children"].append({"type": "frame", "id": "Other"})
        with self.assertRaises(ValueError):
            pen.board_nodes(self.tree, None)
        self.assertEqual(pen.board_nodes(self.tree, "Board_1")[0], "Board_1")
        self.children.append(self.children[0])
        with self.assertRaises(ValueError):
            pen.board_nodes(self.tree, "Board_1")

    def test_unsaved_or_invalid_layout_does_not_export(self):
        for index, changed in [(0, "wrong"), (1, "other"), (2, {}), (3, ["overflow"]),
                               (4, "modified"), (5, 13)]:
            with self.subTest(index=index):
                original = self.live[1][index]
                self.live[1][index] = changed
                with self.assertRaises(ValueError):
                    pen.capture(self.doc, "V01")
                self.live[1][index] = original
                self.assertFalse((self.root / "work").exists())

    def test_blank_or_invalid_reference(self):
        path = self.root / "sample.png"
        for data in (small_png([60, 60]), small_png([0, 100])[:-4]):
            path.write_bytes(data)
            with self.assertRaises(ValueError):
                pen.reference_png(path, self.bounds)
        path.write_bytes(small_png([0, 100]))
        with self.assertRaises(ValueError):
            pen.reference_png(path, dict(width=1, height=1))


class DesktopBridgeTests(unittest.TestCase):
    def test_untrusted_or_ambiguous_bridge_never_runs(self):
        with patch.object(pen.pen_hosts, "select_server", side_effect=ValueError("untrusted")), \
                patch.object(pen.subprocess, "Popen") as launch:
            with self.assertRaisesRegex(ValueError, "untrusted"), pen.desktop(None):
                self.fail("No bridge expected")
            launch.assert_not_called()

    def test_get_app_state_over_verified_stdio(self):
        from io import BytesIO
        from unittest.mock import MagicMock
        proc = MagicMock()
        proc.stdin = BytesIO()
        responses = [{"serverInfo": {"name": "pencil"}},
                     {"tools": [{"name": t, "inputSchema": {}}
                                for t in ("execute", "get_app_state")]},
                     {"content": [{"type": "text", "text": "ready"}]}]
        proc.stdout = BytesIO(b"".join(json.dumps({"id": n, "result": result}).encode() + b"\n"
                                       for n, result in zip((1, 3, 4), responses)))
        with patch.object(pen.pen_hosts, "select_server", return_value="signed.exe"), \
                patch.object(pen.subprocess, "Popen", return_value=proc), \
                patch.object(pen.subprocess, "CREATE_NO_WINDOW", 0, create=True):
            with pen.desktop(None) as (tools, call):
                self.assertIn("get_app_state", tools)
                self.assertEqual(call("get_app_state", {}), "ready")
                with self.assertRaises(ValueError):
                    call("save", {})
        self.assertTrue(proc.stdin.closed)
        self.assertTrue(proc.stdout.closed)


if __name__ == "__main__":
    unittest.main()
