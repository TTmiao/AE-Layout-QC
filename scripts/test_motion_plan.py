"""Timing, preview rollback and saved composition sample semantics."""
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from PIL import Image
from pen_pixel_compare import review
import pen_shortcut

HERE = Path(__file__).resolve().parent
ENGINE = "\n".join((HERE/name).read_text("utf8") for name in ("text_motion.jsxinc", "motion_plan.jsxinc"))
FIXTURE = r"""
const assert=require("node:assert/strict");
const row=(index,name,text,size,other={})=>({index,name,text,size,first:0,last:299,...other});
const rows=[row(1,"label","km",26),row(2,"metric","1,240.5 km",44),
            row(3,"title / Main","产品设计",72),row(4,"副标题","READY",28)];
const opts={start:0,window:40,dt:1/30,gap:4,hold:45,style:"balanced",stack:false};
const plan=(list=rows,o={})=>QCSequence.schedule(list,{...opts,...o});
const pick=(r,s="balanced")=>QCSequence.recommendation(r,s);
"""


class Sequencing(unittest.TestCase):
    def js(self, test):
        if not shutil.which("node"):
            self.skipTest("Node.js required for ES3 scheduling")
        p = subprocess.run(["node", "-"], input=ENGINE+FIXTURE+test, text=True,
                           capture_output=True, encoding="utf-8", timeout=15)
        self.assertEqual(p.returncode, 0, p.stderr[-1600:])

    def test_host_embedding(self):
        panel = pen_shortcut.panel_source(HERE)
        self.assertEqual(panel.count("var QCSequence="), 1)
        self.assertIn("sequenceDialog(comp,layers)", panel)
        self.assertNotRegex(ENGINE, r"\b(?:var|function)\s+(?:short|int|class|long|native|static|enum|export)\b")

    def test_roles_and_durations(self):
        self.js(r"""
let p=plan();
assert.deepEqual(p.items.map(x=>x.pick.role),["title","subtitle","metric","label"]);
assert.deepEqual(p.items.map(x=>x.pick.kind),["tracking","blur","odometer","blur"]);
assert.deepEqual(p.items.map(x=>[x.begin,x.end]),[[0,28],[4,32],[8,36],[12,40]]);
assert.equal(p.hold,259);assert.equal(p.units,20);
assert.deepEqual(plan(rows,{stack:true}).items.map(x=>x.row.index),[1,2,3,4]);
""")

    def test_numeric_vs_product_names(self):
        self.js(r"""
assert.equal(pick(row(1,"data","C919",32)).kind,"rise");
assert.equal(pick(row(1,"model","AX-3",32),"tech").kind,"decode");
assert.equal(pick(row(1,"model","AX-3",32),"quiet").kind,"rise");
assert.equal(pick(row(1,"headline","A31",72),"focus").kind,"block");
for(const s of ["36%","−12,340.5 km","+90.0 km/h","120 万人次","100°C"])
    assert.equal(pick(row(1,"value",s,32)).kind,"odometer",s);
for(const s of ["12,34","v2.0","A320","8V-A","2.0\nm"])
    assert.notEqual(pick(row(1,"value",s,32)).kind,"odometer",s);
assert.equal(pick(rows[1],"quiet").kind,"blur");
""")

    def test_overrides_and_invalid_input(self):
        self.js(r"""
assert.equal(plan([{...rows[2],override:"marker"}]).items[0].option.kind,"marker");
assert.throws(()=>plan([{...rows[2],override:"odometer"}]));
for(const patch of [{start:-1},{window:2},{hold:260},{gap:61},{dt:0},{style:"x"},{window:3.5}])
    assert.throws(()=>plan(rows,patch));
assert.throws(()=>plan([]));assert.throws(()=>plan([...rows,rows[0]]));
assert.throws(()=>plan([{...rows[0],first:38}]));
""")

    def test_frame_budget_and_reflow(self):
        self.js(r"""
let many=Array.from({length:60},(_,i)=>row(i+1,"label",String(i),30));
for(const fps of [23.976,25,29.97,30,60]){
    const p=plan(many,{window:80,start:30,dt:1/fps});
    assert(p.compressed);assert(p.last===110);assert.equal(p.items.length,60);
    for(const x of p.items){
        assert(x.begin>=30&&x.end<=110);
        assert.equal(Math.round(x.option.start*fps),x.begin);
    }
}
const longer=rows.map(x=>x.index===3?{...x,text:"更长的标题换稿后应保持同一节拍"}:x);
assert.deepEqual(plan(longer).items.map(x=>x.end),plan().items.map(x=>x.end));
for(const window of [3,4,5])for(const x of plan(rows.slice(0,2),{window}).items)assert(x.option.frames>=3);
""")

    def test_late_and_disjoint_samples(self):
        self.js(r"""
const timed=(t,out=8)=>({enabled:true,text:{},motion:{range:[0,0,out,100],intro:{keys:["",[[0],[t]]]}}});
const sample=rows=>QCSequence.sample(rows,1/30,10);
assert.equal(sample([]).frame,90);
assert.equal(sample([timed(3.50000001)]).frame,105);
assert.equal(sample([timed(3.501)]).frame,106);
assert.equal(sample([{...timed(6),parked:true}]).frame,90);
assert.equal(sample([timed(1,2)]).frame,59);
assert.equal(sample([timed(1,2),timed(6)]).shared,false);
assert.equal(sample([{enabled:true,text:{},motion:{range:[0,5,9,100]}}]).frame,150);
assert.equal(sample([{enabled:true,text:{},motion:{range:[0,0,2,100]}}]).frame,59);
""")

    def test_atomic_rollback(self):
        self.js(r"""
let removed=[],created=0;
QCText.inspect=()=>true;
QCText.read=()=>({kind:"rise"});
QCText.apply=(comp,layer,o)=>{
    if(++created===2)throw Error("host refused second effect");
    layer.text.animator.numProperties=1;
    return {layer,helper:{remove(){removed.push("helper")}}};
};
function fixture(i){
    let animator=()=>({remove(){animator.numProperties--;removed.push("animator")}});
    animator.numProperties=0;
    return {text:{sourceText:{value:{text:"t"}},animator},index:i,
        property:()=>({property:()=>({remove(){removed.push("slider")}})})};
}
let layers=[fixture(1),fixture(2)],comp={layer:i=>layers[i-1]};
let p={items:layers.map(layer=>({row:{layer,index:layer.index,text:"t"},option:{kind:"rise"}}))};
assert.throws(()=>QCSequence.run(comp,p,false),/second/);
assert.deepEqual(removed,["helper","animator","slider"]);
assert.equal(layers[0].text.animator.numProperties,0);
created=0;removed=[];
comp.duplicate=()=>({...comp,layer:i=>fixture(i),remove:()=>removed.push("copy")});
assert.throws(()=>QCSequence.run(comp,p,true),/second/);assert.deepEqual(removed,["copy"]);
""")

    def test_time_in_wipe_and_data(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            Image.new("RGB", (48, 48)).save(p/"a.png")
            scene = dict(width=48, height=48, revision="V03", board="test")
            page = p/"test.html"
            review(p/"a.png", p/"a.png", page, scene, sample={"seconds": 3.5, "shared": False})
            html = page.read_text("utf8")
            self.assertIn("3.500 秒", html)
            self.assertIn("After Effects at 3.500s", html)
            self.assertNotIn("03.00 s", html)
            self.assertIn("分段验收", html)
            self.assertEqual(json.loads(page.with_suffix(".json").read_text("utf8"))["seconds"], 3.5)


if __name__ == "__main__":
    unittest.main()
