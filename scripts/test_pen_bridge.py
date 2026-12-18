"""Offline wrap and synchronization regression tests, with fictitious data."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pen_bridge import compatible, decide, inspect, joined, prepare, repair, verify_motion, sync_plan


def fixture():
    def node(name, kind="frame", parent=None):
        return dict(name=name, id=name.replace(".",""), type=kind, parent=parent,
                    fill="#303030", bounds=dict(x=10,y=10,width=360,height=90))

    def text(name, parent):
        return dict(node(name,"text",parent), fontFamily="Microsoft YaHei",fontSize=24,
                    content="月光\n（东）",lineHeight=1.2)
    return dict(board="board", source="sample", revision="V01", nodes=[
        node("board"), text("A.caption","board"), node("A.panel",parent="board"),
        node("accent","rectangle","Apanel"), node("rule","rectangle","Apanel"),
        text("title","Apanel"),node("A.list",parent="Apanel"),
        dict(node("A.row.1",parent="Alist"),padding=[0,20,0,10]),
        text("product","Arow1")])


def list_fixture(ids):
    doc = fixture()
    row, text = doc["nodes"][-2:]
    doc["nodes"] = doc["nodes"][:-2]
    doc["nodes"][2]["bounds"]["height"] = 1200
    doc["nodes"][-1].update(layout="vertical",gap=10)
    for i, rid in enumerate(ids):
        item = dict(row,id=rid,bounds=dict(row["bounds"],x=0,y=i*100,width=300))
        label = dict(text, id=rid+"_label",parent=rid)
        doc["nodes"].extend([item,label])
    inspect(doc,Path.cwd())
    return doc


class PenBridgeTests(unittest.TestCase):
    def test_insert_remove_reorder_by_id(self):
        a,b=list_fixture("abcdef"),list_fixture("gcabdefh")
        compatible(a,b)
        p=sync_plan(b,a,{},"smart",2.5)
        self.assertEqual([v["start"] for v in p["actions"].values()],[0,6,13,19,26,32,39,45])
        self.assertEqual(p["actions"]["c"]["action"],"keep")
        self.assertEqual(p["actions"]["g"]["action"],"add")
        compatible(b,a)
        q=sync_plan(a,b,{},"locked",2.5)
        self.assertEqual(set(q["retire"]),{"g","h"})
        saved={"archive":[dict(id=k,signature=s) for k,s in q["retire"].items()]}
        restored=sync_plan(b,a,saved,"manual",2.5)
        self.assertEqual(restored["actions"]["g"]["action"],"restore")
        saved["archive"][0]["signature"]="conflict"
        with self.assertRaisesRegex(ValueError,"Archived ID"):
            sync_plan(b,a,saved,"smart",2.5)

    def test_reject_cross_binding_and_bad_geometry(self):
        doc=list_fixture("abc")
        with self.assertRaisesRegex(ValueError,"All row"):
            compatible(doc,list_fixture("xyz"))
        b=list_fixture("ba")
        b["nodes"][-1]["id"]="c_label"
        with self.assertRaisesRegex(ValueError,"Changed cell"):
            compatible(doc,b)
        with self.assertRaisesRegex(ValueError,"Insufficient"):
            sync_plan(doc,None,{},"smart",1)
        fails=list_fixture("abcdef")
        fails["nodes"][2]["bounds"]["height"]=400
        with self.assertRaisesRegex(ValueError,"outside panel"):
            sync_plan(fails,None,{},"smart",2.5)
        doc["nodes"][-2]["bounds"]["y"]-=15
        with self.assertRaisesRegex(ValueError,"order"):
            sync_plan(doc,None,{},"smart",2)

    def test_static_manual_row_needs_explicit_timing_before_smart(self):
        row = dict(id="x", layerId=1, parentId=2, cellId=3, motionName="x",
                   span=[0,0,4], extra=[], keys=[[],[]], timing=None, samples=[[0,0,100]]*120)
        plan = dict(mode="smart", frames=75, retire={}, actions={"x":dict(action="keep", start=0)})
        with self.assertRaisesRegex(ValueError, "Timing mismatch"):
            verify_motion([row], [row], plan)
        for mode in ("locked", "manual"):
            verify_motion([row], [row], dict(plan, mode=mode))
        plan["actions"]["x"]["action"] = "restore"
        with self.assertRaisesRegex(ValueError, "Timing mismatch"):
            verify_motion([], [row], plan)

    def test_retime_preserves_local_curve_and_identity(self):
        row=dict(id="x",layerId=12,parentId=13,cellId=14,motionName="custom",
                 keys=[[[0,0],[1,100]]],samples=[[min(f,30)] for f in range(120)],
                 extra=[],span=[0,0,4],timing=[0,1])
        shifted=dict(row, keys=[[[.2,0],[1.2,100]]],timing=[.2,1.2],
                     samples=[[max(0,min(f-6,30))] for f in range(120)])
        plan=dict(mode="smart",actions={"x":dict(action="keep", start=6)},frames=75,retire={})
        verify_motion([row],[shifted],plan)
        for change in (dict(layerId=22),dict(keys=[[[.2,0],[1.2,99]]]),dict(samples=[[0]]*120)):
            with self.assertRaises(ValueError):
                verify_motion([row],[dict(shifted,**change)],plan)
        with self.assertRaises(ValueError):
            verify_motion([row],[shifted],dict(plan,mode="locked"))
        verify_motion([row],[row],dict(plan,mode="locked"))

    def setUp(self):
        self.t = {"content":"北风\n（四号）","joined":"北风（四号）","keep":False,"id":"card"}

    def test_ink_not_advance(self):
        self.t["bounds"] = {"width": 445}
        self.assertEqual(decide(self.t, 407.3, 410), "北风（四号）")
        self.assertEqual(decide(self.t, 410, 410), "北风（四号）")
        self.assertEqual(decide(self.t, 410.01, 410), self.t["content"])

    def test_missing_width_is_never_a_pass(self):
        for width in (None,0,False,float("inf"),float("nan")):
            with self.assertRaisesRegex(ValueError,"missing.wrapWidth"):
                decide(self.t, width, 100)

    def test_paragraph_semantics(self):
        self.t["keep"] = True
        self.assertEqual(decide(self.t, 50, 450), self.t["content"])
        self.assertEqual(joined("North \r\nPole"), "North Pole")
        with self.assertRaises(ValueError):
            joined("North\nPole")

    def test_id_and_order_conflicts(self):
        a = fixture()
        for field in ("id","parent","name"):
            b = deepcopy(a)
            b["nodes"][-2][field] = "changed"
            with self.assertRaises(ValueError):
                compatible(a,b)
        b = deepcopy(a)
        b["nodes"][-1]["fontSize"] += 2
        compatible(a,b)

    def test_same_name_asset_change(self):
        a = fixture()
        window = dict(a["nodes"][2],id="slot",name="window",parent="Arow1")
        image = dict(window,id="icon",name="image",type="rectangle",parent="slot",
                     fill=dict(url="moon.png",transform=[1,0,0,1,0,0],mode="contain"))
        a["nodes"].extend([window,image])
        a["assets"] = {"moon.png":hashlib.sha256(b"before").hexdigest()}
        with TemporaryDirectory() as root:
            path = Path(root).resolve()
            (path/"moon.png").write_bytes(b"after")
            with self.assertRaisesRegex(ValueError, "Image missing"):
                inspect(a,path)

    def test_inherit_keep_and_quote_script(self):
        with TemporaryDirectory() as folder:
            q = Path(folder).resolve()/"核验"
            q.mkdir()
            a = fixture()
            ts = [dict(id=n["id"],keepBreak=n["name"]=="product",content=n["content"],singleWidth=None)
                  for n in a["nodes"] if n["type"]=="text"]
            def write(name, data):
                (q/name).write_text(json.dumps(data), encoding="utf8")
            write("V01_layout.json",a)
            write("V01_AE.json",dict(texts=ts,revision="V01",source=a["source"]))
            a["revision"] = "V02"
            a["nodes"][-1]["content"] = '文字\n#include "other.jsx"'
            write("V02_layout.json",a)
            path = prepare(q/"V02_layout.json","V01")
            code = path.read_text("ascii")
            job, _ = json.JSONDecoder().raw_decode(code.split("var job = ")[1])
            self.assertNotIn("#include",code)
            self.assertTrue(job["current"]["nodes"][-1]["keep"])
            with self.assertRaises(FileExistsError):
                prepare(q/"V02_layout.json","V01")

    def test_repair_preserves_original_and_other_labels(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            q = root/"核验"
            q.mkdir()
            doc, path = root/"sky.pen", q/"V01_layout.json"
            a = fixture()
            original = a["nodes"][-1]
            other = dict(original, id="manual")
            board = dict(a["nodes"][0], children=[original, other])
            raw = json.dumps({"children":[board]}, ensure_ascii=False).encode("utf8")
            doc.write_bytes(raw)
            a["source"] = hashlib.sha256(raw).hexdigest()
            path.write_text(json.dumps(a), encoding="utf8")
            result = {"status":"pass","merged":[{"id":original["id"]}]}
            with patch("pen_bridge.check",return_value=result):
                out = repair(path, doc)
                self.assertEqual(out, root/"sky-V01-reflow.pen")
                rows = json.loads(out.read_text("utf8"))["children"][0]["children"]
                self.assertEqual(rows, [dict(original, content="月光（东）"), other])
                self.assertEqual(doc.read_bytes(), raw)
                with self.assertRaises(FileExistsError):
                    repair(path, doc)
                doc.write_bytes(raw+b" ")
                with self.assertRaisesRegex(ValueError,"Source changed"):
                    repair(path, doc)

    def test_repair_requires_passing_evidence_and_changes(self):
        for status, merged in [("fail",[{"id":"product"}]),("pass",[])]:
            with patch("pen_bridge.check", return_value=dict(status=status,merged=merged)):
                with self.assertRaisesRegex(ValueError,"No approved changes"):
                    repair(Path("layout.json"), Path("sky.pen"))

    def test_layout_can_move_while_keys_cannot(self):
        a = [dict(id="n",name="A.row.1",layout=[15,80],keys=[[0,0],[1,100]],samples=[[0,0,0]])]
        b = deepcopy(a)
        b[0]["layout"][1] += 12
        verify_motion(a,b)
        b[0]["keys"][0][0] = .25
        with self.assertRaises(ValueError):
            verify_motion(a,b)


if __name__ == "__main__":
    unittest.main()
