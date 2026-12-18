"""In-memory regression tests. Run python -B test_motion.py."""
import unittest
from check_motion import audit


def scene():
    panel = dict(id="P", start=5, end=10, deadline=6, fps=4, bounds=[2, 2, 98, 98])
    rows = []
    for i in range(2):
        y = 10 + 24*i
        samples = []
        for k in range(5):
            delta = max(0, i + 2 - k)
            samples.append([5+k/4, 10, y+delta, 90, y+18+delta, max(0, 100-delta*50)])
        rows.append(dict(id=i, index=i+1, panel="P", frame=[10, y, 90, y+18],
                         motion=dict(start=5+i/4, end=5.5+i/4, eased=True, samples=samples)))
    return dict(version=1, rows=rows, panels=[panel])


class MotionTests(unittest.TestCase):
    def setUp(self):
        self.data = scene()
        self.rows = self.data["rows"]
        self.first, self.second = [r["motion"] for r in self.rows]

    def codes(self, group="issues"):
        return {issue["code"] for issue in audit(self.data)[group]}

    def test_absolute_clock_and_early_finish(self):
        self.rows.reverse()
        self.assertEqual(audit(self.data)["status"], "pass")

    def test_no_proof(self):
        self.data["rows"] = []
        self.assertEqual(audit(self.data)["status"], "incomplete")
        self.data["panels"] = []
        self.assertRaises(ValueError, audit, self.data)

    def test_incomplete(self):
        self.first["samples"].pop(1)
        self.second["samples"].pop()
        self.assertEqual(self.codes("unverified"), {"samples.coverage"})

    def test_wrong_order(self):
        self.first["start"] = 5.4
        self.first["samples"][1][-1] = 0
        self.first["samples"][2][-1] = 0
        self.assertTrue({"order.start", "order.visible"} <= self.codes())

    def test_no_ease(self):
        self.first["eased"] = False
        del self.second["eased"]
        self.assertIn("ease.linear", self.codes())
        self.assertIn("ease.missing", self.codes("unverified"))

    def test_timing(self):
        self.data["panels"][0].update(end=6, deadline=5.5)
        self.assertTrue({"motion.late", "hold.short"} <= self.codes())

    def test_occlusion(self):
        self.first["samples"][2][4] = 49
        self.second["samples"][2][3] = 102
        self.assertTrue({"rows.overlap", "visible.outside"} <= self.codes())

    def test_invisible(self):
        self.first["samples"][0][4] = 110
        self.assertEqual(audit(self.data)["status"], "pass")
        for sample in self.second["samples"]:
            sample[-1] = 0
        self.assertIn("visible.never", self.codes())

    def test_motion_unsettled(self):
        self.first["samples"][-1][2] += 2
        self.assertIn("final.position", self.codes())
        self.second["samples"][-1][-1] = 0
        self.assertIn("visible.lost", self.codes())

    def test_bad_samples(self):
        self.first["samples"][2][0] = 5.37
        self.second["samples"][2][2] = float("nan")
        self.assertEqual(self.codes("unverified"), {"samples.grid", "samples.invalid"})

    def test_policy(self):
        self.data["policy"] = dict(motion=dict(order="bottomUp"))
        self.assertIn("order.start", self.codes())
        self.data["policy"]["motion"]["order"] = "free"
        self.assertEqual(audit(self.data)["status"], "pass")


if __name__ == "__main__":
    unittest.main()
