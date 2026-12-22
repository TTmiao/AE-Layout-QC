"""Offline regression tests. Real AE and Pen are tested separately."""

import shutil
import subprocess
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pen_canvas as canvas
import pen_shortcut as shortcut
from pen_capture import board_nodes, check_assets
from pen_scene import center, changes, compile_scene, paint, revision_plan
from pen_studio_demo import example, poster


def sample():
    def n(i, typ, x, y, w, h, parent=None, **options):
        return dict(type=typ, id=i, parent=parent, bounds=dict(x=x, y=y, width=w, height=h), **options)

    return dict(
        board="b",
        source="sample",
        revision="V01",
        assets={},
        nodes=[
            n("b", "frame", 400, 50, 900, 720, fill="#abc"),
            n("c", "group", 200, 0, 200, 200, "b"),
            n(
                "t",
                "text",
                40,
                30,
                80,
                48,
                "c",
                fontSize=36,
                fontFamily="Microsoft YaHei",
                content="练习",
                fill="#F0F0F080",
            ),
            n("d", "ellipse", 20, 70, 60, 60, "b", fill="#217", opacity=0.4),
        ],
    )


class FreeArtboard(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node.js required for ES3 review")
    def test_ae_review_captures_manual_motion_and_partial_effects(self):
        source = Path(__file__).with_name("pen_canvas.jsxinc").read_text("utf8")
        self.assertIn("review:reviewEvidence()", source)
        functions = source[source.index("function string("):source.index("function near(")]
        functions += source[source.index("function ease("):source.index("function userFx(")]
        functions += source[source.index("function reviewEvidence("):source.index("function audit()")]
        scenario = r"""
const assert=require("node:assert/strict"), PropertyType={PROPERTY:1};
const PropertyValueType={NO_VALUE:2,CUSTOM_VALUE:3},time=3,helpers={":9":true},owned="PenArt|";
function ensure(ok,msg){if(!ok)throw Error(msg);}
function group(name,parts) {
    return {name,matchName:name,numProperties:parts.length,canSetEnabled:true,enabled:true,
        property:k=>typeof k==="string"?parts.find(p=>p.matchName===k):parts[k-1]};
}
function param(name,n) {
    return {name,matchName:name,propertyType:1,numKeys:0,canSetExpression:true,expression:"",
        valueAtTime(t,pre){assert.equal(pre,true);return n;}};
}
const pos=Object.assign(param("ADBE Position",[0,0]),{numKeys:1,keyTime:()=>0.4,
    keyValue:()=>[0,42],keyInInterpolationType:()=>"linear",keyOutInterpolationType:()=>"bezier",
    keyInTemporalEase:()=>[],keyOutTemporalEase:()=>[{speed:14,influence:73}],
    keyLabel:()=>0,keyTemporalContinuous:()=>false,keyTemporalAutoBezier:()=>false});
const opacity=Object.assign(param("ADBE Opacity",75),{expression:"time * 3",expressionEnabled:true});
const t=group("ADBE Transform Group",[pos,opacity]),a=group("slider",[param("v",4)]),
      b=group("slider",[param("v",6)]),custom=Object.assign(param("custom",0),{propertyValueType:3});
function layer(id,comment,fx){
    return {id,comment,name:"Layer",parent:{id:12},enabled:true,effectsActive:true,threeDLayer:false,transform:t,
        startTime:-1,inPoint:0,outPoint:8,stretch:90,property:key=>key===t.name?t:group("fx",fx)};
}
const layers=[layer(7,"",[group("mixed",[custom,param("broken",NaN),param("valid",8)])]),
              layer(8,"PenArt|hero|node",[group("Pen.blur",[]),a,b]),layer(9,"",[]),
              layer(10,"PenArt|hero|base",[])];
const comp={numLayers:layers.length,layer:i=>layers[i-1]};
const report=JSON.parse(string(reviewEvidence()));
assert.equal(report.schema,1);
assert.equal(report.layers.length,2);
const [user,node]=report.layers;
assert.equal(user.id,7);assert.equal(user.role,"user");assert.equal(user.parent,12);
assert.deepEqual(user.range,[-1,0,8,90]);
const position=user.transform.find(p=>p.type===pos.matchName);
assert.equal(position.timing[1][0][0],0.4);
assert.deepEqual(position.timing[1][0][5],[[14,73]]);
const alpha=user.transform.find(p=>p.type===opacity.matchName);
assert.deepEqual(alpha.expression,[true,"time * 3"]);assert.equal(alpha.timing[1],75);
assert.equal(node.node,"hero");assert.equal(node.role,"node");
assert.deepEqual(node.effects.map(p=>p.parts[0].timing[1]),[4,6]);
assert.equal(user.effects[0].parts[2].timing[1],8);
assert.ok(report.unreadable.some(s=>s.includes("custom")));
assert.ok(report.unreadable.some(s=>s.includes("broken")));
assert.equal(user.effectsActive,true);assert.equal(node.effectsActive,true);
layers[0].effectsActive=false;layers[1].effectsActive=false;
const muted=JSON.parse(string(reviewEvidence()));
for(const layer of muted.layers)assert.equal(layer.effectsActive,false);
assert.deepEqual(muted.layers[1].effects,node.effects);
Object.defineProperty(layers[1],"effectsActive",{get(){throw Error("hidden");}});
const hidden=JSON.parse(string(reviewEvidence()));
assert.equal(hidden.layers[1].effectsActive,undefined);
assert.ok(hidden.unreadable.some(s=>s.includes("#8")&&s.includes("效果总开关")));
assert.deepEqual(hidden.layers[1].effects,node.effects);
layers[1]=layer(8,"PenArt|hero|node",[group("Pen.blur",[])]);
const reserved=JSON.parse(string(reviewEvidence())).layers[1];
assert.equal(reserved.effectsActive,true);assert.deepEqual(reserved.effects,[]);
"""
        proc = subprocess.run(["node", "-"], input=functions + scenario, timeout=15,
                              capture_output=True, text=True, encoding="utf8")
        self.assertEqual(proc.returncode, 0, proc.stderr[-1400:])

    def test_measured_positions_are_local(self):
        scene = compile_scene(sample())
        root, box, text, dot = scene["nodes"]
        self.assertEqual(root["pos"], [450, 360])
        self.assertEqual(box["pos"], [-150, -260])
        self.assertEqual(text["pos"], [-20, -46])
        self.assertEqual(text["face"]["post"], "MicrosoftYaHei")
        self.assertAlmostEqual(text["opacity"], 100 * 128 / 255)
        self.assertEqual(dot["kind"], "ellipse")
        self.assertEqual(dot["opacity"], 40)

    def test_ccw_about_upper_left(self):
        p = center(dict(x=50, y=100, width=80, height=100), -90, dict(width=200, height=120))
        for c in p:
            self.assertAlmostEqual(c, 0)

    def test_color_contract(self):
        self.assertEqual(paint("#abc8", "pin"), "AABBCC88")
        self.assertEqual(paint("#fed", "pin"), "FFEEDDFF")
        self.assertIsNone(paint([dict(enabled=False)], "pin"))
        for v in ["red", "#FFFFF", "$unresolved", ["#000", "#111"]]:
            with self.assertRaises(ValueError):
                paint(v, "pin")

    def test_unsafe_or_invalid_scene(self):
        for key, val in (
            ("id", "b"),
            ("id", "x|base"),
            ("parent", "absent"),
            ("bounds", dict(x=float("nan"), y=0, width=2, height=2)),
            ("fontSize", -1),
            ("opacity", 1.2),
            ("content", [{"text": "x"}]),
        ):
            s = sample()
            s["nodes"][2][key] = val
            with self.subTest(key=key), self.assertRaises(ValueError):
                compile_scene(s)

    def test_archive_and_restore(self):
        s = sample()
        full = compile_scene(s)
        s["nodes"].pop()
        short = compile_scene(s)
        deleted = revision_plan(short, full)
        self.assertEqual(deleted["parked"][0]["id"], "d")
        back = revision_plan(full, short, deleted["parked"])
        self.assertEqual(back, dict(added=[], restore=["d"], parked=[]))

    def test_type_change_requires_new_identity(self):
        old = compile_scene(sample())
        new = deepcopy(old)
        new["nodes"][-1]["kind"] = "text"
        with self.assertRaises(ValueError):
            revision_plan(new, old)

    def test_name_never_establishes_identity(self):
        first = sample()["nodes"]
        after = deepcopy(first)
        first[2]["name"] = after[2]["name"] = "Equal"
        after[2]["id"] = "copy"
        self.assertEqual(
            changes(first, after), dict(added=["copy"], removed=["t"], moved=[], changed=[])
        )

    def test_poster_has_real_image_and_two_versions(self):
        with TemporaryDirectory() as tmp:
            root = example(Path(tmp).resolve() / "studio")
            with self.assertRaises(FileExistsError):
                example(root)
            scenes = []
            for i in range(2):
                tree = canvas.load(root / f"poster-{i}.pen")
                _, nodes = board_nodes(tree, None)
                scenes.append(list(nodes.values()))
                check_assets(tree, root, {})
            self.assertEqual(changes(*scenes)["removed"], ["Mark"])
            self.assertIn("Headline", changes(*scenes)["moved"])
            with self.assertRaises(ValueError):
                check_assets(dict(type="script"), root)
            with self.assertRaises(ValueError):
                check_assets(dict(url="../escape.png"), root)

    def test_media_is_immutable(self):
        with TemporaryDirectory() as tmp:
            root = example(Path(tmp).resolve() / "media")
            scene = dict(nodes=[dict(kind="image", url="signal-0.png")])
            n = scene["nodes"][0]
            data = (root / n["url"]).read_bytes()
            n["checksum"] = canvas.hashlib.sha256(data).hexdigest()
            canvas.freeze_assets(root, scene)
            (root / n["url"]).write_bytes(b"modified")
            with self.assertRaises(ValueError):
                canvas.freeze_assets(root, scene)
            self.assertEqual((root / n["media"]).read_bytes(), data)

    def test_generated_job_does_not_evaluate_document(self):
        scene = compile_scene(sample())
        scene["nodes"][2]["text"] = '中文"\n#include "./x"\n\\'
        with TemporaryDirectory() as tmp:
            job = canvas.make_job(Path(tmp).resolve(), scene, None, None, {}, False)
            source = job.read_text("ascii")
            self.assertNotIn("#include", source)
            self.assertIn(r"\u0023include", source)
            self.assertNotIn("eval(", source)

    def test_reopen_and_keyframe_drift(self):
        s = dict(
            nodes=[dict(id="u", kind="ellipse", parent=None, pos=[5, 8], angle=0, opacity=100)],
            revision="V01",
            source="sha",
        )
        row = dict(
            id="u",
            parked=False,
            layer=7,
            base=6,
            parent=None,
            pos=[5, 8],
            angle=0,
            opacity=100,
            motion=[0.8, 33],
        )
        first = dict(
            revision="V01",
            board=4,
            source="sha",
            users=[],
            usersBefore=[],
            before=[deepcopy(row)],
            layers=[row],
        )
        canvas.inspect_result(s, first, first)
        read = deepcopy(first)
        read["layers"][0]["pos"][1] += 1
        with self.assertRaises(ValueError):
            canvas.inspect_result(s, first, read)
        first["layers"][0]["motion"][0] = 0.9
        with self.assertRaises(ValueError):
            canvas.inspect_result(s, first, first)

    def test_one_panel_routes_both_workflows(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp).resolve() / "画板.pen"
            path.write_text("{}", encoding="utf8")
            args = shortcut.command("sync", path, "b", "canvas", 2.5)
            self.assertIn("pen_canvas.py", args[4])
            self.assertNotIn("--duration", args)
            self.assertIn("pen_sync.py", shortcut.command("sync", path, "b", "smart", 2.5)[4])

    def test_empty_status_does_not_create_history(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            doc = root / "shape.pen"
            doc.write_text(canvas.json.dumps(poster(0)), encoding="utf8")
            self.assertIsNone(canvas.run("status", doc)["revision"])
            self.assertEqual(list(root.iterdir()), [doc])

    def test_reject_stale_source_before_dispatch(self):
        with TemporaryDirectory() as tmp:
            root = example(Path(tmp).resolve() / "studio")
            doc = root / "poster-0.pen"
            data = dict(board="Waveform", source="wrong")

            def stale(path, rev, *args):
                layout = canvas.host.layout_path(path.parent, rev)
                layout.write_text(canvas.json.dumps(data), encoding="utf8")
                return layout

            with (
                patch.object(canvas, "capture", stale),
                self.assertRaisesRegex(ValueError, "Source changed"),
            ):
                canvas.run("sync", doc, driver=lambda *a: self.fail("should not reach AE"))
            self.assertFalse(list(root.glob("核验/canvas-*.json")))


if __name__ == "__main__":
    unittest.main()
