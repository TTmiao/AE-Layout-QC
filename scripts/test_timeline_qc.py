"""Exercise the embedded ES3 code with deterministic host geometry and hostile labels."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

from layout_knowledge import RULES
import pen_shortcut

HERE=Path(__file__).resolve().parent
ENGINE="\n".join((HERE/f).read_text("utf8") for f in (
    "text_motion.jsxinc","motion_plan.jsxinc","timeline_qc.jsxinc","review_report.jsxinc"))
ENGINE=ENGINE.replace("__QC_RULES__",json.dumps(RULES, ensure_ascii=True))
MODEL=r"""
const assert=require("node:assert/strict");
function CompItem(rows){
    Object.assign(this,{numLayers:rows.length,layer:i=>rows[i-1],time:.23,workAreaStart:0,
                        workAreaDuration:1,duration:2,width:1920,height:1080,frameDuration:.04,name:"Demo <&>"});
}
function TextLayer(id,box){
    this.id=id;this.name="sample"+id;this.enabled=true;this.inPoint=0;this.outPoint=2;this.comment="";
    this.transform={position:{numKeys:0},opacity:{numKeys:0,valueAtTime:t=>100}};
    this.text={animator:{numProperties:0},sourceText:{numKeys:0,valueAtTime:t=>({
        text:"sample",pointText:true,fontObject:{isSubstitute:false}})}};
    this.property=()=>({numProperties:0});
    this.box=box;
}
const QCLinks={
    supported:l=>!l.threeDLayer,
    visible:(l,t)=>l.enabled&&t>=l.inPoint&&t<l.outPoint,
    corners:(l,t)=>l.box(t),read:c=>c.links||[],
    geometry:(p,t)=>({box:[50,50,120,90],path:[[250,100],[130,70],[120,70]]}),
    clash:()=>false,intersects:()=>false
};
QCText.read=l=>l.intro||null;
let a=new TextLayer(1,t=>[150,150,360,220]), b=new TextLayer(2,t=>[600,150,740,220]);
const opts={mode:"all",margin:30,hold:20,seams:""};
const scan=(rows,o={},tick=null)=>QCReview.audit(new CompItem(rows),{...opts,...o},tick);
const codes=r=>r.issues.map(x=>x.code);
"""


class TimelineReview(unittest.TestCase):
    def js(self,test):
        if not shutil.which("node"):
            self.skipTest("Node.js required for ES3 review")
        p=subprocess.run(["node","-"],input=ENGINE+MODEL+test,text=True,capture_output=True,
                         encoding="utf8",timeout=15)
        self.assertEqual(p.returncode,0,p.stderr[-1600:])

    def test_real_panel_inclusion(self):
        source=pen_shortcut.panel_source(HERE)
        for token in ("var QCReview=","var QCReport=","function resultsDialog("):
            self.assertEqual(source.count(token),1)
        self.assertNotIn("__QC_RULES__",source)
        self.assertIn("QCReview.audit(c,options",source)
        self.assertIn('if(f.exists||!f.parent.exists',source)

    def test_frame_limits_and_offsets(self):
        self.js(r"""
let c=new CompItem([]);c.workAreaStart=.4;c.workAreaDuration=.48;
assert.deepEqual(QCReview.frameWindow(c,"all"),[10,21]);
assert.deepEqual(QCReview.frameWindow(c,"still"),[6,6]);
assert.equal(QCReview.times(3,2402,.04,"all",[]).length,2400);
assert.throws(()=>QCReview.times(3,2403,.04,"all",[]));
assert.throws(()=>QCReview.times(0,999999,.04,"keys",[]));
assert.deepEqual(QCReview.times(10,15,.04,"keys",[.48,.48]),[10,11,12,13,15]);
assert.throws(()=>QCReview.times(2,1,.04,"all",[]));
assert.throws(()=>QCReview.times(2,3,.04,"x",[]));
assert.deepEqual(QCReview.seams(" x=81, y420，X100 ",1920,1080).map(x=>x.at),[81,420,100]);
for(const s of ["x0","x1920","y1080","x1.5","no", "x5 ".repeat(49)])
    assert.throws(()=>QCReview.seams(s,1920,1080));
