"""The layer link and routing math are also used by native AE preview."""
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from callout_demo import diagram, example
from pen_canvas import inspect_result
from pen_shortcut import panel_source

HERE = Path(__file__).resolve().parent
ENGINE = (HERE / "callouts.jsxinc").read_text("utf-8")
HOST = r"""
const assert=require("node:assert/strict"), L=QCLinks;
const frame=(boxes=[],used=[],time=0)=>({boxes,used,time});
const spec=(pin,side="auto")=>({pins:[pin],side,w:92,h:34});
const hit=(a,b,text=false,pad=0)=>L.problem(a,frame([{box:b,text}]),[0,0,500,500],pad);
"""


class Callouts(unittest.TestCase):
    def js(self, code):
        if not shutil.which("node"):
            self.skipTest("Requires Node.js to run routing fixtures")
        res = subprocess.run(["node", "-"], input=ENGINE+HOST+code, text=True, encoding="utf8",
                             capture_output=True, timeout=15)
        self.assertEqual(res.returncode, 0, res.stderr[-1600:])

    def test_embedded_once(self):
        p = panel_source(HERE)
        self.assertEqual(p.count("var QCLinks="), 1)
        self.assertIn("calloutDialog(c,c.selectedLayers)",p)
        self.assertNotIn("app.project.save", ENGINE)
        self.assertNotIn("eval(", ENGINE)

    def test_cross_and_touch(self):
        self.js(r"""
assert(L.cross([0,0],[3,3],[2,0],[0,2]));
assert(L.cross([1,1],[2,2],[2,2],[3,5]));
assert(L.cross([1,1],[5,1],[2,1],[3,1]));
assert(!L.cross([0,0],[1,0],[2,0],[3,0]));
assert(!L.cross([1,1],[1,1],[2,2],[3,3]));
assert(L.intersects([[0,40],[100,40]],[48,36,70,52]));
""")

    def test_tip_does_not_exempt_other_products(self):
        self.js(r"""
let a=L.route([100,100],[250,100],40,22);
assert.equal(hit(a,[110,95,132,106],false,10),"leader");
assert.equal(hit(a,[85,95,96,106],false,10),"");
assert.equal(hit(a,[91,91,109,109],true),"leader");
assert.equal(hit(a,[91,91,109,109]),"");
assert.equal(hit(a,[260,90,310,97]),"label");
assert.equal(hit(L.route([100,100],[11,12],40,22),[200,20,300,200]),"edge");
""")

    def test_planner_checks_motion_and_reserved_space(self):
        self.js(r"""
let frames=[frame(),frame([],[],3)],ok={...spec([620,320]),pins:[[620,320],[200,320]]};
let [delta]=L.place([ok],frames,960,540,35);
assert(Math.abs(delta[0])>=88);assert(frames.every(x=>x.used.length===0));
let bad={...ok,pins:[[620,320],[935,320]]};
assert.throws(()=>L.place([bad],frames,960,540,35));
let earlier=frame(),late=frame([{box:[0,0,960,540]}],[],6);
assert.equal(L.place([{...ok,until:3}], [earlier,late],960,540,35).length,1);
assert.equal(late.used.length,0);
""")

    def test_two_labels_and_existing_paths(self):
        self.js(r"""
let pins=[[250,210],[352,298],[420,200]],scene=frame();
let shifts=L.place(pins.map(p=>spec(p)),[scene],810,550,22);
const rs=shifts.map(([x,y],i)=>L.route(pins[i],[pins[i][0]+x,pins[i][1]+y],92,34));
assert(!L.clash(rs[0],rs[1],3));assert(!L.clash(rs[0],rs[2],3));assert(!L.clash(rs[1],rs[2],3));
assert.equal(L.problem(rs[0],frame([],rs),[20,20,790,530],3),"cross");
assert.throws(()=>L.place([spec([60,100],"left")],[frame()],810,550,22));
""")

    def test_alternate_pin(self):
        self.js(r"""
let item={...spec([350,230],"left"),variants:[
   {pin:[50,50],pins:[[350,230]]},{pin:[0,50],pins:[[310,230]]}]};
const fixed=frame([{box:[318,10,342,505]}]);
L.place([item],[fixed],900,520,10);
assert.deepEqual(item.pin,[0,50]);
assert.equal(L.number(9),"09");assert.equal(L.number(56),"56");
assert.throws(()=>L.content("a\nb"));assert.throws(()=>L.content(" "));
assert.equal(L.content("  观测口  "),"观测口");
""")

    def test_read_pin_at_each_time(self):
        self.js(r"""
const pair={number:1,pinControl:{valueAtTime:(t,pre)=>[t*50,50]}};
assert.deepEqual(L.pinValue(pair,1),[50,50]);
assert.deepEqual(L.pinValue(pair,2),[100,50]);
assert.throws(()=>L.pinValue(pair,3));
""")

    def test_example_identity(self):
        def flatten(n):
            yield n
            for child in n.get("children", []):
                yield from flatten(child)
        a,b = [list(flatten(diagram(v)["children"][0])) for v in (0,1)]
        ids = {x["id"] for x in a}
        self.assertEqual(len(ids), len(a))
        self.assertTrue({"Lens", "Pilot", "Power", "Channel"} <= ids)
        self.assertEqual({x["id"] for x in b}-ids, {"Revision"})
        with TemporaryDirectory() as t:
            dst = Path(t)/"sample"
            example(dst)
            self.assertEqual(json.loads((dst/"instrument-2.pen").read_text("utf-8")), diagram(True))
            with self.assertRaises(FileExistsError):
                example(dst)

    def test_link_proof_cannot_disappear(self):
        scene = dict(revision="V01",source="p",nodes=[])
        record = dict(scene,users=[],usersBefore=[],before=[],board=1,layers=[],
                      calloutsBefore=[{"target":10}],callouts=[{"target":10}])
        inspect_result(scene, record, record)
        with self.assertRaises(ValueError):
            inspect_result(scene, record, dict(record,callouts=[]))
        lost=dict(record,calloutsBefore=[])
        with self.assertRaises(ValueError):
            inspect_result(scene, lost, lost)


if __name__ == "__main__":
    unittest.main()
