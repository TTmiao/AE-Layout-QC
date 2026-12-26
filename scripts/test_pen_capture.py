"""Offline capture checks. Pen and AE are never launched."""
import hashlib
from io import BytesIO
import json
import os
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

    def test_asset_digest_is_per_scan_and_keeps_each_url(self):
        path = self.root / "art.png"
        aliases = (path.name, "./art.png")
        tree = [{"fill": {"url": aliases[i % 2]}} for i in range(32)]
        assets = {}
        for payload in (b"first" * 100_000, b"other" * 100_000):
            path.write_bytes(payload)
            # Even if the caller reuses its output dictionary, never reuse its digest.
            with patch.object(Path, "open", autospec=True, side_effect=Path.open) as io, \
                    patch.object(hashlib, "sha256", wraps=hashlib.sha256) as digest:
                pen.check_assets(tree, self.root, assets)
                self.assertEqual((io.call_count, digest.call_count), (1, 1))
            self.assertEqual(assets, dict.fromkeys(aliases, hashlib.sha256(payload).hexdigest()))

    def test_reused_assets_do_not_skip_url_or_link_checks(self):
        path = self.root / "art.png"
        path.write_bytes(b"photo")
        for invalid in ("../art.png", "file:art.png", "missing.png"):
            with self.subTest(url=invalid), self.assertRaises(ValueError):
                pen.check_assets([dict(url=path.name), dict(url=invalid)], self.root, {})
        # Simulate a redirect at the second occurrence without requiring symlink privileges.
        with patch.object(Path, "resolve", side_effect=[path, self.doc]), self.assertRaises(ValueError):
            pen.check_assets([dict(url=path.name)] * 2, self.root, {})

    def test_replace_during_scan_invalidates_previously_read_asset(self):
        path = self.root / "art.png"
        other = self.root / "other.png"
        replacement = self.root / "replacement.png"
        path.write_bytes(b"first")
        other.write_bytes(b"other")
        replacement.write_bytes(b"later")
        # Keep length and modification date identical. A swap still changes file identity.
        stamp = path.stat().st_mtime_ns
        os.utime(replacement, ns=(stamp, stamp))
        original_open = Path.open

        def swap(file, *args, **kwargs):
            if file == other:
                replacement.replace(path)
            return original_open(file, *args, **kwargs)

        with patch.object(Path, "open", swap), self.assertRaisesRegex(ValueError, "changed"):
            pen.check_assets([dict(url=path.name), dict(url=other.name)], self.root, {})
        self.assertFalse(replacement.exists())

    def test_file_opened_must_be_the_file_that_was_checked(self):
        path = self.root / "art.png"
        path.write_bytes(b"image")
        # Simulate a transient swap between path validation and opening the file.
        with self.doc.open("rb") as other, patch.object(Path, "open", return_value=other):
            with self.assertRaisesRegex(ValueError, "changed"):
                pen.check_assets(dict(url=path.name), self.root, {})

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

    def test_source_recheck_missing_or_redirected_asset_cannot_fail_publication(self):
        raw = self.doc.read_bytes()
        source = self.root / "art.png"
        source.write_bytes(small_png([0, 255]))
        assets = {source.name: hashlib.sha256(source.read_bytes()).hexdigest()}
        result = dict(status="pass", revision="V01", message="已同步")
        current = pen.source_check(result, self.doc, raw, assets)
        self.assertEqual(current["sourceStatus"], "current")
        self.assertEqual(current["message"], "已同步")
        source.unlink()
        for invalid in (assets, {"../external.png": "never"}):
            checked = pen.source_check(result, self.doc, raw, invalid)
            self.assertEqual((checked["status"], checked["sourceStatus"]), ("pass", "unknown"))
            self.assertIn("素材", checked["message"])

    def test_capture_keeps_immutable_image_for_host_reopen(self):
        from test_pen_bridge import fixture
        from pen_bridge import inspect
        from copy import deepcopy

        photo = self.root / "moon.png"
        original = small_png([0, 255])
        photo.write_bytes(original)
        assets = {photo.name: hashlib.sha256(original).hexdigest()}
        self.children[0]["fill"] = {"url": photo.name}
        self.doc.write_text(json.dumps(self.tree), encoding="utf8")
        path = pen.capture(self.doc, "V01", snapshot_assets=assets)
        data = json.loads(path.read_bytes())
        self.assertEqual(data["nodes"][-1]["fill"]["url"], photo.name)
        expected = self.root / data["media"][photo.name]
        self.assertEqual(expected.read_bytes(), original)
        photo.write_bytes(small_png([0, 123]))

        # The historic import and reopen use the frozen file even after replacement.
        info = fixture()
        window = dict(info["nodes"][2], id="slot", name="window", parent="Arow1")
        image = dict(window, id="icon", name="image", type="rectangle", parent="slot",
                     fill=dict(url=photo.name, transform=[1,0,0,1,0,0], mode="contain"))
        info["nodes"].extend([window, image])
        info.update(media=data["media"], assets=data["assets"])
        for default_crop in (False, True):
            job = deepcopy(info)
            if default_crop:
                del job["nodes"][-1]["fill"]["transform"]
            inspect(job, self.root)
            self.assertEqual(job["nodes"][-1]["fill"]["transform"], [1,0,0,1,0,0])
            self.assertEqual(job["nodes"][-1]["fill"]["url"], data["media"][photo.name])
            self.assertEqual(job["nodes"][-1]["fill"]["sourceName"], photo.name)
        for malformed in (None, [1, 0], [1, "0", 0, 1, 0, 0], [1, 0, 0, -1, 0, 0]):
            job = deepcopy(info)
            job["nodes"][-1]["fill"]["transform"] = malformed
            with self.assertRaisesRegex(ValueError, "Unsupported image transform"):
                inspect(job, self.root)
        expected.write_bytes(b"modified")
        with self.assertRaisesRegex(ValueError, "Image missing"):
            inspect(info, self.root)

    def test_image_snapshot_reuse_and_tamper_guard(self):
        photo = self.root / "sample.png"
        first = small_png([30, 70])
        photo.write_bytes(first)
        assets = {photo.name: hashlib.sha256(first).hexdigest()}
        first_copy = pen.freeze_images(self.root, assets, assets)
        self.assertEqual(pen.freeze_images(self.root, assets, assets), first_copy)
        photo.write_bytes(small_png([60, 90]))
        new = {photo.name: hashlib.sha256(photo.read_bytes()).hexdigest()}
        with self.assertRaisesRegex(ValueError, "Asset changed"):
            pen.freeze_images(self.root, assets, new)
        self.assertNotEqual(pen.freeze_images(self.root, new, new), first_copy)
        frozen = self.root / first_copy[photo.name]
        self.assertEqual(frozen.read_bytes(), first)
        frozen.write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "Modified image snapshot"):
            pen.freeze_images(self.root, assets, assets)