""")

    def test_grouping_collision_and_margin(self):
        self.js(r"""
let clean=scan([a,b]);assert.equal(clean.status,"clear");assert.equal(clean.hold,25);
assert.equal(clean.layers[0].measured,25);
b.box=t=>t<.2||t>.76?[20,140,210,205]:[950,120,1050,220];
let r=scan([a,b],{seams:"x990 y180"});assert.equal(r.status,"review");
let x=r.issues.find(x=>x.code==="touch");
assert.deepEqual([x.first,x.last,x.count],[0,24,10]);
assert(codes(r).includes("edge"));assert(codes(r).includes("seam0"));
assert.equal(codes(r).filter(k=>k==="seam1").length,2);
assert.equal(QCReview.overlap([0,0,10,10],[9.5,2,30,50]),false);
assert.equal(QCReview.overlap([0,0,10,10],[9,2,30,50]),true);
""")

    def test_empty_unsupported_and_errors(self):
        self.js(r"""
assert.equal(scan([]).status,"incomplete");
a.threeDLayer=true;assert(codes(scan([a])).includes("3d"));
a.threeDLayer=false;a.solo=true;assert.throws(()=>scan([a]));a.solo=false;
a.text.sourceText.valueAtTime=()=>({text:"，text",pointText:false,fontObject:{isSubstitute:true}});
let r=scan([a]);assert.equal(r.status,"error");
assert.deepEqual(codes(r),["paragraph","punctuation","font"]);
a.text.sourceText.valueAtTime=()=>({text:"",pointText:true});
assert(codes(scan([a])).includes("emptyText"));
""")

    def test_visibility_and_reading_limits(self):
        self.js(r"""
a.transform.opacity.valueAtTime=t=>t<.12||t>=.4?100:0;
let r=scan([a,b]);assert.equal(r.hold,15);assert(codes(r).includes("hold"));
assert.equal(r.layers[0].measured,18);
a.transform.opacity.valueAtTime=()=>0;
let invisible=scan([a]);assert.equal(invisible.hold,0);assert(codes(invisible).includes("unseen"));
assert.equal(scan([a],{mode:"still"}).hold,null);
b.intro={kind:"blur",begin:.04,end:.36,drive:{valueAtTime:()=>50}};
r=scan([b],{mode:"keys"});assert.equal(r.hold,16);assert.equal(r.status,"error");
assert(codes(r).includes("settle"));assert(r.samples.includes(9));
b.outPoint=.64;r=scan([b]);assert.equal(r.hold,7);
""")

    def test_playhead_restored_on_abort(self):
        self.js(r"""
let c=new CompItem([a]);let prev=c.time;
assert.throws(()=>QCReview.audit(c,opts,(i,n)=>{if(i===10)throw Error("abort");}),/abort/);
assert.equal(c.time,prev);QCReview.audit(c,opts);assert.equal(c.time,prev);
""")

    def test_batches_match_full_audit_and_interruptions_are_not_success(self):
        self.js(r"""
const c=new CompItem([a,b]),prev=c.time;
const job=QCReview.begin(c,opts);
assert.equal(job.total,25);assert.equal(job.result.status,"incomplete");
assert.equal(job.step(0,6),false);assert.deepEqual(job.result.samples,[0,1,2,3,4,5]);
while(!job.step(0,7)){}
assert.deepEqual(job.result,QCReview.audit(c,opts));
assert.equal(c.time,prev);assert.equal(job.cancel().status,"clear");
const partial=QCReview.begin(c,opts);
partial.step(0,4);
let result=partial.cancel("用户取消");
assert.equal(c.time,prev);assert.equal(result.status,"incomplete");
assert.equal(result.hold,null);assert.equal(result.samples.length,4);
assert.equal(partial.step(0,10),true);assert.equal(result.samples.length,4);
assert(!QCReport.html(result,"1").includes("没有检出已支持"));
assert(QCReport.coverage(result).includes("用户取消"));
assert.equal(scan([]).samples.length,0);
for(const key of ["order","time","fps","active","revision"]){
 const cc=new CompItem([a,b]); globalThis.app={project:{activeItem:cc}};
 if(key==="revision")app.project.revision=13;
 const work=QCReview.begin(cc,opts);work.step(0,4);
 if(key==="order")cc.layer=i=>[b,a][i-1];
 if(key==="time")cc.time=.42;
 if(key==="fps")cc.frameDuration=.05;
 if(key==="active")app.project.activeItem=c;
 if(key==="revision")app.project.revision++;
 assert.throws(()=>work.step(0,2));
 assert.equal(work.result.status,"incomplete");
 assert.equal(cc.time,key==="time"?.42:prev);assert.equal(c.time,prev);
}
""")

    def test_cache_only_freezes_verified_geometry_after_last_key(self):
        self.js(r"""
