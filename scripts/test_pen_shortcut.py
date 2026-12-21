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
            self.assertNotIn("#1.pen", code)
            self.assertNotIn("eval(", code)
            with self.assertRaises(FileExistsError):
                ui.panel(out)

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
                self.assertEqual("--open-copy" in argv, action == "fork")
                for name, value in options.items():
                    self.assertIn("--" + name + "=" + value.strip(), argv)
                for invalid in [dict(mode="manual"), dict(token=""), dict(token="g"*64), dict(target="../V03")]:
                    with self.assertRaises(ValueError):
                        request(action, **options, **invalid)
        self.assertIn("--open-copy", request("rollback", token=""))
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
        design = ui.headers(dict(file="test/Pen-branch-V03-12345678.pen"), "fork")
        source = (Path(ui.__file__).parent / "pen_panel.jsxinc").read_text("utf-8")
        logic = (source[source.index("    function decode("):source.index("    function modal(")] +
                 source[source.index("    var viewed=null;"):source.index("    function historyAction(")] +
                 source[source.index("    function finish("):source.index("    function readResult(")])
        js = "const data=" + json.dumps([status, headers, design]) + ";\n" + logic + r"""
const assert = require('node:assert/strict');
const doc={text:'test/source.pen'},board={text:'BoardA'};
let pending={},wired=true,calls=[],opened=[],canOpen=true;
const trim=s=>s.trim(), request=action=>calls.push(action), report=()=>{}, describe=()=>{};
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
for(const patch of [{guard:'b'.repeat(64)},{tip:false},{archived:true},{id:'V02'},{status:'已退回'}])
    assert.equal(reviewState({...r,...patch}).ready,false);
board.text="BoardB";assert.equal(reviewState(r).ready,false);board.text="BoardA";
doc.text="test/other.pen";assert.equal(reviewState(r).ready,false);doc.text="test/source.pen";
finish('fork',data[2].join('\n'));
assert.equal(doc.text,"test/Pen-branch-V03-12345678.pen");
assert.equal(viewed,null);assert.equal(pending,null);assert.equal(wired,false);
"""
        result = subprocess.run([shutil.which("node"), "-"], input=js, encoding="utf-8",
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which("node"), "Node needed for the ScriptUI timer simulation")
    def test_panel_drops_closed_and_unreadable_jobs(self):
        source = (Path(ui.__file__).parent / "pen_panel.jsxinc").read_text("utf-8")
        # Use the actual timer handlers without starting AE, accessing a Pen file or launching a worker.
        handlers = (source[source.index("    function stopWatching("):source.index("    function report(")] +
                    source[source.index("    function monitor("):source.index("    function request(")])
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
        with patch.object(ui, "cache", return_value=self.root), patch.object(ui.subprocess, "run") as call:
            call.return_value = subprocess.CompletedProcess([], 0, json.dumps(result).encode())
            ui.dispatch(ticket, self.hex)
            text = (self.root / (ticket + ".txt")).read_text("utf-8")
            self.assertIn("V03", text)
            self.assertIn("新增 2", text)
            self.assertIn("移除 1", text)
            with self.assertRaises(FileExistsError):
                ui.dispatch(ticket, self.hex)
            call.return_value = subprocess.CompletedProcess([], 1, b'{"message":"conflict"}')
            self.assertIn("conflict", ui.run(ui.request(self.hex)))
            call.return_value = subprocess.CompletedProcess([], 1, b"not json")
            self.assertIn("未完成", ui.run(ui.request(self.hex)))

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

    def test_shortcut_conflict_is_not_stolen(self):
        api = Mock()
        api.user32.RegisterHotKey.return_value = False
        with patch.object(ui.ctypes, "windll", api, create=True), redirect_stdout(io.StringIO()), \
                patch.object(ui, "foreground_pen", return_value=True), self.assertRaises(RuntimeError):
            ui.hotkey(ui.command("sync", self.doc, "", "smart", 2.5))
        api.user32.UnregisterHotKey.assert_not_called()


if __name__ == "__main__":
    unittest.main()
