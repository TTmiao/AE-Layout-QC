import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

import layout_plan as p
import layout_background as bg


class Background(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.brief = dict(size=[480,270], safe=[20,20,460,250], prefer="left",
                          items=[dict(id="Title", role="title", text="TEST", size=32, color="#FFFFFF")])
        self.dark = np.zeros((270,480,3), np.uint8)
        self.subject = self.dark.copy()
        self.subject[:, :220] = 255

    def plate(self, a, name="night.png"):
        f = self.root / name
        Image.fromarray(a).save(f)
        return f

    def plan(self, *paths, **kw):
        return p.plan(dict(self.brief,**kw),lambda w,n:lambda s:len(s)*n,plates=list(paths))

    def test_known_protection_is_mandatory_even_without_plates(self):
        out = self.plan(protect=[[0,0,240,270]])
        self.assertEqual(out["options"][0]["anchor"],"right")
        self.assertEqual(out["options"][0]["bounds"][2],460)
        self.assertEqual(len(out["options"]),1)
        self.assertEqual(self.plan(protect=[[0,0,480,270]])["status"], "blocked")
        self.assertTrue(self.plan(protect=[[0,0,20,270]])["options"])
        with self.assertRaises(ValueError):
            self.plan(protect=[[5,1,0,4]])

    def test_longer_copy_reflows_in_remaining_column(self):
        self.brief["items"][0]["text"] = "新一代观测站"
        out = self.plan(protect=[[154,0,480,270]])
        choice = out["options"][0]
        self.assertEqual(choice["reflow"]["reason"], "protectedColumn")
        self.assertEqual(choice["width"], 134)
        item = choice["items"][0]
        self.assertEqual(("".join(item["lines"]),item["size"]), ("新一代观测站", 32))
        self.assertGreater(len(item["lines"]), 1)
        self.assertLessEqual(item["box"][2],154)
        out = self.plan(protect=[[154,0,480,270], [110,94,154,113]])
        self.assertEqual(out["options"][0]["width"], 90)
        self.brief["items"][0]["phrases"] = ["新一代观测站"]
        self.assertEqual(self.plan(protect=[[154,0,480,270]])["status"],"blocked")

    def test_frame_change_reorders_the_safe_choices(self):
        out = self.plan(self.plate(self.dark),self.plate(self.subject,"day.png"),minContrast=4)
        self.assertEqual(out["options"][0]["anchor"], "right")
        left = next(o for o in out["options"] if o["anchor"]=="left")
        self.assertEqual(left["risk"]["worst"]["plate"],2)
        self.assertEqual(left["risk"]["worst"]["below"],1)
        self.assertEqual(left["risk"]["worst"]["change"],1)
        self.assertIn("contrast",left["risk"]["advice"])
        self.assertIn("sampling",out)

    def test_bright_detail_is_not_always_the_product(self):
        spot = self.dark.copy()
        spot[90:180,25:130] = 200
        out = self.plan(self.plate(spot))
        self.assertTrue(out["proposals"])
        self.assertEqual(out["protect"],[])
        self.assertEqual(len(out["options"]),4)
        applied = self.plan(self.root/"night.png",avoidInferred=True)
        self.assertNotIn("left",[x["anchor"] for x in applied["options"]])
        self.assertIsNone(bg.propose(self.dark))
        with self.assertRaises(ValueError):
            self.plan(avoidInferred=True)

    def test_edge_density_when_contrast_alone_passes(self):
        ripple=self.dark.copy()
        ripple[::2]=100
        m,_=bg.measure(ripple,"#FFFFFF",4,None)
        self.assertEqual(m["below"],0)
        self.assertGreater(m["edges"],.4)
        self.assertIn("background",m["advice"])

    def test_unconfirmed_or_wrong_image_never_passes(self):
        with self.assertRaises(ValueError):
            self.plan(self.plate(self.dark[:100]))
        with self.assertRaises(ValueError):
            self.plan(self.plate(np.zeros((270,480,4),np.uint8)))
        with self.assertRaises(ValueError):
            self.plan(minContrast=0)
        with self.assertRaises(ValueError):
            self.plan(self.plate(self.dark),avoidInferred="true")

    def test_single_risky_pixel_is_not_rounded_to_zero(self):
        frame=self.dark.copy()
        frame[130,35]=255
        out=self.plan(self.plate(frame))
        sample=next(o for o in out["options"] if o["anchor"]=="left")["risk"]["worst"]
        self.assertEqual(sample["belowCount"],1)
        self.assertGreater(sample["below"],0)
        self.assertIn("&lt;0.1%",p.preview(out))

    def test_asset_is_opt_in_and_local(self):
        file=self.plate(self.dark)
        out=self.plan(file)
        self.assertNotIn("url",str(p.pen(out)))
        bg.attach(out,file,self.root/"local.pen",None)
        self.assertEqual(p.pen(out)["children"][0]["children"][0]["fill"]["url"],"night.png")
        self.assertIn('href="night.png"',p.preview(out))
        with self.assertRaises(ValueError):
            bg.attach(out,file,self.root.parent/"other.pen",None)

    def test_low_contrast_still_reported_with_no_user_limit(self):
        out=self.plan(self.plate(self.dark+255))
        self.assertIn("contrast",out["advice"])
        self.assertTrue(out["sampling"]["exampleThreshold"])
        self.assertTrue(out["unverified"])
        self.assertEqual(out["status"],"candidate")

    def test_sampling_ledger_and_per_frame_uncertainty(self):
        empty=self.plan(minContrast=12)
        self.assertIn("contrast",empty["advice"])
        self.assertIn("not measured",empty["unverified"][-1])
        spot=self.dark.copy()
        spot[90:180,25:130]=200
        a,b=self.plate(self.dark),self.plate(spot,"other.png")
        out=self.plan(a,b,avoidInferred=True)
        self.assertEqual(out["sampling"]["noProposal"],[1])
        self.assertTrue(any("Plate 1" in x for x in out["unverified"]))
        self.assertNotIn(str(self.root),str(out))
        with self.assertRaisesRegex(ValueError,"changed"):
            bg.attach(out,b,self.root/"wrong.pen",None)
        with self.assertRaises(ValueError):
            bg.attach(out,self.plate(self.dark," leading.png"),self.root/"ref.pen",None)


if __name__=="__main__":
    unittest.main()
