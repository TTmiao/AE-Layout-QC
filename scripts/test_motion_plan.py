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
HOST = r"""
let visits=0,reads=0,measurements=0;
class CompItem {
    constructor(n,m) {
        Object.assign(this,{frameDuration:1/30,duration:10,width:1920,height:1080,time:0,id:7,numLayers:n});
        this.stack=Array.from({length:n},(_,i)=>i<m?new TextLayer(this,i+1):{id:i+1});
        this.selectedLayers=this.stack.slice(0,m);
    }
    layer(i){visits++;return this.stack[i-1]}
}
class TextLayer {
    constructor(c,i){
        this.doc={text:"sample "+i,pointText:true,fontSize:30};
        const doc=this.doc;
        Object.assign(this,{id:i,index:i,name:"body / "+i,enabled:true,stretch:100,inPoint:0,outPoint:10,
            containingComp:c,text:{sourceText:{get value(){reads++;return doc}},
            animator:{numProperties:0,canAddProperty:()=>true}}});
    }
    property(){return {property:()=>null,numProperties:0,canAddProperty:()=>true}}
    sourceRectAtTime(){measurements++;return {width:115,height:26}}
}
const app={project:{revision:1}};
const summary=p=>p.items.map(x=>[x.begin,x.end,x.pick,x.option,x.row.index,x.row.text]);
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

    def test_static_preview_reuses_only_one_valid_measurement_per_layer(self):
        self.js(HOST + r"""
for (const [n,m] of [[100,10],[500,64]]) {
    const c=app.project.activeItem=new CompItem(n,m),layers=c.selectedLayers;
    const preview=QCSequence.preview(c,layers);
    visits=reads=measurements=0;
    const first=preview(opts,[]);
    assert.deepEqual([visits,reads,measurements],[n,m,m]);
    first.items[0].row.text="must not mutate snapshot";
    const plans=[];
    for(let i=0;i<16;i++){
        const o={...opts,window:40+i,stack:i%2===1,style:QCSequence.styles[i%4]};
        const choices=i%3===1?["marker"]:[];
        plans.push([o,choices,summary(preview(o,choices))]);
    }
    assert.deepEqual([visits,reads,measurements],[n,m,m]);
    for(const [o,choices,saved] of plans) {
        assert.deepEqual(saved,summary(QCSequence.plan(c,layers,o,choices)));
    }
}
""")

    def test_preview_refreshes_context_and_rechecks_before_writing(self):
        self.js(HOST + r"""
const c=app.project.activeItem=new CompItem(100,10),layers=c.selectedLayers;
const preview=QCSequence.preview(c,layers),initial=preview(opts);
c.time=1;preview({...opts,start:30});assert.equal(measurements,20);
assert.throws(()=>QCSequence.run(c,initial,false),/播放头/);
c.time=0;
const before=preview(opts);
app.project.revision++;c.stack[99].solo=true;
assert.throws(()=>preview(opts),/独显/);
assert.throws(()=>QCSequence.run(c,before,false),/重新预览/);
c.stack[99].solo=false;app.project.revision++;preview(opts);
layers[0].text.sourceText.expression="time";app.project.revision++;
assert.throws(()=>preview(opts),/源文本动画/);
delete layers[0].text.sourceText.expression;app.project.revision++;
layers[0].doc.text="new";assert.equal(preview(opts).items[0].row.text,"new");
c.selectedLayers=layers.slice(1);assert.throws(()=>preview(opts),/选择已变/);
c.selectedLayers=layers;preview(opts);
app.project.activeItem={id:125};assert.throws(()=>preview(opts),/合成已切换/);
app.project.activeItem=c;
let writes=0;
QCText.apply=()=>{writes++;throw Error("unexpected write")};
const checked=preview(opts);
layers[9].locked=true; // Even a missed revision must not bypass the final inspection.
assert.throws(()=>QCSequence.run(c,checked,false),/未锁定/);
assert.equal(writes,0);
""")

    def test_preview_preserves_fractional_edges_and_invalid_options(self):
        self.js(HOST + r"""
const c=app.project.activeItem=new CompItem(4,1),layers=c.selectedLayers;
layers[0].outPoint=1.01;
const preview=QCSequence.preview(c,layers),o={...opts,window:29,hold:0};
preview(o);
assert.throws(()=>preview({...o,window:30}),/合成范围/);
assert.throws(()=>QCSequence.plan(c,layers,{...o,window:30}),/合成范围/);
assert.throws(()=>preview({...o,window:1}),/帧数/);
assert.throws(()=>preview({...o,dt:1/60}),/帧率/);
assert.throws(()=>preview(o,["unsupported"]));
delete app.project.revision;
measurements=0;preview(o);const unversioned=preview(o);assert.equal(measurements,2);
c.time=.5;
assert.throws(()=>QCSequence.run(c,unversioned,false),/播放头/);
""")

    def test_burst_preview_flushes_latest_input_on_commit(self):
        panel = pen_shortcut.panel_template()
        binding = panel[panel.index("    function previewFields("):panel.index("    function calloutDialog(")]
        self.js(binding + r"""
let now=500,checked=[],x={text:"10"},y={text:"20"},hint={};
Date.prototype.getTime=()=>now;
const flush=previewFields([x,y],()=>checked.push([x.text,y.text]),hint);
x.onChanging();now+=10;x.text="100";x.onChanging();
now+=10;y.text="3";y.onChanging();assert.equal(checked.length,1);
y.onChange();assert.deepEqual(checked,[["10","20"],["100","3"]]);
x.text="42";x.onChanging();flush();flush();x.onChange();
assert.deepEqual(checked[2],["42","3"]);assert.equal(checked.length,3);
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
