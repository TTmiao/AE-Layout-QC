"""Synthetic regression cases. Coordinates are illustrative, never global defaults."""
import copy
import unittest

import audit_layout
from run_qc import run
from test_layout import sample


class RealTypeCases(unittest.TestCase):
    def test_reading_window_is_separate_from_animation_deadline(self):
        import check_motion
        from test_motion import scene
        d = scene()
        d["panels"][0]["readingSeconds"] = 4.5
        result = check_motion.audit(d)
        self.assertEqual(result["readingWindows"][0]["seconds"], 4.25)
        self.assertIn("hold.short", {i["code"] for i in result["issues"]})
        d["panels"][0]["readingSeconds"] = 4
        self.assertEqual(check_motion.audit(d)["status"], "pass")

    def test_real_width_decisions(self):
        d = sample()
        row = d["rows"][1]
        row.update(text="城市导览\r（春季特展）", availableWidth=286, singleWidth=209.5)
        self.assertEqual([x["code"] for x in audit_layout.audit(d)["issues"]], ["wrap.unnecessary"])
        row.update(text="青少年科学体验区\r周末天文观测开放活动", singleWidth=312.5)
        self.assertEqual(audit_layout.audit(d)["status"], "pass")

    def test_radius_is_checked_against_approved_rule(self):
        d = sample()
        d["policy"]["roles"] = {"product": {"thumbRadius": {"cap": 6.2, "ratio": .18}}}
        for r in d["rows"]:
            r["style"]["thumb"] = {"radius": 5.04}
        original = copy.deepcopy(d)
        self.assertEqual(audit_layout.audit(d)["status"], "pass")
        self.assertEqual(d, original)
        d["rows"][2]["style"]["thumb"]["radius"] = 4.5
        self.assertIn("image.radius", [x["code"] for x in audit_layout.audit(d)["issues"]])

    def test_panel_crop_and_title_collision(self):
        d = sample()
        d["panels"][0].update(width=199, height=140, titleBox=[3, 1, 90, 21])
        self.assertEqual({x["code"] for x in audit_layout.audit(d)["issues"]},
                         {"panel.clip", "title.overlap"})

    def test_missing_evidence_is_not_success(self):
        d = sample()
        self.assertEqual(run(d, still=True)["status"], "incomplete")
        d["warnings"].append("One panel unavailable")
        self.assertNotEqual(run(d)["status"], "pass")
        self.assertEqual(run({}, still=True)["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
