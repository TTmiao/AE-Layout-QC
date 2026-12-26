"""Exercise multi-board import requests without launching either desktop application."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import pen_shortcut as ui


def encode(fields):
    return "\n".join(fields).encode("utf-16-be").hex()


class ImportPanelTests(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.root = Path(home.name).resolve()
        self.doc = self.root / "画板 & 50%.pen"
        self.doc.write_text("{}", encoding="utf8")
        self.project = self.root / "示例 #1.aep"
        self.project.touch()
        self.mapping = "a" * 16 + "=inter"
        self.fields = ["append", str(self.doc), "card", "canvas", "2.5"] + [""] * 10 + [self.mapping]
        self.boards = ["", "boards"] + [""] * 6 + ["actual"]

    def test_import_cli_preserves_identity_and_name(self):
        existing = [str(self.project), "existing", "71"] + [""] * 5 + ["actual"]
        new = ["", "new", "", '设计 "50%" #1 & --board=bad', "720", "1080", "23.976", "5.4", "contain"]
        for fields in (self.boards, existing, new):
            with self.subTest(destination=fields[1]):
                args = ui.request(encode(self.fields + fields))
                self.assertEqual(Path(args[4]).name, "pen_batch.py")
                self.assertEqual(args[5:7], ["append", str(self.doc)])
                self.assertIn("--board=card", args)
                self.assertIn("--font-map=" + self.mapping, args)
                self.assertIn("--project=" + fields[0], args)
                self.assertIn("--destination=" + fields[1], args)
                self.assertIn("--fit=" + fields[-1], args)
                if fields is existing:
                    self.assertIn("--comp-id=71", args)
                elif fields is new:
                    for value in ("--comp-name=" + fields[3], "--width=720", "--height=1080",
                                  "--fps=23.976", "--seconds=5.4"):
                        self.assertIn(value, args)
                    self.assertNotIn("--board=bad", args)

    def test_reject_mixed_or_incomplete_payloads(self):
        data = self.fields + self.boards
        for index, value in ((0, "sync"), (0, "batch"), (2, ""), (3, "locked"), (5, "a=b"),
                             (8, "V01"), (15, "bad"), (16, "a\rtest"), (17, "new"),
                             (17, "existing"), (18, "4"), (19, "name"), (24, "contain")):
            broken = data.copy()
            broken[index] = value
            with self.subTest(index=index, value=value), self.assertRaises(ValueError):
                ui.request(encode(broken))
        for broken in (self.fields, data[:-1], data + [""]):
            with self.assertRaises(ValueError):
                ui.request(encode(broken))

    def test_batch_font_preflight_combines_pages_and_keeps_wide_fallback(self):
        def board(key, family, text):
            label = dict(type="text", id="title", fontFamily=family, content=text)
            return dict(type="frame", id=key, children=[label])

        page = dict(type="page", children=[board("b", "Shared", "汉字"), board("c", "Other", "123")])
        doc = dict(children=[board("a", "Shared", "123"), page])
        self.doc.write_text(json.dumps(doc), encoding="utf8")
        self.assertEqual(ui.panel_faces(encode([str(self.doc), ""])), "PENQC_SELECT_BOARD")
        result = ui.panel_faces(encode([str(self.doc), "*"])).splitlines()
        self.assertEqual([result[0], result[-1]], ["PENQC_FONTS", "END"])
        self.assertEqual(len(result), 4)
        self.assertIn(encode(["yahei"]), result[1].split())
        self.assertNotIn(encode(["inter"]), result[1].split())
        self.assertIn(encode(["inter"]), result[2].split())
        single = ui.panel_faces(encode([str(self.doc), "a"])).splitlines()
        self.assertEqual(len(single), 3)
        self.assertIn(encode(["inter"]), single[1].split())
        self.assertEqual(ui.panel_faces(encode([str(self.doc), "*", "b,c"])).splitlines(), single)
        for key in ("*", "a"):
            self.assertEqual(ui.panel_faces(encode([str(self.doc), key, "a,b,c"])), "PENQC_FONTS\nEND")
        for bad in ("", "a,", "a,,b", "a\nb", "*", "a" * 129):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                ui.panel_faces(encode([str(self.doc), "*", bad]))

    def test_batch_watch_and_late_reply_do_not_repeat_import(self):
        self.fields[0], self.fields[2] = "batch", ""
        payload = encode(self.fields + self.boards)
        args = ui.request(payload)
        self.assertEqual(args[5], "batch")
        self.assertFalse(any(arg.startswith("--board=") for arg in args))
        ticket = "d" * 32
        with patch.object(ui, "cache", return_value=self.root), patch.object(ui.subprocess, "Popen") as child, \
                patch.object(ui.secrets, "token_hex", return_value=ticket), redirect_stdout(io.StringIO()) as output:
            ui.launch(payload, watch=True, versions=True)
            marker = (self.root / "panel.pending").read_text("ascii").split()
            self.assertEqual(marker[:2], [ticket, "batch"])
            self.assertEqual(marker[-1], "-")
            ui.launch(payload, watch=True, versions=True)
            self.assertIn("PENQC_PENDING", output.getvalue())
            result = self.root / (ticket + ".txt")
            result.write_text(ui.WAITING, encoding="utf8")
            reply = dict(status="pass", message="新增 2 · 跳过 0", project=str(self.project))
            (self.root / (ticket + ".reply")).write_text(json.dumps(reply) + "\n", encoding="utf8")
            ui.collect(ticket)
            self.assertEqual(result.read_text("utf8").splitlines(),
                             ["PENQC/6", "END", reply["message"], "AE · " + self.project.name])
            child.assert_called_once()

    @unittest.skipUnless(shutil.which("node"), "Node required for panel simulation")
    def test_panel_sends_the_selected_ae_item_id_and_all_custom_values(self):
        source = ui.panel_template()
        start = source.index("    function request(")
        functions = (source[source.index("    function encode("):source.index("    function modal(")] +
                     source[source.index("    function importTarget("):source.index("    function selectBoard(")] +
                     source[start:source.index("    choose.onClick=", start)])
        paths = json.dumps([str(self.doc), str(self.project)])
        script = functions + "\nconst [path, aep]=" + paths + ";\n" + r"""
