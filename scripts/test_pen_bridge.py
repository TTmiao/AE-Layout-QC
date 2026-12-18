"""Offline wrap and synchronization regression tests, with fictitious data."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pen_bridge import compatible, decide, inspect, joined, prepare, repair, verify_motion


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


class PenBridgeTests(unittest.TestCase):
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
