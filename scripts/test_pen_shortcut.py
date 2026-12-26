"""Exercise the ScriptUI launcher without AE, a keyboard hook, or desktop access."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

import pen_shortcut as ui


class PanelTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.doc = self.root / "文档 & 50% #1.pen"
        self.doc.write_text("{}", encoding="utf-8")
        self.hex = "\n".join(("diff", str(self.doc), "Frame_15", "locked", "2.5")).encode("utf-16-be").hex()

    def test_input_is_one_argument(self):
        args = ui.request(self.hex)
        self.assertEqual(args[args.index("diff") + 1], str(self.doc))
        self.assertIn("--board=Frame_15", args)
        self.assertIn("locked", args)
        with self.assertRaises(ValueError):
            ui.request(self.hex + "&")
        for values in [("other", "", "smart", 2.5), ("diff", "bad&x", "smart", 1),
                       ("status", "", "auto", 2), ("sync", "", "manual", 3.1)]:
            action, board, mode, seconds = values
            with self.assertRaises(ValueError):
                ui.command(action, self.doc, board, mode, seconds)

    def test_panel_is_local_portable_jsx_and_exclusive(self):
        out = self.root / "PenSync.jsx"
        with patch.object(ui, "cache", return_value=self.root), redirect_stdout(io.StringIO()):
            ui.panel(out, self.doc, "Frame_15")
            code = out.read_text(encoding="ascii")
            self.assertIn("Frame_15", code)
            self.assertIn("app.scheduleTask", code)
            self.assertNotIn("__PEN_PANEL__", code)
            self.assertNotIn("#include", code)
            self.assertNotIn("#1.pen", code)
            self.assertNotIn("eval(", code)
            with self.assertRaises(FileExistsError):
                ui.panel(out)

    def test_bad_panel_fragments_never_create_a_partial_panel(self):
        entry = self.root / "pen_panel.jsxinc"
        template = (ui.HERE / entry.name).read_text("utf-8")
        first, second = ui.PANEL_PARTS[:2]
        for name in ui.PANEL_PARTS:
            shutil.copyfile(ui.HERE / name, self.root / name)
        out = self.root / "Panel.jsx"
        with patch.object(ui, "HERE", self.root), patch.object(ui, "cache", return_value=self.root):
            for replacement in ("../external.jsxinc", second, ""):
                entry.write_text(template.replace(first, replacement), encoding="utf-8")
                with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                    ui.panel(out)
                self.assertFalse(out.exists())
            entry.write_text(template, encoding="utf-8")
            for invalid in (" ", '#include "external.jsxinc"'):
                (self.root / first).write_text(invalid, encoding="utf-8")
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    ui.panel(out)
                self.assertFalse(out.exists())

    def test_docked_panel_and_palette_share_the_same_bridge(self):
        with patch.object(ui, "cache", return_value=self.root), redirect_stdout(io.StringIO()):
            for index, mode in enumerate(ui.MODES):
                with self.subTest(mode=mode):
                    out = self.root / ("Panel " + mode + ".jsx")
                    ui.panel(out, mode=mode)
                    source = out.read_text("ascii")
                    config, _ = json.JSONDecoder().raw_decode(source.split("var cfg=", 1)[1])
                    self.assertEqual(config["mode"], index)
                    self.assertEqual(config["file"], "")
                    self.assertIn("host instanceof Panel", source)
                    self.assertIn("win.onResizing=win.onResize", source)
                    self.assertNotIn("http://", source)
                    self.assertNotIn("https://", source)
                    self.assertEqual(source.count("win.show()"), 1)
                    self.assertIn("win.show()", source.split("if(!docked){")[-1])
                    self.assertIn("app.project.dirty", source)

    def test_canvas_and_template_actions_from_the_panel(self):
        for mode in ui.MODES:
            for action in ui.ACTIONS:
                with self.subTest(mode=mode, action=action):
                    payload = "\n".join((action, str(self.doc), "Frame_15", mode, "2.5",
                                          "", "", "", "", "")).encode("utf-16-be").hex()
                    if action in ui.REVIEWS or (mode != "canvas" and action in {"mapping", "pull", "compare"}):
                        with self.assertRaises(ValueError):
                            ui.request(payload)
                        continue
                    argv = ui.request(payload)
                    self.assertEqual(argv[5], action)
                    self.assertIn("--board=Frame_15", argv)
                    self.assertEqual(Path(argv[4]).name, "pen_canvas.py" if
                                     mode == "canvas" or action == "boards" else "pen_sync.py")

    def test_canvas_versions_bridge(self):
        guard = "e" * 64

        def request(action, target="V03", token=guard, name="", title="", author="", note="", mode="canvas"):
            values = [action, str(self.doc), "Frame_15", mode, "2.5", "", "", "", target, "",
                      token, name, title, author, note]
            return ui.request("\n".join(values).encode("utf-16-be").hex())

        for action in ui.REVIEWS:
            with self.subTest(action=action):
                options = dict(fork=dict(name="新方案 & 50%"),
                               annotate=dict(title="  改字号  ", author="人工 + AI"),
                               reject=dict(note="第 2 屏缩进"), approve=dict(note="通过")).get(action, {})
                argv = request(action, **options)
                self.assertEqual(argv[5], action)
                self.assertIn("--target=V03", argv)
                self.assertIn("--guard=" + guard, argv)
                self.assertNotIn("--open-copy", argv)
                self.assertEqual("--local" in argv, action == "fork")
                if action == "fork":
                    measured = request(action, mode="canvas-measured", **options)
                    self.assertIn("--open-copy", measured)
                    self.assertIn("--measure", measured)
                for name, value in options.items():
                    self.assertIn("--" + name + "=" + value.strip(), argv)
                for invalid in [dict(mode="manual"), dict(token=""), dict(token="g"*64), dict(target="../V03")]:
                    with self.assertRaises(ValueError):
                        request(action, **options, **invalid)
        self.assertNotIn("--open-copy", request("rollback", token=""))
        self.assertNotIn("--open-copy", ui.command("pull", str(self.doc), "Frame_15", "canvas", 2.5))
        for action, options in [
            ("sync", {}), ("fork", {}), ("fork", dict(name="x" * 33)), ("annotate", dict(author="AI")),
            ("review", dict(title="x")), ("approve", dict(note="a\nb")), ("reject", dict(note=" ")),
            ("reject", dict(note="x" * 301)), ("archive", dict(note="y"))
        ]:
            with self.subTest(action=action, options=options), self.assertRaises(ValueError):
                request(action, **options)

    @unittest.skipUnless(shutil.which("node"), "Node needed for ScriptUI review checks")
    def test_panel_version_receipt_is_scoped_and_expires(self):
        row = dict(revision="V03", previous="V01", branch="玻璃 方案", summary="新增 1，修改 2", title="中英 50%",
                   note="需复检", author="AI", status="待审核", token="a"*64, accepted=True,
                   thumbnail="test/核验/V03_thumb.png", tip=True, confirmed=False, canArchive=True)
        status = ui.headers(dict(revision="V01", history=[row]), "status")
        self.assertTrue(status[1].startswith("revision V03 V01 0 1 "))
        report = "test/核验/V03_review-123456789abc.html"
        headers = ui.headers(dict(revision="V03", guard=row["token"], report=report), "review")
        restricted = dict(status="pass", revision="V03", guard=row["token"], report=report, reviewBlocked=True)
        blocked = ui.feedback("review", json.dumps(restricted), 0, True)
        legacy = ui.feedback("review", json.dumps(restricted), 0, True, versions=False)
        for output in (blocked, legacy):
            self.assertNotIn(row["token"], output)
            self.assertIn("无法采用或退回", output)
            self.assertIn(report, output)
        self.assertNotIn("PENQC/6", legacy)
        self.assertEqual(ui.headers(dict(restricted, reviewBlocked=False), "review", versions=False), headers)
        design = ui.headers(dict(file="test/Pen-branch-V03-12345678.pen"), "fork")
        source = ui.panel_template()
        logic = (source[source.index("    function decode("):source.index("    function modal(")] +
                 source[source.index("    var viewed=null;"):source.index("    function historyAction(")] +
                 source[source.index("    function updateSnapshot("):source.index("    function readResult(")])
        js = "const data=" + json.dumps([status, headers, design, blocked]) + ";\n" + logic + r"""