class DesktopBridgeTests(unittest.TestCase):
    def test_plan_limit_is_terminal_and_never_leaks_service_details(self):
        from pen_artwork import wait_for
        from unittest.mock import MagicMock
        text = "The user's pen.dev plan usage limit has been reached. extra details"
        for error in ({"error": {"code": -32603, "message": text}},
                      {"result": {"isError": True, "content": [{"type": "text", "text": text}]}}):
            proc = MagicMock()
            proc.stdin = BytesIO()
            proc.stdout = BytesIO(b"".join(json.dumps(x).encode() + b"\n" for x in (
                {"id": 1, "result": {"serverInfo": {"name": "pencil"}}},
                {"id": 3, "result": {"tools": [{"name": "execute", "inputSchema": {}}]}},
                {"id": 4, **error})))
            with patch.object(pen.pen_hosts, "select_server", return_value="signed.exe"), \
                    patch.object(pen.subprocess, "Popen", return_value=proc), \
                    patch.object(pen.subprocess, "CREATE_NO_WINDOW", 0, create=True), \
                    pen.desktop(None) as (_, call), self.assertRaises(pen.PenUsageLimit) as exc:
                wait_for(lambda: call("execute", {}))
            self.assertIn("额度已用完", str(exc.exception))
            self.assertNotIn("extra details", str(exc.exception))
        self.assertIsNone(pen._check_usage("desktop unavailable"))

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
