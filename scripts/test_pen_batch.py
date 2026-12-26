"""Offline checks for clean-project appends and composition routing."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pen_batch as batch


class ImportBoards(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.project = self.root / "prior.aep"
        self.project.write_bytes(b"original")
        self.doc = dict(children=[dict(type="page", children=[
            dict(type="frame", id="A", children=[dict(type="frame", id="nested")]),
            dict(type="frame", id="B")])])
        self.source = self.root / "layout.pen"
        self.source.write_text(json.dumps(self.doc), "utf-8")
        env = patch.dict(os.environ, {"PENQC_TICKET": ""})
        env.start()
        self.addCleanup(env.stop)

    def test_top_level_only_and_selected_board(self):
        self.assertEqual(batch.selected(self.doc, "batch", None), ["A", "B"])
        self.assertEqual(batch.selected(self.doc, "append", "B"), ["B"])
        for action, board in (("append", ""), ("append", "nested"), ("batch", "A")):
            with self.assertRaises(ValueError):
                batch.selected(self.doc, action, board)

    def test_target_guard(self):
        custom = dict(comp_name="My #1", width="1280", height="720", fps="23.976", seconds="8")
        self.assertEqual(batch.options("", "new", **custom)[1]["fps"], 23.976)
        for bad in (dict(width="3"), dict(height="4.5"), dict(fps="nan"), dict(seconds="0.01"),
                    dict(seconds="10801"), dict(comp_name="a\nb"), dict(comp_id="4")):
            with self.assertRaises(ValueError):
                batch.options("", "new", **{**custom, **bad})
        with self.assertRaises(ValueError):
            batch.options("", "existing", comp_id="1")
        with self.assertRaises(ValueError):
            batch.options(str(self.project), "existing", comp_id="-1")
        with self.assertRaises(ValueError):
            batch.options("", "boards", fit="contain")

    def test_existing_layers_skip_capture_and_save(self):
        with patch.object(batch, "handoff", return_value=[[4, 5], [12, 13], 2, [12, 13]]) as run:
            result = batch.run("batch", self.source, project=str(self.project), destination="existing", comp_id="2")
        self.assertEqual(result["status"], "unchanged")
        self.assertEqual(run.call_count, 1)
        self.assertFalse(list(self.root.glob("Pen_Import_*")))

    def test_assembly_does_not_consume_or_replace_single_board_revisions(self):
        for name in ("Pen_V01.aep", "Pen_Import_001"):
            (self.root / name).write_bytes(b"keep")
        first = [[4, 5], [12, 0], 2, [12, 8]]
        final = [[4, 5], [12, 13], 2, [13, 12, 8]]
        calls = []

        def driver(lane, lease, stage, prior, cfg, keys, **kw):
            calls.append(stage)
            if stage == "probe":
                return first
            if stage == "build":
                self.assertEqual(prior, self.project)
                self.assertEqual(kw["expected"], first)
                self.assertEqual(kw["parts"], [])
                kw["output"].write_bytes(b"copy")
            else:
                self.assertEqual(prior, kw["output"])
                self.assertEqual(kw["expected"], final)
            return final

        with patch.object(batch, "handoff", driver), patch.object(batch, "setup_pen") as setup:
            result = batch.run("batch", self.source, project=str(self.project), destination="existing", comp_id="2")
        setup.assert_not_called()
        self.assertEqual(calls, ["probe", "build", "verify"])
        self.assertEqual(Path(result["project"]).name, "Pen_Import_002.aep")
        self.assertEqual(self.project.read_bytes(), b"original")
        self.assertEqual(batch.host.reserve(self.root), "V02")
        self.assertFalse(list((self.root / "核验").glob("canvas-*.json")))

    def test_wake_once_then_probe_only_until_connected(self):
        pending = dict(status="pending", mcp="failed")
        ready = dict(status="connected", mcp="connected")
        with patch.object(batch, "setup_pen", side_effect=[pending, ready]) as setup, patch.object(batch.time, "sleep"):
            batch.ensure_pen("selected")
        self.assertEqual([call.kwargs for call in setup.call_args_list], [
            dict(install=False, launch=True, verify=True, server="selected"),
            dict(install=False, launch=False, verify=True, server="selected"),
        ])

    def test_disconnected_pen_stops_before_creating_a_project_or_capturing(self):
        for status, mcp in (("missing", "unchecked"), ("ambiguous", "ambiguous"), ("blocked", "unchecked"),
                            ("pending", "handshake"), ("pending", "failed"), ("pending", "missing")):
            with self.subTest(status=status, mcp=mcp), patch.object(batch, "handoff", return_value=[
                    [0, 0], [0, 0], 0, []]) as driver, patch.object(batch, "setup_pen",
                    return_value=dict(status=status, mcp=mcp)) as setup, patch.object(batch.time, "sleep"), \
                    patch.object(batch, "capture") as capture, self.assertRaisesRegex(RuntimeError, "Pen"):
                batch.run("batch", self.source)
            self.assertEqual(driver.call_count, 1)
            self.assertFalse(setup.call_args_list[0].kwargs["install"])
            capture.assert_not_called()
            self.assertFalse(list(self.root.glob("Pen_Import_*")))

    def test_append_checks_pen_before_capture_and_reports_connection_loss(self):
        with patch.object(batch, "handoff", return_value=[[0], [0], 0, []]) as driver, \
                patch.object(batch, "setup_pen", return_value=dict(status="connected", mcp="connected")) as setup, \
                patch.object(batch, "capture", side_effect=RuntimeError("Pen MCP request failed during tools/call")), \
                self.assertRaisesRegex(RuntimeError, "Pen 读取画板 A 失败"):
            batch.run("append", self.source, board="A")
        setup.assert_called_once_with(install=False, launch=True, verify=True, server=None)
        self.assertEqual(driver.call_count, 1)
        self.assertEqual(list(self.root.rglob("*.aep")), [self.project])

    def test_no_success_record_on_failed_readback(self):
        def fail(lane, lease, stage, prior, cfg, keys, **kw):
            if stage == "probe":
                return [[1], [0], 0, []]
            if stage == "build":
                kw["output"].write_bytes(b"candidate")
                return [[1], [8], 2, [8]]
            return [[1], [9], 2, [9]]

        with patch.object(batch, "handoff", fail), self.assertRaisesRegex(RuntimeError, "未通过核验"):
            batch.run("append", self.source, board="A", project=str(self.project), destination="new",
                      comp_name="Main", width="640", height="360", fps="30", seconds="4")
        self.assertFalse(list(self.root.rglob("import.json")))
        self.assertEqual(self.project.read_bytes(), b"original")

    def test_collection_requires_exact_project_and_idle_handoff(self):
        source = batch.host.wrapper(("lease", "nonce", {"aePID": 42}), self.project, None,
                                    "job", "reply", "collection")
        self.assertLess(source.index("system.callSystem"), source.index("$.evalFile"))
        self.assertLess(source.index("!!prior===!!p.file"), source.index("app.open(prior)"))
        self.assertIn("app.scheduleTask", source)
        self.assertIn("isCurrent())finish('DONE')", source)

    @unittest.skipUnless(shutil.which("node"), "Node required for AE simulation")
    def test_copy_before_edit_duplicate_and_template_protection(self):
        data = dict(stage="build", options=dict(mode="existing", fit="contain"), keys=["A", "B"],
                    parts=[], targetId=7, reply="reply", output="copy", expected="[[1,2],[11,0],7,[11,10]]")
        code = r"""