const assert = require('node:assert/strict');
const doc={text:'test/source.pen'},board={text:'BoardA'};
let pending={},wired=true,calls=[],opened=[],canOpen=true,sourceWarning="",log=[];
const trim=s=>s.trim(), request=action=>calls.push(action), report=(...a)=>log=a, describe=()=>{};
const Folder=path=>({fsName:path});
const File=path=>({name:path.split('/').pop(),fsName:path,exists:true,parent:Folder(path.slice(0,path.lastIndexOf('/'))),
  execute(){opened.push(path);return canOpen;}});
let r=versionRow(data[0][1].split(" "));
assert.equal(r.branch,"玻璃 方案");
assert.equal(r.thumb,"test/核验/V03_thumb.png"); assert.equal(r.author,"AI");
assert.equal(r.summary,"新增 1，修改 2"); assert.equal(r.canArchive,true);assert.equal(r.returned,true);
assert.equal(reviewState(r).ready,false);
canOpen=false;finish('review',data[1].join('\n'));assert.equal(reviewState(r).ready,false);
canOpen=true;finish('review',data[1].join('\n'));assert.equal(reviewState(r).ready,true);
assert.deepEqual(calls,["status"]);
assert.equal(opened[0],"test/核验/V03_review-123456789abc.html");
assert.throws(()=>evidenceFile('test/other/V03_thumb.png',/\.png$/));
for(const patch of [{guard:'b'.repeat(64)},{tip:false},{archived:true},{id:'V02'},{status:'已退回'},{canReview:false}])
    assert.equal(reviewState({...r,...patch}).ready,false);