const assert=require('node:assert/strict'), menus=[], inputs=[], sent=[], checked=[];
class CompItem {constructor(id,comment=""){Object.assign(this,{id,comment,name:"same",width:100,height:100});}}
const comps=[new CompItem(10,"PenQC.card"),new CompItem(20),new CompItem(30)];
const project={activeItem:comps[2],item:i=>comps[i-1],numItems:3,file:{fsName:aep}};
const app={project},doc={text:path},board={text:"card"},seconds={text:""},cfg={duration:2.5};
const working=false,tracked=()=>true,resumePending=()=>false,$={global:{}},watch="test";
const label=()=>({}),field=(_,text)=>{let x={text};inputs.push(x);return x;};
const group=()=>({add:(_,__,items)=>{
    let m={items,preferredSize:{},set selection(index){this.selected={index}},get selection(){return this.selected}};
    menus.push(m);return m;
}});
const trim=s=>s.trim(),brief=s=>s,ink=0,sub=0,brand=0,isCanvas=()=>true,File=()=>({exists:true});
const progress={},state={},summary={},busy=()=>{},monitor=()=>{},describe=()=>{},errors=[];
let problemState=false;
function report(message){errors.push(message);}
function chooseFonts(source,key,importing){assert.equal(importing,true);checked.push(key);return "";}
function helper(cmd){sent.push(cmd.split(" ").pop());return "PENQC_"+"a".repeat(32);}
const read=importTarget({}),[target,scale,pick]=menus;
assert.equal(pick.items.length,2);
request("append","",read());
target.selection=1;target.onChange();scale.selection=1;
request("batch","",read());
target.selection=2;target.onChange();
["合成 & %", "0", "800", "29.97", "13.5"].forEach((s,i)=>inputs[i].text=s);
assert.equal(read(),null);
inputs[1].text="600";
const options=read();
request("append","",options);
assert.deepEqual(errors,[]);
project.dirty=true;
assert.equal(read(),null);
request("append","",options);
assert.equal(errors.length,1);
assert.deepEqual(checked,["card","*","card"]);
console.log(JSON.stringify(sent));
"""
        output = subprocess.check_output([shutil.which("node"), "-"], input=script, encoding="utf8")
        own, existing, custom = [ui.request(payload) for payload in json.loads(output)]
        self.assertIn("--destination=boards", own)
        self.assertIn("--fit=actual", own)
        self.assertIn("--comp-id=30", existing)
        self.assertIn("--project=" + str(self.project), existing)
        self.assertEqual(existing[5], "batch")
        for arg in ("--destination=new", "--comp-name=合成 & %", "--width=600", "--height=800",
                    "--fps=29.97", "--seconds=13.5", "--fit=contain"):
            self.assertIn(arg, custom)

    @unittest.skipUnless(shutil.which("node"), "Node required for panel simulation")
    def test_reused_fonts_and_source_warnings_are_scoped_to_import(self):
        messages = []
        for status in ("changed", "unknown", "current"):
            result = dict(status="pass", message="新增 1 · 复用 1", sourceStatus=status,
                          sourceMessage="核对原稿", versionState=dict(current="V07", pending=0))
            messages.append(ui.feedback("batch", json.dumps(result), 0, True))
        source = ui.panel_template()
        functions = (source[source.index("    function encode("):source.index("    function modal(")] +
                     source[source.index("    function chooseFonts("):source.index("    function request(")] +
                     source[source.index("    function finish("):source.index("    function readResult(")])
        script = functions + "\nconst messages=" + json.dumps(messages) + ";\n" + r"""
