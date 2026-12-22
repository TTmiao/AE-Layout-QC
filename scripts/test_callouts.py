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
SCENE = r"""
function CompItem(){
    Object.assign(this,{time:.02,id:9,frameDuration:.04,width:960,height:540,duration:2,
        stack:[],selectedLayers:[],reads:0,layer(i){this.reads++;return this.stack[i-1];}});
    Object.defineProperty(this,"numLayers",{get(){return this.stack.length;}});
}
const comp=new CompItem(),app={project:{activeItem:comp,revision:1}};
function AVLayer(id,x=100,y=100,width=20,height=20){
    comp.stack.push(this);
    Object.assign(this,{id,index:comp.numLayers,comment:"",enabled:true,inPoint:0,outPoint:2,
        containingComp:comp,transform:{position:{},opacity:{valueAtTime:()=>100}},
        sourceRectAtTime:()=>({left:0,top:0,width,height}),sourcePointToComp:p=>[p[0]+x,p[1]+y]});
}
class ShapeLayer extends AVLayer {}
class TextLayer extends AVLayer {}
const keys=events=>({numKeys:events.length,keyTime:i=>events[i-1][0]*.04,keyValue:i=>events[i-1][1]});
const row=layer=>({layer,text:"部件",pin:[50,50],side:"auto"});
const options={size:24,frames:8,start:0,gap:3};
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

    def test_candidate_budget_is_not_a_proof_of_conflict(self):
        self.js(r"""
const f=frame(),bad=spec([-10,-10]);
assert.throws(()=>L.place([bad],[f],900,600,10),/均有冲突/);
bad.variants=Array(100).fill({pins:bad.pins});
assert.throws(()=>L.place([spec([250,200]),bad],[f],900,600,10),/6000.*未检查/);
assert.deepEqual(f.used,[]);
""")

    def test_products_and_explicit_protection(self):
        self.js(SCENE+r"""
let hull=new AVLayer(1,0,0,950,539),part=new ShapeLayer(2),label=new TextLayer(3);
let anchor=new AVLayer(4),skin=new ShapeLayer(5);
anchor.selected=anchor.nullLayer=true;skin.parent=anchor;skin.comment="PenArt|lamp|skin";
for(let name of ["adjustmentLayer","guideLayer","isTrackMatte","threeDLayer","nullLayer"])
    new AVLayer(10+comp.numLayers)[name]=true;
new ShapeLayer(21).comment="AEQC.Callout|leader|1|2";
new AVLayer(22).enabled=false;
new AVLayer(23).hasVideo=false;
assert.deepEqual(L.products(comp,false),[hull,part,skin]);
assert.equal(L.productBox(comp,hull,.3,false),null);
hull.selected=hull.locked=true;
assert.deepEqual(L.products(comp,true),[hull,skin]);
let big=L.productBox(comp,hull,.3,true),tiny=L.productBox(comp,part,.3,true);
let route=L.route([110,110],[200,110],34,20);
assert.equal(L.productHit(route,big,2,0),"label");
assert.equal(L.productHit(route,tiny,2,0),"");
assert.equal(L.productHit(route,tiny,9,0),"leader");
assert.equal(L.productHit({box:null,path:[]},tiny,9,0),"");
assert.equal(L.productBox(comp,part,2,false),null);
part.transform.opacity.valueAtTime=()=>0;
assert.equal(L.productBox(comp,part,.3,true),null);
part.transform.opacity.expressionError="broken";
assert.throws(()=>L.productBox(comp,part,.3,true),/透明度/);
""")

    def test_single_frame_pass_and_rotating_parent(self):
        self.js(SCENE+r"""
let part=new ShapeLayer(7),pivot=new AVLayer(8);
part.parent=pivot;
pivot.transform.rotation=keys([[12,-90],[14,90]]);
part.sourcePointToComp=p=>{
    let angle=Math.max(-1,Math.min(1,Math.round(comp.time/.04)-13))*Math.PI/2;
    return [100+150*Math.cos(angle)+p[0],200+150*Math.sin(angle)+p[1]];
};
let label=L.route([200,210],[260,210],40,24),hits=[];
let events=L.motionEvents([part],0,49,.04);
for(let t of events){
    comp.time=t;
    let b=L.productBox(comp,part,t,false);
    if(L.productHit(label,b,1,0))hits.push(Math.round(t/.04));
}
assert.deepEqual(hits,[13]);
part.transform.position={dimensionsSeparated:true};
part.transform.xPosition=keys([[0,0],[40,1500]]);
let clipped=L.motionEvents([part],16,25,.04).map(t=>Math.round(t/.04));
assert(clipped.every(f=>f>=16&&f<=25));assert(clipped.includes(17)&&clipped.includes(24));
let still=new ShapeLayer(9);
still.transform.position=keys([[0,[0,0]],[24000,[1,0]]]);still.outPoint=960;
assert(L.motionEvents([still],0,23999,.04).length<=3);
""")

    def test_layout_samples_individual_arrival_and_restores_time(self):
        self.js(SCENE+r"""
const t1=new ShapeLayer(1),t2=new ShapeLayer(2),moving=new AVLayer(3),frames=[],prev=comp.time;
moving.transform.position=keys([[20,[0,0]],[22,[200,100]]]);
moving.sourcePointToComp=p=>{frames.push(Math.round(comp.time/.04));return p;};
comp.layers={addText(){throw Error("done with measurements");}};
assert.throws(()=>L.run(comp,[row(t1),row(t2)],options,false),/done with measurements/);
for(let n of [0,3,8,11,20,21,22,49])assert(frames.includes(n));
assert.equal(comp.time,prev);
moving.sourcePointToComp=()=>{throw Error("unreadable");};
assert.throws(()=>L.run(comp,[row(t1)],options,false),/unreadable/);
assert.equal(comp.time,prev);
""")

    def test_preview_reuses_mapping_but_not_changing_input_or_geometry(self):
        self.js(SCENE+r"""
let target=new ShapeLayer(1),other=new AVLayer(2);
comp.selectedLayers=[target];
const test=L.preview(comp,comp.selectedLayers),rows=[row(target)];
assert.deepEqual(test(rows,options),L.inspect(comp,rows,options));
let old=comp.reads;
rows[0].text="调整";
assert.equal(test(rows,{...options,frames:5}).items[0].text,"调整");
assert.equal(comp.reads,old);
let measure=target.sourceRectAtTime;
target.sourceRectAtTime=()=>({height:0,width:0});
assert.throws(()=>test(rows,options),/边界/);
target.sourceRectAtTime=measure;comp.time=.40;
test(rows,{...options,start:comp.time});assert(comp.reads>old);
other.solo=true;app.project.revision++;
assert.throws(()=>test(rows,options),/独显/);
assert.throws(()=>L.run(comp,rows,options,false),/独显/);
other.solo=false;app.project.revision++;
assert.equal(test(rows,options).items.length,1);
comp.selectedLayers=[other];assert.throws(()=>test(rows,options),/选层/);
comp.selectedLayers=[target];app.project.activeItem=null;
assert.throws(()=>test(rows,options),/合成/);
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