board.text="BoardB";assert.equal(reviewState(r).ready,false);board.text="BoardA";
doc.text="test/other.pen";assert.equal(reviewState(r).ready,false);doc.text="test/source.pen";
finish("review",data[3]);
assert.equal(viewed,null);assert.equal(reviewState(r).ready,false);
assert.equal(opened.at(-1),opened[0]);assert.equal(opened.length,3);assert.deepEqual(calls,["status"]);
assert.match(log[0],/无法采用或退回/);assert.equal(log[1],true);assert.equal(log[2],"仅供查看");
finish('review',data[1].join('\n'));assert.equal(reviewState(r).ready,true);
finish('fork',data[2].join('\n'));
assert.equal(doc.text,"test/Pen-branch-V03-12345678.pen");
assert.equal(viewed,null);assert.equal(pending,null);assert.equal(wired,false);
"""
        result = subprocess.run([shutil.which("node"), "-"], input=js, encoding="utf-8",
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which("node"), "Node needed for ScriptUI status checks")
    def test_live_version_is_independent_of_reviewed_version_and_stale_source(self):
        board = dict(branch="试排 A · 50%", current="V08", confirmed="V05", pending=2)
        older = dict(revision="V07", previous="V06", branch=board["branch"], tip=False,
                     status="已有新版", latest="V08", canReview=False, token="b"*64)
        status = ui.headers(dict(revision="V08", versionState=board, history=[older]), "status")
        adopted = ui.headers(dict(revision="V09", versionState=dict(board, confirmed="V09", pending=1)), "approve")
        data = dict(status="pass", revision="V08", versionState=board, message="重开通过",
                    sourceStatus="changed", sourceMessage="源稿已更新")
        def response(state):
            message = "重开通过" if state == "current" else "源稿已更新\n重开通过"
            return ui.feedback("sync", json.dumps(dict(data, sourceStatus=state, message=message)), 0, True)
        unchanged = ui.feedback("sync", json.dumps(dict(status="unchanged", versionState=board)), 0, True)
        self.assertNotIn("ledger ", ui.feedback("sync", json.dumps(data), 0, True, versions=False))
        self.assertNotIn("source ", ui.feedback("sync", json.dumps(data), 0, True, versions=False))
        source = ui.panel_template()
        logic = (source[source.index("    function decode("):source.index("    function modal(")] +
                 source[source.index("    var viewed=null;"):source.index("    function historyAction(")] +
                 source[source.index("    function updateSnapshot("):source.index("    function readResult(")])
        inputs = [status, adopted, response("changed"), response("current"), response("unknown"), unchanged]
        js = "const data=" + json.dumps(inputs) + ";\n" + logic + r"""