const assert=require("node:assert/strict");
class CompItem {constructor(id){this.comment="PenQC."+id;}}
const items=[new CompItem("one"),{comment:"PenQC.two"},new CompItem("a,b"),new CompItem("three")];
const app={project:{get numItems(){return items.length},item:i=>items[i-1]}};
const trim=s=>s.trim(),calls=[];
function helper(cmd){calls.push(decode(cmd.slice(6)));return "PENQC_FONTS\nEND";}
chooseFonts("doc.pen","*"),chooseFonts("doc.pen","*",true),chooseFonts("doc.pen","one",true);
for(let i=0;i<15;i++)items.push(new CompItem("a".repeat(126)+i));
chooseFonts("doc.pen","*",true);
assert.deepEqual(calls,["doc.pen *","doc.pen * one,three","doc.pen one one","doc.pen *"]);
let ledger="original",sourceWarning="keep",pending={},viewed={},wired=true,checkedProject="a",log;
const describe=()=>{},readVersionsSoon=()=>{},report=(...args)=>log=args;
for(const action of ["append","batch"])for(let i=0;i<3;i++){
    finish(action,messages[i]);
    assert.equal(log[1],i!==2);
    assert.equal(log[2],["有新改动","待复核",""][i]);
    assert.equal(log[0],(i===2?"":"核对原稿\n")+"新增 1 · 复用 1");
    assert.equal(ledger,"original");assert.equal(sourceWarning,"keep");
}
"""
        subprocess.run([shutil.which("node"), "-"], input=script, encoding="utf8", check=True)

    @unittest.skipUnless(shutil.which("node"), "Node required for panel simulation")
    def test_board_browsing_keeps_import_failure_until_success_or_document_change(self):
        source = ui.panel_template()
        functions = (source[source.index("    function sourcePicker("):source.index("    var notice=")] +
                     source[source.index("    function trim("):source.index("    function setMode(")] +
                     source[source.index("    function report("):source.index("    function modal(")] +
                     source[source.index("    function waitingForImport("):
                            source.index("\n    }", source.index("    function selectBoard(")) + 6] + "\n" +
                     source[source.index("    function updateSnapshot("):source.index("    function readResult(")])
        script = functions + r"""
const assert=require("node:assert/strict");
const app={project:{},version:"27"},doc={text:"first.pen"},board={text:""},working=false;
let ledger=null,sourceWarning="",pending=null,viewed=null,wired=false,checkedProject="",importIssue=null;
let problemState=false,response=2,labels=[],buttons={},list;
const choose={},browse={},settings={},status={},statusLine={},controls=[],detail={},state={},summary={},progress={};
const File=name=>({name,exists:true}),isCanvas=()=>true,repaint=()=>{},arrange=()=>{},readVersionsSoon=()=>{};
let reader;
const group=()=>({add(){return reader={preferredSize:{},set selection(i){this.item={index:i}},get selection(){return this.item}}}}),
      button=(_,icon,title)=>buttons[title]={enabled:true},dialogAction=()=>{},importTarget=()=>()=>[];
function label(_,value){const item={value};labels.push(item);return item;}
const brand=0,ink=1,sub=2;
function modal(){
    labels=[];
    return {add(){return list={add(){},preferredSize:{},set selection(i){this.item={index:i}},get selection(){return this.item}};},
            close(code){response=code;},
            show(){if(response==="double")list.onDoubleClick();if(response==="pick")buttons["仅选择"].onClick();return response;}};
}
const choices="PENQC/6\nboard a "+encode("Example")+"\nEND\n完成\n找到 1 个画板";
const error="未完成 · Pen 连接失败\n保存后重试";
for(const action of ["append","batch","sync"]){
    finish(action,error);
    for(const input of [2,"double","pick"]){
        response=input;
        finish("boards",choices);
        assert.equal(reader.selection.index,0);
        assert.equal(state.text,"待导入");assert.equal(progress.value,0);
        assert.ok(summary.text.includes(error));assert.ok(labels.some(l=>l.helpTip===error));
        if(input!==2)assert.equal(board.text,"a");
    }
    finish(action,"PENQC/6\nEND\n已导入");
    assert.equal(importIssue,null);
    finish("boards",choices);
    assert.equal(state.text,"待导入");assert.equal(progress.value,0);
    assert.ok(!summary.text.includes(error));assert.ok(!labels.some(l=>l.helpTip===error));
}
finish("batch",error);
doc.text="second.pen";refresh();
finish("boards",choices);
assert.equal(importIssue,null);assert.ok(!summary.text.includes(error));
"""
        subprocess.run([shutil.which("node"), "-"], input=script, encoding="utf8", check=True)