globalThis.AutoOrientType={NO_AUTO_ORIENT:0};
let layer=new TextLayer(22,t=>[150,150,200,220]),reads=0;
layer.text.sourceText.isTimeVarying=false;layer.autoOrient=0;
for(const prop of ["position","anchorPoint","scale","rotation"])layer.transform[prop]={isTimeVarying:false};
layer.sourceRectAtTime=t=>{reads++;return {width:90,height:80,left:0,top:0};};
let calls=0,initial=QCLinks.corners;
QCLinks.corners=(l,t)=>{calls++;return initial(l,t)};
assert.equal(scan([layer]).layers[0].measured,25);
assert.equal(calls,1);assert.equal(reads,1);
let pos=layer.transform.position;
Object.assign(pos,{isTimeVarying:true,numKeys:2,keyTime:i=>.2});
calls=0;scan([layer]);assert.equal(calls,6);
pos.expressionEnabled=true;calls=0;
layer.box=t=>t===.4?[2,2,100,100]:[150,150,200,220];
assert.equal(scan([layer]).issues[0].first,10);assert.equal(calls,25);
pos.isTimeVarying=false;
layer.text.sourceText.isTimeVarying=true;reads=0;
layer.sourceRectAtTime=t=>{reads++;return {width:t===.4?110:90,height:80,left:0,top:0};};
assert.equal(scan([layer]).issues[0].first,10);assert.equal(reads,25);
""")

    def test_product_coverage_one_frame_hit_and_separate_limit(self):
        self.js(r"""
let c=new CompItem([]),leader=new TextLayer(3);
const v={property:()=>v,valueAtTime:()=>100};leader.property=()=>v;
leader.sourcePointToComp=q=>q;
c.links=[{label:a,target:b,leader,start:0,end:.2,number:1,
          path:{valueAtTime:t=>({vertices:[[250,100],[130,70],[120,70]]})}}];
a.text.sourceText.value={text:"01  Light",fontObject:{isSubstitute:false}};
const moving=new TextLayer(4);c.selectedLayers=[moving];
QCLinks.products=()=>c.selectedLayers;
QCLinks.productBox=(c,l,t,forced)=>t===.4?{id:l.id}:null;
QCLinks.productHit=()=>"label";
QCLinks.motionEvents=()=>[.4];
const go=o=>QCReview.audit(c,{...opts,products:"selected",...o});
for(const mode of ["keys","all"]){
 const r=go({mode}),hit=r.issues.find(x=>x.code==="productLabel");
 assert.deepEqual([hit.first,hit.last,hit.count],[10,10,1]);assert.equal(r.products.checked,1);
 assert(QCReport.html(r,"1").includes("产品避让"));
}
assert(!codes(go({products:"off"})).includes("productLabel"));
moving.inPoint=1.5;assert.throws(()=>go({}),/产品/);moving.inPoint=0;
QCLinks.productBox=()=>null;assert(codes(go({})).includes("productUnseen"));
c.selectedLayers=Array.from({length:502},(_,i)=>new TextLayer(i+10));
QCLinks.productBox=(c,l)=>({id:l.id});
const many=go({hold:150});
assert.equal(many.issues.length,500);assert(codes(many).includes("hold"));assert(many.omitted>0);
""")

    def test_custom_text_selector_keeps_sampling_beyond_intro(self):
        self.js(r"""