const assert=require("node:assert/strict");
let ledger=null,sourceWarning="",pending=null,wired=true,lastPen="",checkedProject="",details="",state={};
const doc={text:"test/source.pen"},board={text:"BoardA"},app={project:{file:{fsName:"Pen_V08.aep"}}};
const trim=s=>s.trim(),describe=()=>{},arrange=()=>{},report=s=>details=s;
const old=versionRow(data[0][1].split(" "));
assert.equal(old.status,"已有新版");assert.equal(old.latest,"V08");assert.equal(old.canReview,false);
assert.equal(reviewState(old).eligible,false);
const tip={...old,id:"V08",tip:true,status:"待审核",canReview:true};
assert.equal(latestIndex([old,tip],old),1);
assert.equal(latestIndex([old,{...tip,branch:"其他方案"}],old),-1);
assert.equal(latestIndex([old,{...tip,archived:true}],old),-1);
assert.equal(latestIndex([old,tip],tip),-1);
assert.equal(reviewState({...tip,canReview:false}).eligible,false);
assert.match(reviewHint(reviewState(old),false,old.latest),/仅供查阅.*查看 V08/);
assert.match(reviewHint(reviewState(old),false,""),/历史记录/);
assert.match(reviewHint(reviewState(tip),true,""),/请先保存/);
assert.match(reviewHint(reviewState(tip),false,""),/先查看差异/);
assert.match(reviewHint({eligible:true,ready:true},false,""),/只更新确认稿/);
finish("snapshot",data[0].join("\n"));assert.equal(details,"");
assert.deepEqual(ledger,{branch:"试排 A · 50%",current:"V08",confirmed:"V05",pending:2});
finish("sync",data[2]);assert.equal(sourceWarning,"有新改动");assert.equal(wired,false);
assert.match(details,/^源稿已更新/);assert.equal(details.match(/源稿已更新/g).length,1);
finish("approve",data[1].join("\n"));
assert.equal(ledger.current,"V08");assert.equal(ledger.confirmed,"V09");assert.equal(ledger.pending,1);
assert.equal(sourceWarning,"有新改动");assert.equal(doc.text,"test/source.pen");
finish("sync",data[3]);assert.equal(sourceWarning,"");assert.equal(wired,true);
finish("sync",data[4]);assert.equal(sourceWarning,"待复核");assert.equal(wired,false);
finish("sync",data[5]);assert.equal(sourceWarning,"");assert.equal(wired,false);assert.match(details,/无变化/);
"""
        result = subprocess.run([shutil.which("node"), "-"], input=js, encoding="utf-8",
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which("node"), "Node needed for the ScriptUI timer simulation")
    def test_panel_drops_closed_and_unreadable_jobs(self):
        source = ui.panel_template()
        # Use the actual timer handlers without starting AE, accessing a Pen file or launching a worker.
        handlers = (source[source.index("    function stopWatching("):source.index("    function report(")] +
                    source[source.index("    function tracked("):source.index("    function request(")])
        js = """
const assert = require("node:assert/strict");
let t=0, ticks=[], messages=[], redraws=0;
const Date = function(){this.getTime=()=>t;};
const File=()=>({exists:true}), readResult=()=>null;
const win={}, $={global:{}}, watch="testWatch", cfg={cache:"test"};
let task=null, working=true;
const app={scheduleTask(callback){ticks.push(callback);return 1;},
           cancelTask(id){assert.equal(id,1);ticks=[];}};
function busy(v){working=v;redraws++;}
function report(msg,problem){messages.push(problem);}
""" + handlers + """
monitor("a","diff");
const late=$.global[watch];
win.onClose();
assert.equal(ticks.length,0);
assert.equal($.global[watch],undefined);
assert.equal(redraws,0);
late();
assert.equal(messages.length,0);
working=true;
monitor("b","boards");
$.global[watch]();
assert.equal(ticks.length,1);
t=600001;
$.global[watch]();
assert.equal(ticks.length,0);
assert.equal($.global[watch],undefined);
assert.deepEqual(messages,[true]);
assert.equal(working,false);
"""
        result = subprocess.run([shutil.which("node"), "-"], input=js, encoding="utf-8",
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which("node"), "Node needed for ScriptUI recovery checks")
    def test_panel_late_results_and_restart_never_replay(self):
        source = ui.panel_template()
        logic = (source[source.index("    function stopWatching("):source.index("    function report(")] +
                 source[source.index("    function encode("):source.index("    function modal(")] +
                 source[source.index("    function tracked("):source.index("    choose.onClick=function(")])
        js = r"""
