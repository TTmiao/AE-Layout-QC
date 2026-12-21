"""Run the panel's actual glass engine against a small, in-memory AE layer model."""
from pathlib import Path
import shutil
import subprocess
import unittest

SOURCE = Path(__file__).with_name("pen_panel.jsxinc").read_text("utf-8")
ENGINE = SOURCE.split("// GLASS_ENGINE_BEGIN", 1)[1].split("// GLASS_ENGINE_END", 1)[0]

HOST = r"""
const assert=require('assert').strict, vm=require('vm');
const BlendingMode={NORMAL:1}, undo=[];
const app={beginUndoGroup(){undo.push("begin")},endUndoGroup(){undo.push("end")}};
let rgba=[0.04,0.3,0.55,1], samples=0, copy;
const rect='ADBE Vector Shape - Rect',fill='ADBE Vector Graphic - Fill',
      stroke='ADBE Vector Graphic - Stroke',effects='ADBE Effect Parade';
class Prop {
  constructor(name, host){
    this.matchName=this.name=name; this.host=host; this.enabled=true; this.children=[];
    this.value=name==='ADBE Vector Fill Opacity'?100:0;this.expression="";this.numKeys=0;
  }
  get expressionEnabled(){return !!this.expression}
  get numProperties(){return this.children.length}
  property(name){
    if(typeof name==='number')return this.children[name-1];
    return this.children.find(c=>c.name===name||c.matchName===name);
  }
  addProperty(name){
    let p=new Prop(name,this);this.children.push(p);
    if(name===rect){
      p.addProperty('ADBE Vector Rect Position').value=[0,0];
      p.addProperty('ADBE Vector Rect Size').value=[80,40];
      p.addProperty('ADBE Vector Rect Roundness');
    }
    if(name===fill)['Opacity','Color'].forEach(k=>p.addProperty('ADBE Vector Fill '+k));
    if(name===stroke)['Opacity','Color','Width'].forEach(k=>p.addProperty('ADBE Vector Stroke '+k));
    if(/^ADBE (Layer Control|Slider Control|Drop Shadow|Gaussian Blur 2)$/.test(name)){
      for(let n=0;n<6;n++)p.addProperty('parameter');
    }
    return p;
  }
  setValue(value){this.value=value}
  valueAtTime(t,pre){
    if(pre||!this.expression)return this.value;
    return vm.runInNewContext(this.expression,{
      value:this.value,time:0, thisLayer:{toComp:v=>v},linear:(x,a,b,u,v)=>u+(v-u)*Math.max(0,Math.min(1,(x-a)/(b-a))),
      effect:k=>n=>({fromComp:x=>x,sampleImage:(pt,r,post,t)=>{samples++;return rgba}})
    });
  }
  remove(){this.host.children.splice(this.host.children.indexOf(this),1)}
}
class Layer extends Prop{
  constructor(comp,isBg=false){
    super(isBg?'ADBE AV Layer':'ADBE Vector Layer',null);
    this.containingComp=comp; this.hasVideo=this.active=true;this.blendingMode=1;this.comment='';
    this.inPoint=0;this.outPoint=5;
    this.transform={};
    for(let [k,v] of Object.entries({anchorPoint:[0,0],position:[0,0],scale:[100,100],rotation:0,opacity:100})){
      let a=this.transform[k]=new Prop(k,this);a.value=v;
    }
    this.addProperty(effects);this.addProperty('ADBE Mask Parade');
    if(!isBg){let root=this.addProperty('ADBE Root Vectors Group'); root.addProperty(rect);root.addProperty(fill)}
  }
  get index(){return this.containingComp.layers.indexOf(this)+1}
  duplicate(){return new Layer(this.containingComp)}
  moveAfter(l){this.containingComp.layers.splice(l.index,0,this)}
  sourceRectAtTime(){return {left:-40,top:-20,width:80,height:40}}
}
class CompItem{
  constructor(count){this.layers=[];this.time=1;this.name="Board";
    for(let i=0;i<count;i++)this.layers.push(new Layer(this));this.layers.push(new Layer(this,true));}
  get numLayers(){return this.layers.length}
  layer(i){return this.layers[i-1]}
  duplicate(){return copy=new CompItem(this.numLayers-1)}
  remove(){this.removed=true}
}
function penPair(){
  const p=new CompItem(2), a=p.layer(1), b=p.layer(2);
  a.comment='PenArt|panel|node';b.comment='PenArt|panel|glass';b.adjustmentLayer=true;b.parent=a;
  b.property(effects).addProperty('ADBE Gaussian Blur 2').name='Pen.blur';
  b.transform.opacity.expression='value * parent.opacity/100';
  glassShape(b).fill.property('ADBE Vector Fill Color').value=[1,1,1,1];
  return {p,a,b};
}
const c=new CompItem(1),o=glassPreset(0);o.background=2;
"""


