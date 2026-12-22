"""Run the same expression strings as the native panel, with frame and glyph fixtures."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

import pen_shortcut

HERE = Path(__file__).resolve().parent
ENGINE = (HERE / "text_motion.jsxinc").read_text("utf8")
HARNESS = r"""
const assert=require("node:assert/strict"), vm=require("node:vm");
const opt={kind:"rise",start:0,step:2,frames:30,strength:100,ease:"out",group:"chars"};
const options=(kind,extra)=>({...opt,kind,...extra});
function evaluate(o,key,p,s,i=0){
    const env={effect:k=>{assert.equal(k,QCText.sliderName);return n=>
           ({value:p*100,key:t=>({time:(t-1)*o.frames/30})})},
        textIndex:i+1,textTotal:s.length,thisComp:{frameDuration:1/30},
        thisLayer:{text:{sourceText:s}}};
    return vm.runInNewContext(QCText.expression(o,key),env);
}
function preview(kind,p,s){
    return s.split("").map((c,i)=>String.fromCharCode(c.charCodeAt(0)+Math.round(
        evaluate(options(kind),"letters",p,s,i)*65535/100))).join("");
}
"""


class TextMotion(unittest.TestCase):
    def js(self, test):
        if not shutil.which("node"):
            self.skipTest("Node.js required to execute expressions")
        p = subprocess.run(["node", "-"], input=ENGINE + HARNESS + test, text=True,
                           capture_output=True, encoding="utf-8", timeout=15)
        self.assertEqual(p.returncode, 0, p.stderr[-1800:])

    def test_packaged(self):
        src = pen_shortcut.panel_source(HERE)
        self.assertEqual(src.count("var QCText ="), 1)
        self.assertNotIn("// QC_TEXT_ENGINE", src)
        self.assertIn("motionDialog(comp,", src)
        self.assertNotIn("sourceText.setValue", ENGINE)
        self.assertNotIn("eval(", ENGINE)

    def test_panel_syntax(self):
        self.js("new vm.Script(" + json.dumps(pen_shortcut.panel_source(HERE)) + ");")

    def test_spec(self):
        self.js(r"""
assert.equal(new Set(QCText.ids).size,8);
assert.equal(QCText.labels.length,8);
for(const k of QCText.ids) QCText.check(options(k));
for(const x of [{start:Infinity},{kind:"oops"},{step:-1},{frames:2},{strength:201},
                {frames:3.2},{ease:"js"},{step:NaN},{group:"foo"}])
    assert.throws(()=>QCText.check({...opt,...x}));
""")

    def test_reject_unsafe_substitutions(self):
        self.js(r"""
for(const [s,k] of [["   ","rise"],["abc","odometer"],["中A7","shuffle"],
                    ["--","decode"],["iW","shuffle"],["极地🌍","decode"],
                    ["读\r写","shuffle"],["ABC\u0301","shuffle"]])
    assert.throws(()=>QCText.validateText(s,k));
QCText.validateText("极地🌍","blur");
QCText.validateText("AX-32","shuffle");
""")

    def test_final_is_neutral(self):
        self.js(r"""
for(const k of QCText.ids){
    const key=["decode","shuffle","odometer"].includes(k)?"letters":k==="block"?"edge":"main";
    for(const p of [1,1.2])for(const i of [0,1,2])
        assert.equal(evaluate(options(k),key,p,"轨A7",i),0,k);
}
assert.equal(evaluate(options("odometer"),"roll",1,"123"),0);
""")

    def test_bounded_delay(self):
        self.js(r"""
let o=options("rise",{step:60,frames:3,ease:"linear"});
assert.equal(evaluate(o,"main",0,"A"),100);
assert.equal(evaluate(o,"main",.5,"A"),50);
let s="读".repeat(240);
assert.equal(evaluate(o,"main",.5,s,239),100);
assert.ok(Math.abs(evaluate(o,"main",.86,s,239)-50)<1e-6);
assert.equal(evaluate({...o,group:"all"},"main",.84,s,239),evaluate(o,"main",.84,"A"));
""")

    def test_rolling_excludes_separators(self):
        self.js(r"""
const s="−16,200.50 km", t=preview("odometer",.27,s);
assert.match(t,/^−\d\d,\d\d\d\.\d\d km$/);assert.notEqual(t,s);
for(let i=0;i<s.length;i++)if(!/[0-9]/.test(s[i]))
    assert.equal(evaluate(options("odometer"),"roll",.27,s,i),0);
assert.equal(preview("odometer",1,s),s);
""")

    def test_shuffle_and_decode(self):
        self.js(r"""