const assert=require('node:assert/strict');
let now=0, count=0, task=null, working=false, finished=[], logs=[], helpers=[];
const Date=function(){this.getTime=()=>now;};
const app={scheduleTask(){return ++count;},cancelTask(){}},win={},$={global:{}},watch='timer';
const cfg={cache:'test'}, store={}, doc={text:'other.pen'}, board={text:'A'}, state={}, progress={}, summary={}, detail={};
let wired=true,pending={},viewed={},ledger={},sourceWarning="";
const isCanvas=()=>false,describe=()=>{};
const File=path=>({path,get exists(){return path in store;},remove(){return delete store[path];}});
const readResult=f=>store[f.path]??null, report=(...a)=>logs.push(a);
const busy=x=>working=x, trim=s=>s.trim(), finish=(a,m)=>finished.push([a,m]),repaint=()=>{};
const helper=op=>helpers.push(op);
const marker='test/panel.pending', first='a'.repeat(32), second='b'.repeat(32);
const result=t=>'test/'+t+'.txt', ready='PENQC/6\nEND\n完成  V03';
""" + logic + r"""
function register(t){store[marker]=t+' sync '+now+' '+encode('原稿.pen')+' A';}
function begin(t){register(t);busy(true);monitor(t,'sync');return $.global[watch];}

// A late timer still consumes a complete response before declaring timeout.
let timer=begin(first);
store[result(first)]=ready;
now=601000;timer();
assert.equal(working,false);
assert.equal(logs.at(-1)[1],false);assert.match(logs.at(-1)[0],/V03/);
assert.equal(marker in store,false);assert.equal(result(first) in store,false);
assert.equal(finished.length,0);

// A timeout without output leaves a recoverable receipt. A write click only checks it.
let late=begin(second);
now+=600000;late();assert.equal(working,false);
assert.equal(marker in store,true);
request('sync');assert.match(logs.at(-1)[0],/待核对/);
store[result(second)]=ready;request('rollback');
assert.equal(helpers.length,0);assert.equal(marker in store,false);
assert.equal(doc.text,'other.pen');assert.equal(finished.length,0);

// A closed panel leaves the pending ticket. An obsolete timer cannot consume newer work.
let closed=begin(first);win.onClose();
assert.equal(marker in store,true);store[result(first)]='未完成 · 错误';
resumePending(false);assert.equal(logs.at(-1)[1],true);assert.match(logs.at(-1)[0],/错误/);
timer=begin(second);closed();assert.equal(working,true);assert.equal(marker in store,true);
store[result(second)]=ready;timer();
assert.deepEqual(finished,[['sync',ready]]);assert.equal(marker in store,false);

// A delayed callback cannot claim a newer panel's ticket or clear it by mistake.
timer=begin(first);register(second);now+=600001;
store[result(first)]=store[result(second)]=ready;timer();
assert.equal(activeTicket().ticket,second);assert.equal(clearTicket(first),false);
assert.equal(store[result(second)],ready);assert.equal(helpers.length,0);

// Late warnings lead the compact display. Never replay any command or attach
// the result to another board, even when the source file is shared.
doc.text="原稿.pen";
const countBefore=finished.length;
const warning=(status,msg)=>"PENQC/6\nsource "+status+" "+encode(msg)+
    "\ndesign "+encode("other.pen")+"\nEND\n完成  V03\n"+msg+"\n重开通过";
