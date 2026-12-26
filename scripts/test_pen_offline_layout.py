"""Regression tests for the in-memory local Pen layout engine."""

import copy
import math
import unittest
from unittest.mock import patch

from pen_offline_layout import measure


def rect(key, width=30, height=20, **props):
    return dict(type="rectangle", id=key, width=width, height=height, **props)


def frame(*children, key="root", width=200, height=80, **props):
    return dict(type="frame", id=key, width=width, height=height, children=list(children), **props)


def label(key="label", text="value", **props):
    return dict(type="text", id=key, content=text, fontFamily="Arial", fontSize=12, **props)


def layout(doc):
    return {n["id"]: tuple(b[k] for k in ("x", "y", "width", "height"))
            for n, parent, b, error in measure(doc)}


class SavedLayout(unittest.TestCase):
    def test_implicit_horizontal_and_instance_paths(self):
        child = frame(rect("tag/item"), key="tag", width=80, height=32, layout="none")
        root = frame(child, rect("other", 80, 32, x=100, y=200), width=204, height=64,
                     gap=12, padding=16, alignItems="center")
        before = copy.deepcopy(root)
        rows = measure(root)
        self.assertEqual([(n["id"], owner) for n, owner, _, _ in rows],
                         [("root", None), ("tag", "root"), ("tag/item", "tag"), ("other", "root")])
        self.assertEqual(layout(root)["tag"], (16, 16, 80, 32))
        self.assertEqual(layout(root)["other"], (108, 16, 80, 32))
        self.assertNotIn("children", rows[0][0])
        self.assertEqual(root, before)

    def test_vertical_fit_and_round_each_line(self):
        a = label(text="one\ntwo\nthree", lineHeight=1.2)
        root = frame(a, rect("tail"), height="fit_content", padding=[1, 2, 3, 4],
                     gap=8, layout="vertical", alignItems="end")
        boxes = layout(root)
        self.assertEqual(boxes["root"], (0, 0, 200, 74))
        self.assertEqual(boxes["label"][3], 42)
        self.assertEqual(boxes["tail"], (168, 51, 30, 20))

    def test_fill_shares_remaining_room_and_entire_cross_axis(self):
        root = frame(rect("a", 40, 8), rect("b", "fill_container", "fill_container"),
                     rect("c", "fill_container(1)"), padding=[4, 10], gap=5)
        boxes = layout(root)
        self.assertEqual(boxes["b"], (55, 4, 65, 72))
        self.assertEqual(boxes["c"], (125, 4, 65, 20))

    def test_nonparticipants_do_not_contribute_to_fit(self):
        root = frame(rect("a"), rect("b", "fill_container(6)", 10, layoutPosition="absolute", x=-5, y=10),
                     rect("h", 310, 400, enabled=False), rect("d"), gap=5, padding=1,
                     width="fit_content", height="fit_content")
        boxes = layout(root)
        self.assertEqual(boxes["root"], (0, 0, 67, 22))
        self.assertEqual(boxes["b"], (-5, 10, 6, 10))
        self.assertEqual(boxes["d"], (36, 1, 30, 20))

    def test_fallback_and_no_silent_zero_sized_layers(self):
        root = frame(width="fit_content(12)", height="fit_content(14)")
        self.assertEqual(layout(root)["root"], (0, 0, 12, 14))
        with self.assertRaises(ValueError):
            layout(frame(rect("bad", "fill_container"), layout="none"))

    def test_hidden_fill_keeps_identity_and_active_fill_ignores_fallback(self):
        root = frame(rect("off", "fill_container", enabled=False),
                     label(width="fill_container(1)", textGrowth="fixed-width"))
        boxes = layout(root)
        self.assertGreater(boxes["off"][2], 0)
        self.assertEqual(boxes["label"], (0, 0, 200, 14))

    def test_spacing_and_negative_overflow(self):
        for mode, x1, x2 in (("space_between", 0, 170), ("space_around", 35, 135)):
            root = frame(rect("a"), rect("b"), gap=88, justifyContent=mode)
            self.assertEqual([layout(root)[k][0] for k in ("a", "b")], [x1, x2])
        root = frame(rect("a"), rect("b"), width=40, justifyContent="space_between")
        self.assertEqual(layout(root)["b"][0], 10)
        root["justifyContent"] = "center"
        self.assertEqual(layout(root)["a"][0], -10)

    def test_rotation_changes_layout_extent_but_preserves_pivot(self):
        root = frame(rect("a", 40, 10, rotation=90), rect("b"), gap=5, alignItems="center")
        boxes = layout(root)
        self.assertEqual(boxes["a"], (0, 60, 40, 10))
        self.assertEqual(boxes["b"], (15, 30, 30, 20))
        root["layout"] = "none"
        root["children"][0].update(rotation=45, x=6, y=2)
        self.assertEqual(layout(root)["a"], (6, 2, 40, 10))

    def test_unequal_inner_padding_on_both_axes(self):
        root = frame(rect("a"), padding=[1, 2, 3, 4])
        self.assertEqual(layout(root)["a"], (4, 1, 30, 20))
        root.update(layout="vertical", alignItems="end", justifyContent="end")
        self.assertEqual(layout(root)["a"], (168, 57, 30, 20))

    def test_group_offset_tracks_local_bounds(self):
        group = dict(type="group", id="g", x=10, y=20, children=[rect("r", x=5, y=-8), rect("s", x=40, y=4)])
        boxes = layout(frame(group, layout="none"))
        self.assertEqual(boxes["g"], (15, 12, 65, 32))
        self.assertEqual(boxes["r"], (0, 0, 30, 20))
        self.assertEqual(boxes["s"], (35, 12, 30, 20))
        flow = layout(frame(group, rect("tail")))
        self.assertEqual(flow["g"], (0, 0, 65, 32))
        self.assertEqual(flow["tail"][0], 65)

    def test_stroke_aware_and_reversed_keeps_node_order(self):
        root = frame(rect("a", stroke="#aaa", strokeWidth=3, strokeAlignment="outer"), rect("b"),
                     layoutIncludeStroke=True, layoutReversed=True, stroke="#fff", strokeWidth=2)
        rows = measure(root)
        self.assertTrue(rows[0][0]["localStrokeLayout"])
        self.assertEqual(layout(root)["a"][:2], (5, 5))
        self.assertEqual(layout(root)["b"][0], 38)
        self.assertEqual([n["id"] for n, _, _, _ in rows], ["root", "a", "b"])

    @patch("pen_offline_layout._font", return_value=None)
    def test_wrapping_preserves_authoritative_text_and_propagates_height(self, unused):
        text = "测试中文自动换行"
        a = label(text=text, textGrowth="fixed-width", width="fill_container")
        row = frame(a, key="row", width="fill_container", height="fit_content", padding=1)
        root = frame(row, rect("tail", 24), layout="vertical", width=26, height="fit_content")
        rows = measure(root)
        fields = rows[2][0]
        self.assertEqual(fields["content"], text)
        self.assertTrue(fields["localFontEstimate"])
        self.assertEqual(fields["localWrappedText"], "测试\n中文\n自动\n换行")
        self.assertEqual(rows[2][2]["height"], 56)
        self.assertEqual(rows[3][2]["y"], 58)
        self.assertEqual(rows[0][2]["height"], 78)

    def test_reject_invalid_dimensions_unresolved_fields_and_cycles(self):
        for bad in (rect("bad", True), rect("bad", math.inf), rect("bad", -5),
                    rect("bad", localWrappedText="do not trust"), rect("bad", "fixed(23)")):
            with self.assertRaises(ValueError):
                layout(frame(bad))
        with self.assertRaises(ValueError):
            layout(frame(rect("same"), rect("same")))
        root = frame()
        root["children"].append(root)
        with self.assertRaises(ValueError):
            layout(root)


if __name__ == "__main__":
    unittest.main()
