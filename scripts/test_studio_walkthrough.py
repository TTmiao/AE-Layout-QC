"""Editable end-to-end practice, private case boundaries and high-bit-depth plates."""
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
import zlib

from PIL import Image

import layout_background as bg
import layout_plan as p
import studio_walkthrough as demo
from check_contrast import read_png


def width(weight,size):
    return lambda s: sum(size*(.55 if ord(x)<128 else 1) for x in s)


def rgba16(filters, alpha=65535, low=2, w=8, interlace=False):
    def chunk(kind, data):
        return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data))
    def predict(kind, a, b, c):
        def paeth():
            return min((a,b,c), key=lambda x:abs(a+b-c-x))
        return [0,a,b,(a+b)//2,paeth()][kind]
    old=bytes(8*w)
    body=bytearray()
    for n,f in enumerate(filters):
        row=bytearray()
        for j in range(w):
            value=alpha if j==w//2 and n==len(filters)-1 else 65535
            row.extend(struct.pack(">HHHH",256+low,512,768,value))
        body.append(f)
        for i,b in enumerate(row):
            a,c=(row[i-8],old[i-8]) if i>=8 else (0,0)
            body.append((b-predict(f,a,old[i],c))%256)
        old=row
    enc=zlib.compress(bytes(body))
    head=struct.pack(">IIBBBBB", w,len(filters),16,6,0,0,int(interlace))
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",head)+chunk(b"IDAT",enc[:8])+
            chunk(b"IDAT",enc[8:])+chunk(b"IEND",b""))


class Practice(unittest.TestCase):
    def setUp(self):
        d=TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name).resolve()
        self.study=self.root/"study"
        self.plate=self.study/"plate 01.png"

    def test_walkthrough(self):
        src=demo.prepare(self.study)
        initial=src.read_bytes()
        self.assertNotIn(b'"type": "text"',initial)
        Image.new("RGB",(1920,1080),"#0c2134").save(self.plate)
        files=demo.design(self.study,self.plate,measure=width)
        self.assertEqual(len(files),6)
        self.assertEqual(src.read_bytes(),initial)
        boards=[]
        for i in (1,2):
            stem=self.study/f"study-{i:02d}"
            data=json.loads(stem.with_suffix(".json").read_text("utf8"))
            doc=stem.with_suffix(".pen").read_text("utf8")
            self.assertNotIn("plate 01.png",doc)
            self.assertNotIn("knowledge",doc)
            self.assertIn('href="plate%2001.png"',stem.with_suffix(".html").read_text("utf8"))
            self.assertEqual(data["result"]["reading"][0],"Reading")
            rows=json.loads(doc)["children"][0]["children"]
            board={r["id"]:r for r in rows}
            self.assertEqual(len(board),len(rows))
            self.assertEqual(board["Reading"]["name"],"metric / Reading / 01")
            self.assertEqual(board["Headline"]["name"],"title / Headline / 02")
            boards.append(board)
        self.assertEqual(set(boards[1])-set(boards[0]),{"Revision"})
        self.assertEqual([x["Reading"]["content"] for x in boards],["760 nm","865 nm"])
        with self.assertRaises(FileExistsError):
            demo.design(self.study,self.plate,measure=width)

    def test_protect_source(self):
        src=demo.prepare(self.study)
        with self.assertRaises(FileExistsError):
            demo.prepare(self.study)
        with self.assertRaises(ValueError):
            demo.design(self.study,self.root/"unrelated.png",measure=width)
        src.write_text("changed",encoding="utf8")
        with self.assertRaises(ValueError):
            demo.design(self.study,self.plate,measure=width)
        self.assertEqual(list(self.study.iterdir()),[src])

    def test_private_examples_and_html(self):
        record=dict(id="local-sample",topic="reading",source="private-study",start=2,end=7,
                    when="two columns",action="<script>test</script>",exception="parallel",check="preview",
                    verified=True)
        f=self.root/"example.json"
        f.write_text(json.dumps(record),encoding="utf8")
        doc=demo.brief()
        self.assertNotIn("private-study",json.dumps(p.plan(doc,width)))
        out=p.plan(doc,width,collection=self.root)
        self.assertIn("private-study",json.dumps(out))
        self.assertNotIn("private-study",json.dumps(p.pen(out)))
        self.assertNotIn("local-sample",json.dumps(p.pen(out)))
        self.assertIn("&lt;script&gt;",p.preview(out))
        self.assertNotIn("<script>",p.preview(out))
        f.write_text(json.dumps(dict(record,verified=False)),encoding="utf8")
        with self.assertRaises(ValueError):
            p.plan(doc,width,collection=self.root)

    def test_roles_and_manual_advice(self):
        doc=dict(size=[1920,1080],items=[dict(id="Name",role="product",text="X2"),
                  dict(id="Focus",role="emphasis",text="主张\n，标点")])
        result=p.plan(doc,width)
        self.assertIn("manualBreak",result["advice"])
        self.assertIn("wrap",[q["id"] for q in result["knowledge"]])
        self.assertEqual(len(p.pen(result)["children"][0]["children"]),2)
        for value in ("",None,5,"  "):
            doc["items"][0]["text"]=value
            with self.assertRaises(ValueError):
                p.plan(doc,width)

    def test_all_rgba16_filters_and_alpha_low_byte(self):
        plate=self.root/"plate.png"
        for f in range(5):
            for seq in ([f],[f,0,1,2,3,4,f]):
                with self.subTest(seq=seq):
                    size=[8,len(seq)]
                    plate.write_bytes(rgba16(seq))
                    a=read_png(self.root,plate.name,size,allow_16=True)
                    self.assertEqual(a[0,0].tolist(),[1,2,3])
                    with self.assertRaises(ValueError):
                        read_png(self.root,plate.name,size)
                    for value in (65534,255):
                        plate.write_bytes(rgba16(seq,alpha=value))
                        with self.assertRaisesRegex(ValueError,"透明"):
                            read_png(self.root,plate.name,size,allow_16=True)
        plate.write_bytes(rgba16([3],interlace=True))
        with self.assertRaises(ValueError):
            read_png(self.root,plate.name,[8,1],allow_16=True)

    def test_attach_detects_changed_low_bytes(self):
        plate=self.root/"plate.png"
        doc=dict(size=[128,128],items=[dict(id="Letter",role="title",text="A")])
        plate.write_bytes(rgba16([2]*128,w=128))
        result=p.plan(doc,width,[plate])
        frame=result["sampling"]["frames"][0]
        self.assertEqual((frame["sourceBits"],frame["analysisBits"]),(16,8))
        self.assertIn("16 位",p.preview(result))
        bg.attach(result,plate,self.root/"layout.pen",None)
        plate.write_bytes(rgba16([2]*128,w=128,low=3))
        with self.assertRaises(ValueError):
            bg.attach(result,plate,self.root/"layout.pen",None)


if __name__=="__main__":
    unittest.main()