for(const [status,msg,caption] of [["changed","源稿已更新","有新改动"],["unknown","素材无法核对","待复核"]]){
    register(second);store[result(second)]=warning(status,msg);resumePending(false);
    assert.equal(sourceWarning,caption);assert.equal(wired,false);assert.equal(viewed,null);
    assert.equal(logs.at(-1)[1],true);assert.equal(logs.at(-1)[2],caption);
    assert.ok(logs.at(-1)[0].startsWith("上次任务 · "+msg));assert.equal(logs.at(-1)[0].split(msg).length,2);
}
board.text="B";register(second);store[result(second)]=warning("changed","原稿已更新");resumePending(false);
assert.equal(logs.at(-1)[2],"有新改动");assert.equal(sourceWarning,"待复核");
board.text="A";register(second);store[result(second)]=ready;resumePending(false);
assert.equal(sourceWarning,"");assert.equal(logs.at(-1)[1],false);
register(second);store[result(second)]="PENQC/6\nreport 0020 V03 blocked\nEND\n报告仅供查看";
resumePending(true);assert.equal(logs.at(-1)[2],"仅供查看");assert.equal(logs.at(-1)[1],true);
assert.equal(doc.text,"原稿.pen");assert.equal(finished.length,countBefore);assert.equal(helpers.length,0);
"""
        result = subprocess.run([shutil.which("node"), "-"], input=js, encoding="utf-8",
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_async_fork_uses_fixed_worker_and_ticket(self):
        with patch.object(ui.subprocess, "Popen") as popen, redirect_stdout(io.StringIO()) as log:
            ui.launch(self.hex)
            args = popen.call_args[0][0]
            self.assertNotIn("shell", popen.call_args[1])
            self.assertEqual(args[-3:], ["dispatch", log.getvalue().strip()[6:], self.hex])
            self.assertEqual(popen.call_args[1]["stdout"], subprocess.DEVNULL)
            with self.assertRaises(ValueError):
                ui.dispatch("../fake", self.hex)

    def test_success_and_error_feedback(self):
        ticket = "e" * 32
        result = dict(status="pass", revision="V03", board="Frame_15",
                      diff=dict(added=["a", "b"], removed=["c"], moved=[], changed=["d"]))
        outputs = iter([(0, json.dumps(result).encode()), (1, b'{"message":"conflict"}'), (1, b"not json")])

        def worker(*args, **kwargs):
            code, raw = next(outputs)
            kwargs["stdout"].write(raw)
            return Mock(returncode=code)

        with patch.object(ui, "cache", return_value=self.root), patch.object(ui.subprocess, "Popen", worker):
            ui.dispatch(ticket, self.hex)
            text = (self.root / (ticket + ".txt")).read_text("utf-8")
            self.assertIn("V03", text)
            self.assertIn("新增 2", text)
            self.assertIn("移除 1", text)
            with self.assertRaises(FileExistsError):
                ui.dispatch(ticket, self.hex)
            self.assertIn("conflict", ui.run(ui.request(self.hex)))
            self.assertIn("未完成", ui.run(ui.request(self.hex)))
            self.assertEqual(list(self.root.glob("*.reply")), [])

    def test_deadline_keeps_the_lease_holder_alive_and_collects_only_complete_json(self):
        payload = "\n".join(("sync", str(self.doc), "", "canvas", "2.5", "", "", "", "", "")).encode("utf-16-be").hex()
        ticket = "b" * 32
        marker = self.root / "panel.pending"
        with patch.object(ui, "cache", return_value=self.root), patch.object(ui.subprocess, "Popen") as popen, \
                patch.object(ui.secrets, "token_hex", return_value=ticket), redirect_stdout(io.StringIO()) as log:
            ui.launch(payload, watch=True)
            self.assertEqual(marker.read_text("ascii").split(" ")[:2], [ticket, "sync"])
            ui.launch(payload, watch=True)
            self.assertIn("PENQC_PENDING", log.getvalue())
            self.assertIn("未重复提交", ui.run(ui.request(payload)))
            popen.assert_called_once()
            child = popen.return_value
            child.communicate.side_effect = subprocess.TimeoutExpired("worker", ui.WORKER_SECONDS)
            ui.dispatch(ticket, payload)
            self.assertEqual(popen.call_args.kwargs["env"]["PENQC_TICKET"], ticket)
            child.communicate.assert_called_once_with(timeout=ui.WORKER_SECONDS)
            child.kill.assert_not_called()
            child.terminate.assert_not_called()
            output = self.root / (ticket + ".txt")
            reply = self.root / (ticket + ".reply")
            self.assertIn("待核对", output.read_text("utf8"))
            reply.write_bytes(b'{"status":"pass","revision":"V02"}')
            ui.collect(ticket)
            self.assertIn("待核对", output.read_text("utf8"))
            reply.write_bytes(reply.read_bytes() + b"\r\n")
            ui.collect(ticket)
            self.assertIn("PENQC/6\nEND\n完成  V02", output.read_text("utf8"))
            self.assertFalse(reply.exists())
            self.assertEqual(popen.call_count, 2)

    def test_interrupted_panel_claim_cannot_leave_an_incomplete_global_ticket(self):
        payload = "\n".join(("sync", str(self.doc), "", "canvas", "2.5")).encode("utf-16-be").hex()
        with patch.object(ui, "cache", return_value=self.root), patch.object(ui.subprocess, "Popen") as popen, \
                patch.object(Path, "rename", side_effect=OSError("full")), \
                patch.object(ui.os, "link", side_effect=OSError("full")):
            with self.assertRaisesRegex(OSError, "full"):
                ui.launch(payload, watch=True)
            popen.assert_not_called()
            self.assertFalse((self.root / "panel.pending").exists())
            self.assertFalse(list(self.root.glob("*.starting")))

    def test_failed_launch_and_duplicate_dispatch_do_not_start_another_command(self):
        payload = "\n".join(("sync", str(self.doc), "", "canvas", "2.5")).encode("utf-16-be").hex()
        with patch.object(ui, "cache", return_value=self.root), patch.object(ui.subprocess, "Popen") as popen:
            popen.side_effect = OSError("not started")
            with self.assertRaises(OSError):
                ui.launch(payload, watch=True)
            self.assertFalse((self.root / "panel.pending").exists())
            ticket = "7" * 32
            (self.root / (ticket + ".partial")).touch()
            with self.assertRaises(FileExistsError):
                ui.dispatch(ticket, payload)
            popen.assert_called_once()

    def test_shortcut_only_fires_in_pen_and_releases_registration(self):
        api = Mock()
        user = api.user32
        args = ui.command("sync", self.doc, "Frame_15", "smart", 2.5)

        def event(msg, *rest):
            msg._obj.wParam = 1
            return True

        user.PeekMessageW.side_effect = event
        active = [False, True, True, True, KeyboardInterrupt()]
        with patch.object(ui.ctypes, "windll", api, create=True), redirect_stdout(io.StringIO()), \
                patch.object(ui, "foreground_pen", side_effect=active), patch.object(ui.time, "sleep"), \
                patch.object(ui, "run") as run, self.assertRaises(KeyboardInterrupt):
            ui.hotkey(args)
        run.assert_called_once_with(args)
        self.assertEqual(user.RegisterHotKey.call_count, 2)
        self.assertEqual(user.UnregisterHotKey.call_count, 2)

    def test_hotkey_requires_rebinding_after_switching_walkthrough_files(self):
        api = Mock()
        user, kernel = api.user32, api.kernel32
        old, new = (self.root / f"poster-{i}.pen" for i in (0, 1))
        old.touch()
        new.touch()

        def title(hwnd, buf, size):
            buf.value = next(titles)
            return len(buf.value)

        def image(handle, flags, buf, length):
            buf.value = str(self.root / "Pen.exe")
            return True

        def event(msg, *args):
            msg._obj.wParam = 1
            return True

        user.GetWindowTextW.side_effect = title
        kernel.QueryFullProcessImageNameW.side_effect = image
        user.PeekMessageW.side_effect = event
        for target, other in ((old, new), (new, old)):
            argv = ui.command("sync", target, "", "canvas", 2.5)
            # Wrong tab, switch away between registration and delivery, then valid hotkey.
            titles = iter([other.name, target.name, other.name, target.name, target.name])
            user.PeekMessageW.reset_mock()
            delivered = []
            def capture(command):
                delivered.append((user.PeekMessageW.call_count, command))

            with self.subTest(bound=target.name), patch.object(ui.ctypes, "windll", api, create=True), \
                    patch.object(ui.time, "sleep", side_effect=[None, None, KeyboardInterrupt]), \
                    patch.object(ui, "run", side_effect=capture), redirect_stdout(io.StringIO()), \
                    self.assertRaises(KeyboardInterrupt):
                ui.hotkey(argv)
            self.assertEqual(delivered, [(3, argv)])
            self.assertIn(str(target), argv)
            self.assertNotIn(str(other), argv)

    def test_shortcut_conflict_is_not_stolen(self):
        api = Mock()
        api.user32.RegisterHotKey.return_value = False
        with patch.object(ui.ctypes, "windll", api, create=True), redirect_stdout(io.StringIO()), \
                patch.object(ui, "foreground_pen", return_value=True), self.assertRaises(RuntimeError):
            ui.hotkey(ui.command("sync", self.doc, "", "smart", 2.5))
        api.user32.UnregisterHotKey.assert_not_called()


if __name__ == "__main__":
    unittest.main()