const assert=require('node:assert/strict'), vm=require('node:vm');
function test(conflict,duplicate,fail){
    let output="",events=[];
    function File(path){
        return {fsName:path,open(){return true;},write(x){output=x;},close(){}};
    }
    class AVLayer {
        constructor(id,source){
            this.id=id;this.source=source;
            this.transform={position:{setValue:v=>this.pos=v},scale:{setValue:v=>this.scale=v}};
        }
    }
    class CompItem {
        constructor(id,key){
            this.id=id;this.comment=key?"PenQC."+key:"";this.pixelAspect=1;
            this.width=key?400:800;this.height=key?300:900;this.duration=10;
            this.layers=[{comment:"PenArt|"+key+"|node"},{comment:"PenArt|"+key+"|base"}];
        }
        get numLayers(){return this.layers.length;}
        layer(i){return this.layers[i-1];}
    }
    const a=new CompItem(1,"A"),b=new CompItem(2,"B"),dest=new CompItem(7,"");
    const items=[a,b,dest];
    if(conflict)b.layers=[];
    if(duplicate)items.push(new CompItem(3,"A"));
    dest.layers=[new AVLayer(11,a),new AVLayer(10,null)];
    dest.layers.add=function(c){
        events.push("edit");
        if(fail)throw Error("simulated failure");
        this.unshift(new AVLayer(12,c));return this[0];
    };
    const P={numItems:items.length,item:i=>items[i-1],file:File("prior"),
        save(file){if(file)this.file=file;events.push("save "+this.file.fsName);}};
    const app={project:P,beginUndoGroup(){},endUndoGroup(){}};
    vm.runInNewContext(SOURCE,{File,app,CompItem,AVLayer,$:{global:{PenQCLease:()=>true}}});
    if(conflict||duplicate){assert.match(output,/ERROR/);assert.deepEqual(events,[]);return;}
    if(fail){assert.match(output,/simulated failure/);assert.equal(P.file.fsName,"copy");return;}
    assert.deepEqual(events,["save copy","edit","save copy"]);
    assert.deepEqual(JSON.parse(output),[[1,2],[11,12],7,[12,11,10]]);
    assert.deepEqual([...dest.layers[0].pos],[400,450]);
    assert.deepEqual([...dest.layers[0].scale],[200,200]);
}
test(false,false,false);test(true,false,false);test(false,true,false);test(false,false,true);
"""
        subprocess.run(["node", "-"], input=code.replace("SOURCE", json.dumps(batch.script(data))),
                       encoding="utf-8", check=True)


if __name__ == "__main__":
    unittest.main()