const s="地球 / ORBIT 124", v=preview("shuffle",.07,s);
assert.match(v,/^[地球]{2} \/ [ORBT]{3}I[ORBT] [124]{3}$/);
assert.notEqual(v,s);
assert.match(preview("decode",.05,s),/^\d\d \/ \d{5} \d{3}$/);
for(const k of ["decode","shuffle"])assert.equal(preview(k,1,s),s);
""")

    def test_mutation_guards(self):
        self.js(r"""
class CompItem {constructor(){Object.assign(this,{frameDuration:1/30,id:7,duration:4})}}
class TextLayer {
 constructor(c){
    Object.assign(this,{enabled:true,stretch:100,outPoint:4,inPoint:0,containingComp:c,index:1,
      text:{sourceText:{value:{text:"Headline",fontSize:40,pointText:true}},
            animator:{numProperties:0,canAddProperty:()=>true}}});
 }
 property(){return {property:()=>null,numProperties:0,canAddProperty:()=>true}}
 sourceRectAtTime(){return {width:100,height:20}}
}
let c=new CompItem(),l=new TextLayer(c);
const inspect=()=>QCText.inspect(c,l,opt);
assert.equal(inspect().end,1);
const app={project:{revision:1,activeItem:c}};
l.id=45;c.selectedLayers=[l];
let measured=0;
l.sourceRectAtTime=()=>{measured++;return {width:110,height:25}};
const check=QCText.preview(c,l);
assert.equal(check(opt).end,1);assert.equal(check({...opt,frames:60}).end,2);
assert.equal(measured,1);
assert.throws(()=>check({...opt,kind:"odometer"}));
assert.throws(()=>check({...opt,frames:120}));
assert.equal(measured,1);
c.time=1;check(opt);assert.equal(measured,2);
c.selectedLayers=[];assert.throws(()=>check(opt),/选择已变/);
c.selectedLayers=[l];check(opt);assert.equal(measured,3);
l.text.sourceText.expression="time";app.project.revision++;
assert.throws(()=>check(opt),/源文本动画/);
delete l.text.sourceText.expression;
c.numLayers=1;c.layer=()=>({solo:true});assert.throws(inspect);c.layer=()=>l;
l.comment="AEQC.Callout|label|1|47";assert.throws(inspect);l.comment="";
for(const k of ["locked","threeDLayer","hasTrackMatte","isTrackMatte","guideLayer"]){
    l[k]=true;assert.throws(inspect);l[k]=false;
}
l.text.sourceText.expression="disabled user expression";assert.throws(inspect);
delete l.text.sourceText.expression;l.text.animator.numProperties=1;assert.throws(inspect);
l.text.animator.numProperties=0;l.outPoint=1;assert.throws(inspect);
""")

    def test_partial_intro_and_wrong_helper_are_detected(self):
        self.js(r"""
class TextLayer {}
class ShapeLayer {}
let layer=new TextLayer(),helper=new ShapeLayer();
let drive={numKeys:2,keyValue:i=>i===1?0:100,keyTime:i=>i-1},
    ctrl={name:QCText.sliderName,matchName:"ADBE Slider Control",property:()=>drive},
    amount={expressionEnabled:true,expression:"user code "+QCText.sliderName},
    sel={matchName:"ADBE Text Expressible Selector",property:()=>amount},
    animator={name:"AEQC | block | edge",property:()=>({numProperties:1,property:()=>sel})};
let fx=()=>ctrl, stack=()=>animator;fx.numProperties=stack.numProperties=1;
let comp={duration:3,numLayers:2,frameDuration:1/30,layer:()=>helper};
Object.assign(layer,{text:{animator:stack,sourceText:{value:{text:"ok"}}},index:2,id:4,
    inPoint:0,outPoint:3,property:()=>fx,containingComp:comp});
Object.assign(helper,{index:1,parent:layer,comment:"AEQC.Intro|block|4",enabled:true,inPoint:0,
    outPoint:3,transform:{opacity:amount},property:()=>({property:()=>({
      matchName:"ADBE Vector Shape - Rect",property:()=>amount})})});
assert.equal(QCText.read(layer).helper,helper);
for(const [obj,key,bad] of [[helper,"parent",null],[layer,"index",1],[helper,"locked",true],
                            [ctrl,"enabled",false],[fx,"numProperties",0],[drive,"numKeys",1],
                            [amount,"expressionEnabled",false],[sel,"enabled",false]]){
    let value=obj[key];obj[key]=bad;assert.throws(()=>QCText.read(layer));obj[key]=value;
}
""")


if __name__ == "__main__":
    unittest.main()