globalThis.AutoOrientType={NO_AUTO_ORIENT:0};
globalThis.PropertyType={PROPERTY:1};
const l=new TextLayer(3,t=>t===.8?[5,40,85,145]:[50,40,130,145]);
l.autoOrient=0;l.text.sourceText.isTimeVarying=false;l.text.animator.numProperties=1;
for(const key of ["position","anchorPoint","scale","rotation"])l.transform[key]={isTimeVarying:false};
let reads=0;
l.sourceRectAtTime=t=>{reads++;return {left:t===.8?5:50,top:40,width:80,height:105}};
const f={propertyType:1,isTimeVarying:true,matchName:"ADBE Text Expressible Amount",
         expressionEnabled:true,expression:QCText.expression({kind:"rise",step:1,group:"chars",ease:"out"},"main")};
l.property=k=>k==="ADBE Text Properties"?{numProperties:1,property:()=>f}:{numProperties:0};
l.intro={kind:"rise",begin:0,end:.2,data:{selectors:[["AEQC | rise | main",1,f.expression]]},drive:{valueAtTime:()=>100}};
f.expression+="\n+time;";
assert.equal(scan([l]).issues.find(x=>x.code==="edge").first,20);
assert.equal(reads,24);
f.expression=l.intro.data.selectors[0][2];reads=0;scan([l]);assert.equal(reads,5);
l.parent={autoOrient:0,transform:{...l.transform,rotation:{isTimeVarying:true,expressionEnabled:true}}};
assert.equal(scan([l]).issues.find(x=>x.code==="edge").first,20);
""")

    def test_link_geometry_and_target_time(self):
        self.js(r"""
let c=new CompItem([]), leader=new TextLayer(3);
leader.sourcePointToComp=q=>q;
let x={label:a,target:b,leader,start:0,end:.2,number:1,
       path:{valueAtTime:t=>({vertices:[[250,101],[130,70],[120,70]]})}};
a.text.sourceText.value={text:"01  Light"};c.links=[x];
let r=QCReview.audit(c,opts);assert.equal(r.status,"error");assert.equal(r.maxTip,1);
assert.equal(r.links[0].measured,25);assert(codes(r).includes("detached"));
b.outPoint=.6;leader.outPoint=.4;
r=QCReview.audit(c,opts);assert(codes(r).includes("missing"));assert.equal(r.hold,5);
x.path.expressionError="broken";assert(codes(QCReview.audit(c,opts)).includes("path"));
""")

    def test_visibility_limits_in_sampled_review(self):
        self.js(r"""
a.transform.opacity={numKeys:2,keyTime:k=>k===1?.08:.88,valueAtTime:t=>t>=.08&&t<=.88?0:100};
let r=scan([a],{mode:"keys"});assert(r.hold<20);assert(codes(r).includes("hold"));
assert.equal(scan([a]).hold,2);
b.inPoint=.76;b.text.sourceText.valueAtTime=()=>({text:"text",pointText:true,fontObject:{isSubstitute:true}});
assert.equal(scan([b]).issues.find(x=>x.code==="font").first,19);
let dummy={issues:[],omitted:0},seen={};
for(let j=0;j<500;j++)QCReview.record(dummy,seen,"risk","region","edge","item"+j,3,"detail");
QCReview.record(dummy,seen,"error","callout","path","fault",4,"detail");
assert.equal(dummy.issues.length,500);assert.equal(dummy.omitted,1);
assert(dummy.issues.some(x=>x.kind==="error"));
""")

    def test_visible_link_touching_its_own_target(self):
        self.js(r"""
let c=new CompItem([b]),leader=new TextLayer(3);
let v={property:()=>v,valueAtTime:()=>100};leader.property=()=>v;
leader.sourcePointToComp=q=>q;
let x={label:a,target:b,leader,start:0,end:.2,number:1,
       path:{valueAtTime:t=>({vertices:[[250,100],[130,70],[120,70]]})}};
