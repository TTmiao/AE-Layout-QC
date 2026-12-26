"""Saved JSON, source freshness and no implicit calls to Pen."""
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

import pen_batch as batch
import pen_canvas as canvas
import pen_local as local
import pen_shortcut as panel
import pen_versions as versions


class LocalImport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.file = self.root / "board.pen"
        self.node = dict(id="a", type="rectangle", fill="#123456", width=18, height=15, x=9, y=7)
        self.frame = dict(id="b", type="frame", width=80, height=50, layout="none", children=[self.node])
        self.doc = dict(children=[self.frame])
        self.save()
        for obj, name in ((batch, "ensure_pen"), (batch, "capture"), (canvas, "capture"),
                          (canvas, "compare_frame")):
            guard = patch.object(obj, name, side_effect=AssertionError("unexpected " + name))
            guard.start()
            self.addCleanup(guard.stop)

    def save(self):
        self.raw = json.dumps(self.doc).encode()
        self.file.write_bytes(self.raw)

    def read(self):
        assets = {}
        batch.check_assets(self.doc, self.root, assets)
        return local.plan(self.file, self.raw, self.doc, ["b"], assets)["b"]

    def saved(self, measured=False):
        item = self.read()
        if measured:
            buf = io.BytesIO()
            Image.new("RGB", (80, 50), "red").save(buf, format="PNG")
            item[0].pop("localDirect")
            item = item[0], buf.getvalue(), item[2], "复用"
        data = local.store(item, self.file, "V01")
        scene = batch.compile_scene(data)
        local.mark(scene, data, item)
        canvas.freeze_assets(self.root, scene)
        rows = [dict(id=n["id"], parent=n["parent"], layer=i+1, pos=n["pos"], angle=n["angle"],
                     opacity=n["opacity"], parked=False) for i, n in enumerate(scene["nodes"])]
        ae = dict(revision="V01", source=data["source"], board=7, layers=rows, users=[], usersBefore=[], before=[])
        for label, payload in (("scene", scene), ("AE", ae), ("reopen", ae)):
            canvas.record(self.root, "V01", label+".json").write_text(json.dumps(payload), "utf8")
        return scene

    def test_saved_edit_never_uses_old_geometry(self):
        self.saved()
        self.assertEqual(self.read()[3], "复用")
        self.node["x"] += 20
        self.save()
        item = self.read()
        self.assertEqual(item[3], "直读")
        self.assertEqual(item[0]["resolved"][1]["bounds"]["x"], 29)

    def test_different_font_never_reuses_legacy_measurements(self):
        self.saved(measured=True)
        self.assertEqual(self.read()[3], "复用")
        item = local.plan(self.file, self.raw, self.doc, ["b"], {}, {"missing": "arial"})["b"]
        self.assertEqual(item[3], "直读")

    def test_changed_asset_same_name_invalidates_cache(self):
        self.node["fill"] = dict(type="image", url="tile.png")
        self.save()
        Image.new("RGB", (4, 5), "red").save(self.root / "tile.png")
        self.saved()
        self.assertEqual(self.read()[3], "复用")
        Image.new("RGB", (4, 5), "blue").save(self.root / "tile.png")
        self.assertEqual(self.read()[3], "直读")

    def test_bad_reference_and_unknown_legacy_preview(self):
        self.saved(measured=True)
        self.assertTrue(self.read()[1])
        Image.new("RGB", (80, 50), "blue").save(canvas.record(self.root, "V01", "Pen.png"))
        self.assertEqual(self.read()[3], "直读")
        path = canvas.record(self.root, "V01", "scene.json")
        old = local.load(path)
        del old["localProof"]
        path.write_text(json.dumps(old), "utf8")
        self.assertIsNone(self.read()[1])

    def test_material_damage_rebuilds_from_json(self):
        self.frame["fill"] = dict(type="gradient", gradientType="linear", rotation=220,
                                  colors=[dict(position=0, color="#fff"), dict(position=1, color="#123")])
        self.save()
        scene = self.saved()
        self.assertEqual(self.read()[3], "复用")
        (self.root / scene["nodes"][0]["art"]["media"]).write_bytes(b"bad")
        self.assertEqual(self.read()[3], "直读")

    def test_native_sync_evidence_requires_reopen_but_no_pen_png(self):
        self.saved()
        (self.root / "Pen_V01.aep").touch()
        for key in ("AE", "reopen"):
            Image.new("RGB", (80, 50)).save(canvas.record(self.root, "V01", key+".png"))
        self.assertTrue(canvas.verify(self.root, "b", "V01")[0]["localDirect"])
        self.assertTrue(versions.fingerprint(self.root, "V01"))
        self.assertFalse(canvas.record(self.root, "V01", "Pen.png").exists())
        Image.new("RGB", (80, 50), "red").save(canvas.record(self.root, "V01", "reopen.png"))
        with self.assertRaisesRegex(ValueError, "pixels"):
            canvas.verify(self.root, "b", "V01")

    def test_no_network_fallback_on_unsupported_layout(self):
        self.frame["layout"] = "unsupported-axis"
        self.save()
        with patch.object(batch, "handoff", return_value=[[0], [0], 0, []]) as driver:
            with self.assertRaisesRegex(ValueError, "未调用 Pen"):
                batch.run("batch", self.file, local=True)
            self.assertEqual(driver.call_count, 1)
        self.assertFalse(list(self.root.glob("Pen_Import_*")))
        with self.assertRaisesRegex(ValueError, "未调用 Pen"):
            canvas.run("sync", self.file, board="b", local=True)
        for raw in (b"binary", b"[]", b"\xff"):
            with self.assertRaisesRegex(ValueError, "未调用 Pen"):
                local.document(raw)

    def test_default_cli_and_old_panel_stay_local(self):
        for mode in ("canvas", "canvas-local", "canvas-measured"):
            for action in ("append", "batch", "sync"):
                fields = [action, str(self.file), "" if action == "batch" else "b", mode, "2.5"]
                if action != "sync":
                    fields += [""]*11 + ["", "boards"] + [""]*6 + ["actual"]
                args = panel.request("\n".join(fields).encode("utf-16-be").hex())
                self.assertEqual("--local" in args, mode != "canvas-measured")
                self.assertEqual("--measure" in args, mode == "canvas-measured")
        for module, action in ((batch, "batch"), (canvas, "sync")):
            with patch.object(module, "run", return_value={"status":"pass"}) as run, \
                    patch("sys.argv", ["test", action, str(self.file)]), patch("builtins.print"):
                self.assertEqual(module.main(), 0)
                self.assertTrue(run.call_args.kwargs["local"])

    @unittest.skipUnless(shutil.which("node"), "Node required for JSX test")
    def test_rejected_request_consumes_one_time_measurement(self):
        source = panel.panel_template()
        start = source.index("    function request(")
        code = source[start:source.index("    choose.onClick=", start)] + """
        const assert=require('node:assert/strict'), working=false, isCanvas=()=>true, tracked=()=>false;
        const doc={text:"a.pen",measureOnce:true},board={text:"b"},seconds={text:""},cfg={duration:2.5};
        const $={global:{}}, watch="w", app={project:{file:{},dirty:true}}, trim=s=>s.trim();
        const describe=()=>{},File=()=>({exists:true}),report=()=>{};
        let wired=false;
        request("sync");
        assert.equal(doc.measureOnce,false);
        """
        subprocess.run([shutil.which("node"), "-"], input=code, encoding="utf8", check=True)