class GlassPanel(unittest.TestCase):
    def test_entries_and_copy_workflow(self):
        for item in ('row([show,material,animate,mark],footer)', '[material,"glass"]', '预览副本',
                     '应用副本', '浅色文字保护', '取色跟随背景'):
            self.assertIn(item, SOURCE)
        self.assertNotIn("app.project.save", ENGINE)
        self.assertNotIn("app.project.close", ENGINE)

    def exercise(self, js):
        if not shutil.which("node"):
            self.skipTest("Node is needed to simulate the ExtendScript engine")
        p = subprocess.run(["node"], input=HOST + ENGINE + "\n" + js, encoding="utf-8",
                           capture_output=True, timeout=12)
        self.assertEqual(p.returncode, 0, p.stderr[:1600])

    def test_presets_and_invalid_ranges(self):
        self.exercise("""
        for(let i=0;i<6;i++){let v=glassPreset(i);v.background=2;glassInspect(c,[1],v)}
        for(let value of [-1,NaN,Infinity,101,'42']){
          o.transmission=value;assert.throws(()=>glassBuild(c,[1],o,false));
        }
        assert.equal(undo.length,0);
        """)

    def test_preflight_stops_before_duplication(self):
        self.exercise("""
        for(let key of ['locked','hasTrackMatte','isTrackMatte','adjustmentLayer','threeDLayer','solo']){
          c.layer(1)[key]=true;assert.throws(()=>glassBuild(c,[1],o,true));c.layer(1)[key]=false;
        }
        assert.throws(()=>glassBuild(c,[1,1],o,false));
        glassShape(c.layer(1)).fill.property('ADBE Vector Fill Color').numKeys=1;
        assert.throws(()=>glassBuild(c,[1],o,false));assert.equal(copy,undefined);
        """)

    def test_real_expression_changes_colour_but_leaves_original_untouched(self):
        self.exercise("""
        const result=glassBuild(c,[1],o,true).comp;
        assert.equal(result.numLayers,3);assert.equal(c.numLayers,2);
        assert.equal(c.layer(1).property(effects).numProperties,0);
        assert.equal(result.layer(2).adjustmentLayer,true);
        assert.equal(result.layer(2).property(effects).property('AEQC.Blur').property(1).value,2*o.blur);
        const f=result.layer(1).property('ADBE Root Vectors Group').property(fill);
        const col=f.property('ADBE Vector Fill Color'), alpha=f.property('ADBE Vector Fill Opacity');
        let blue=col.valueAtTime(),dark=alpha.valueAtTime();assert(blue[2]>blue[0]);
        rgba=[1,.88,.68,1];let warm=col.valueAtTime();assert(warm[0]>warm[2]);assert(alpha.valueAtTime()>dark);
        assert(samples>=5);assert.deepEqual(undo,['begin','end']);
        """)

    def test_no_blur_static_sampling_and_multiple_targets(self):
        self.exercise("""
        const board=new CompItem(2);o.follow=false;o.blur=0;o.background=3;
        const dup=glassBuild(board,[1,2],o,false).comp;
        assert.equal(dup.numLayers,3);
        for(let i of [1,2]){
          assert(!glassShape(dup.layer(i)).fill.property('ADBE Vector Fill Color').expression);
          assert(!dup.layer(i).property(effects).property('AEQC.Backdrop'));
        }
        """)

    def test_insertions_keep_target_order_and_do_not_stack_blur(self):
        self.exercise("""
        const board=new CompItem(2);o.background=3;
        const dup=glassBuild(board,[1,2],o,false).comp;
        assert.equal(dup.numLayers,5);
        for(let i of [1,3]){
          assert(dup.layer(i).property(effects).property('AEQC.Backdrop'));
          assert(dup.layer(i+1).adjustmentLayer);
        }
        const prev=copy;o.background=5;assert.throws(()=>glassBuild(dup,[3],o,true));
        assert.equal(copy,prev);assert.deepEqual(undo,['begin','end']);
        """)

    def test_uncovered_background_discards_only_failed_copy(self):
        self.exercise("""
        rgba=[0,0,0,0];assert.throws(()=>glassBuild(c,[1],o,false));
        assert.equal(copy.removed,true);assert(!c.removed);assert.deepEqual(undo,['begin','end']);
        """)

    def test_group_animation_rejected_but_layer_position_keys_allowed(self):
        self.exercise("""
        const layer=c.layer(1),root=layer.property('ADBE Root Vectors Group');
        const items=root.children;root.children=[];
        const group=root.addProperty('ADBE Vector Group');
        group.addProperty('ADBE Vectors Group').children=items;
        const tr=group.addProperty('ADBE Vector Transform Group');
        const pos=tr.addProperty('ADBE Vector Position');
        layer.transform.position.numKeys=4;
        assert.equal(glassInspect(c,[1],o).order[0],1);
        pos.numKeys=2;assert.throws(()=>glassBuild(c,[1],o,false),/组内变换/);
        pos.numKeys=0;pos.expression='[0,time]';
        assert.throws(()=>glassBuild(c,[1],o,false),/组内变换/);
        assert.equal(copy,undefined);
        """)

    def test_warn_only_for_actual_insertions(self):
        self.exercise("""
        const {p,a,b}=penPair();o.background=3;
        assert.equal(glassInspect(p,[1],o).insertions,0);
        assert(!glassInspect(p,[1],o).report.includes('index'));
        const q=new CompItem(2);
        let plan=glassInspect(q,[1,2],o);
        assert.equal(plan.insertions,2);assert(plan.report.includes('index'));
        assert(plan.report.includes('thisComp.layer('));
        assert(glassBuild(q,[1,2],o,true).report.includes('index'));
        o.blur=0;assert(!glassInspect(q,[1,2],o).report.includes('index'));
        """)

    def test_pen_pair_accepts_pen_insets_but_blocks_tampered_masks(self):
        self.exercise("""
        const {p,a,b}=penPair();o.background=3;
        const target=glassShape(a),mask=glassShape(b);
        target.group.addProperty(stroke).property('ADBE Vector Stroke Width').value=2;
        mask.rect.property('ADBE Vector Rect Roundness').value=10;
        for(let inset of [-2,2,0]){
          target.rect.property('ADBE Vector Rect Size').value=[80-inset,40-inset];
          target.rect.property('ADBE Vector Rect Roundness').value=10-inset/2;
          assert.equal(glassInspect(p,[1],o).insertions,0);
        }
        for(let [prop,bad] of [
            [mask.rect.property('ADBE Vector Rect Position'),[200,0]],
            [mask.rect.property('ADBE Vector Rect Size'),[60,40]],
            [mask.rect.property('ADBE Vector Rect Roundness'),8],
            [mask.fill.property('ADBE Vector Fill Opacity'),0],
            [b.transform.position,[0,60]],[b.transform.scale,[10,110]],[b.transform.opacity,0]]){
          const old=prop.value;prop.value=bad;
          assert.throws(()=>glassBuild(p,[1],o,true),/玻璃/);prop.value=old;
        }
        assert.equal(copy,undefined);assert.equal(undo.length,0);
        """)

    def test_shadow_only_and_duplicate_shadow_are_unsafe(self):
        self.exercise("""
        const fx=c.layer(1).property(effects),shadow=fx.addProperty('ADBE Drop Shadow');
        shadow.name='Pen.shadow';const only=shadow.property(6);
        assert.equal(glassInspect(c,[1],o).order[0],1);
        only.value=1;assert.throws(()=>glassBuild(c,[1],o,false),/Shadow Only/);
        only.value=0;only.numKeys=2;assert.throws(()=>glassBuild(c,[1],o,false));
        only.numKeys=0;fx.addProperty('ADBE Drop Shadow').name='Pen.shadow';
        assert.throws(()=>glassBuild(c,[1],o,false),/重复阴影/);assert.equal(copy,undefined);
        """)

    def test_pen_pair_reused_only_if_intact(self):
        self.exercise("""
        const {p,a,b}=penPair();b.parent=null;
        assert.throws(()=>glassUnder(p,1));b.parent=a;assert.equal(glassUnder(p,1),b);
        let repeat=b.property(effects).property('Pen.blur').property(3);
        repeat.numKeys=2;assert.throws(()=>glassUnder(p,1));repeat.numKeys=0;
        b.comment='other';assert.throws(()=>glassUnder(p,1));
        """)


if __name__ == "__main__":
    unittest.main()