a.text.sourceText.value={text:"01  Light",fontObject:{isSubstitute:true}};
b.box=t=>[50,50,120,90];c.links=[x];
a.transform.opacity.valueAtTime=leader.transform.opacity.valueAtTime=t=>t===0?0:100;
let r=QCReview.audit(c,opts);assert(codes(r).includes("font"));
assert.equal(r.issues.find(x=>x.code==="crossText").first,1);
assert.equal(r.links[0].measured,24);
let line=[[0,0],[2,0],[2,6]];
assert.deepEqual(QCReview.trace(line,0),[]);
assert.deepEqual(QCReview.trace(line,12.5),[[0,0],[1,0]]);
assert.deepEqual(QCReview.trace(line,50),[[0,0],[2,0],[2,2]]);
assert.deepEqual(QCReview.trace(line,100),line);
""")

    def test_report_destination_checks(self):
        panel=pen_shortcut.panel_template()
        fn=panel[panel.index("    function writeReview("):panel.index("    function resultsDialog(")]
        self.js(fn+r"""
let writes=0,root=String.fromCharCode(92),mock={name:"new.json",exists:false,parent:{exists:true},
    open:()=>true,write:()=>++writes,close:()=>false};
for(let path of [root+root+"server"+root+"new.json","//network/new.json","file.json","A:"+root+"test:stream"]){
    mock.fsName=path;assert.throws(()=>writeReview(mock,{},true));
}
assert.equal(writes,0);mock.fsName="A:"+root+"new.json";
assert.throws(()=>writeReview(mock,{},true),/关闭/);assert.equal(writes,1);
""")

    def test_rule_lookup_report_and_escaping(self):
        self.js(r"""
assert.equal(QCReport.lookup("标点")[0].rule.id,"punctuation");
assert.equal(QCReport.lookup("中英混排")[0].rule.id,"mixed");
assert.equal(QCReport.lookup("光学居中")[0].rule.id,"optical");
assert.equal(QCReport.lookup("版面灰度")[0].rule.id,"density");
assert.equal(QCReport.lookup("").length,19);assert.equal(QCReport.lookup("unknown-query").length,0);
for(const r of QCReport.rules)assert(QCReport.titles[r.id]&&QCReport.find(r.id));
a.name='</td><script>alert("x")</script>\n\u2028<&\\';
let r=scan([a],{seams:"x200",hold:33});
let page=QCReport.html(r,"1.1.0"),raw=QCReport.json(r);
assert(!page.includes("<script"));assert(page.includes("&lt;script&gt;"));
assert(page.includes("Content-Security-Policy"));assert(!page.includes("https://"));
assert(page.includes("屏幕边界建议"));assert(page.includes("共同停留建议"));
assert(!raw.includes("<"));assert.deepEqual(JSON.parse(raw),r);
let dummy={issues:[],omitted:0},seen={};
for(let j=0;j<510;j++)QCReview.record(dummy,seen,"risk","region","edge","item"+j,3,"detail");
assert.equal(dummy.issues.length,500);assert.equal(dummy.omitted,10);
""")

    def test_priority_across_modules(self):
        self.js(r"""
const row=(index,name,text)=>({index,name,text,size:42,first:0,last:250});
const rows=[row(1,"emphasis / Strong / 04","重点"),row(2,"title / Heading / 02","标题"),
            row(3,"product / Name / 03","AX-4"),row(4,"metric / Count / 01","820 nm")];
const s=QCSequence.schedule(rows,{start:0,window:40,gap:4,hold:35,style:"tech",stack:false,dt:.04});
assert.deepEqual(s.items.map(x=>x.pick.role),["metric","title","product","emphasis"]);
assert.deepEqual(s.items.map(x=>x.pick.kind),["odometer","tracking","decode","marker"]);
assert.equal(QCSequence.recommendation(row(5,"body / Value / 01","100"),"balanced").kind,"blur");
assert.equal(QCSequence.recommendation(row(5,"note / Value / 01","100"),"balanced").role,"label");
""")


if __name__=="__main__":
    unittest.main()
