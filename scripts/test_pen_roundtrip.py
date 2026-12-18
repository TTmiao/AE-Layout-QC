"""Regression tests for free-form revision, AE handback and offline visual inspection."""

import json
import math
import unittest
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pen_canvas as canvas
import pen_exchange as exchange
import pen_mapping as mapping
from pen_artwork import correct_angles, index_board, local_box
from pen_bridge import load
from pen_pixel_compare import metrics, review
from pen_roundtrip_demo import design, example
from pen_scene import center, compile_scene, media_index, pairs, revision_plan
from pen_shortcut import command, headers, request
from PIL import Image


def node(key, parent="board", kind="text", **kwargs):
    return dict(id=key, parent=parent, kind=kind, **kwargs)


class LayerPlan(unittest.TestCase):
    def setUp(self):
        self.root = node("board", None, "group")
        self.a = node("a", "board", "group")
        self.b = node("b", "board", "group")
        self.label = node("label", "a")
        self.old = dict(board="board", nodes=[self.root, self.a, self.b, self.label])

    def plan(self, *nodes, **kw):
        return revision_plan(dict(board="board", nodes=[self.root, *nodes]), self.old, **kw)

    def test_plain_move_keeps_id(self):
        v = self.plan(self.a, self.b, node("label", "b"))
        self.assertEqual((v["cross"], v["added"], v["parked"], v["follow"]), (["label"], [], [], False))

    def test_redraw_and_new_group(self):
        v = self.plan(self.a, self.b, node("new", "b"), bind=["label=new"], follow=True)
        self.assertEqual(v["cross"], ["new"])
        self.assertEqual(v["bindings"], [["label", "new"]])
        self.assertTrue(v["follow"])
        self.assertFalse(v["parked"])

    def test_redraw_is_explicit(self):
        v = self.plan(self.a, self.b, node("new", "a"))
        self.assertEqual((v["added"], v["parked"]), (["new"], [self.label]))

    def test_renamed_group_updates_archived_children_and_clips(self):
        self.label["clips"] = [dict(id="a", r=6)]
        v = self.plan(node("group", "board", "group"), self.b, bind=["a=group"])
        self.assertEqual(v["cross"], [])
        self.assertEqual(v["parked"][0]["parent"], "group")
        self.assertEqual(v["parked"][0]["clips"][0]["id"], "group")
        self.assertEqual(self.label["clips"][0]["id"], "a")

    def test_archived_rebind_can_restore(self):
        v = self.plan(
            self.a,
            self.b,
            self.label,
            node("replacement", "a"),
            archive=[node("prior", "b")],
            bind=["prior=replacement"],
        )
        self.assertEqual(v["restore"], ["replacement"])
        self.assertEqual(v["cross"], ["replacement"])

    def test_same_id_reparent_is_not_rebind(self):
        self.assertRaises(ValueError, pairs, ["a=a"])
        for value in ("a=b=x", "a=b&x", "a=b c", "--=a|", "a="):
            with self.subTest(value=value):
                self.assertRaises(ValueError, pairs, [value])

    def test_mapping_target_must_be_new(self):
        for pair in ("label=a", "gone=a", "a=board", "a=label", "board=child", "a=child"):
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                self.plan(self.b, self.label, node("child"), bind=[pair])

    def test_never_use_active_node_as_replacement_source(self):
        self.assertRaises(
            ValueError, self.plan, self.a, self.b, self.label, node("next"), bind=["label=next"]
        )

    def test_duplicate_sources_or_destinations(self):
        for links in (["label=x", "label=y"], ["label=x", "other=x"]):
            self.assertRaises(
                ValueError, self.plan, node("x"), node("y"), bind=links, archive=[node("other")]
            )

    def test_one_source_can_donate_twice(self):
        plan = self.plan(self.a, self.b, self.label, node("x"), node("y"), reuse=["label=x", "label=y"])
        self.assertEqual(plan["copies"], [["label", "x"], ["label", "y"]])
        self.assertEqual(plan["added"], ["x", "y"])
        self.assertFalse(plan["parked"])

    def test_no_silent_donation_from_deleted_node(self):
        self.assertRaises(ValueError, self.plan, self.a, self.b, node("x"), reuse=["label=x"])

    def test_rotated_bbox_and_pivot(self):
        for rotation in (3, -3, 30, -60, 90, -92, 180, 230, 135, 45, -45, 315):
            with self.subTest(angle=rotation):
                c, s = math.cos(math.radians(-rotation)), math.sin(math.radians(-rotation))
                w, h, x, y = 245, 25, 1056.5, 783.4
                a, b = w * abs(c) + h * abs(s), w * abs(s) + h * abs(c)
                bounds = dict(
                    x=x + (w * c - h * s - a) / 2, y=y + (w * s + h * c - b) / 2, width=a, height=b
                )
                result = local_box(
                    dict(id="label", bounds=bounds, rotation=rotation, width=w, height=h)
                )
                self.assertEqual(result, dict(x=x, y=y, width=w, height=h))

    def test_diagonal_uses_another_measurement(self):
        a = math.sqrt(0.5)
        oblique = dict(id="r", rotation=45, bounds=dict(x=0, y=-40 * a, width=70 * a, height=70 * a))
        self.assertIsNone(local_box(oblique))
        self.assertEqual(
            local_box(oblique, dict(width=40, height=30)), dict(x=0, y=0, width=40, height=30)
        )
        self.assertRaises(ValueError, local_box, oblique, dict(width=30, height=30))

    def test_diagonal_on_isolated_snapshot(self):
        a = math.sqrt(0.5)
        oblique = dict(id="r", rotation=45, bounds=dict(x=0, y=-40 * a, width=70 * a, height=70 * a))
        raw = dict(version="2.28", children=[dict(type="text", id="r", rotation=45)])

        def run(label, code):
            return json.dumps([dict(id="r"), None, dict(width=40, height=30), None])

        with (
            TemporaryDirectory() as folder,
            patch("pen_artwork.snapshot", return_value=nullcontext(run)),
        ):
            work = Path(folder).resolve()
            correct_angles([oblique], raw, "r", work, None)
            self.assertEqual(load(work / "unrotated.pen")["children"][0]["rotation"], 0)
            self.assertEqual(raw["children"][0]["rotation"], 45)
            self.assertEqual(oblique["bounds"]["width"], 40)

    def test_asset_aliases(self):
        self.assertEqual(
            media_index({"./images/X.png": "one", "images\\X.png": "one"}), {"images/x.png": "one"}
        )
        self.assertRaises(ValueError, media_index, {"./images/X.png": "one", "images/x.png": "other"})
        self.assertRaises(ValueError, media_index, {"../asset.png": "one"})

    def test_normalized_chinese_path_resolves(self):
        root = dict(id="b", type="frame", parent=None, bounds=dict(x=0, y=0, width=80, height=80))
        img = dict(
            id="x",
            type="rectangle",
            parent="b",
            bounds=root["bounds"],
            fill=dict(type="image", url="图窗/item.png"),
        )
        doc = dict(
            revision="V01",
            source="test",
            board="b",
            nodes=[root, img],
            assets={"./图窗/item.png": "same"},
        )
        self.assertEqual(compile_scene(doc)["nodes"][-1]["checksum"], "same")


class Exchange(unittest.TestCase):
    def setUp(self):
        self.shape = dict(
            id="shape",
            type="rectangle",
            x=20,
            y=15,
            width=100,
            height=48,
            fill="#aabbcc80",
            cornerRadius=6,
        )
        self.t = dict(id="t", type="text", content="一号", fontSize=24, x=32, y=22, fill="#ffffff")
        self.root = dict(
            id="b", type="frame", layout="none", width=800, height=600, children=[self.shape, self.t]
        )
        self.doc = dict(version="2.28", children=[self.root])
        _, raw = index_board(deepcopy(self.doc), "b")
        self.layout = dict(nodes=list(raw.values()))
        self.scene = dict(
            board="b",
            revision="V01",
            nodes=[
                node("b", None, "group", b=dict(width=800, height=600, x=0, y=0)),
                node(
                    "shape",
                    "b",
                    "rectangle",
                    inset=0,
                    fill="AABBCC80",
                    b=dict(width=100, height=48, x=20, y=15),
                ),
                node("t", "b", fill="FFFFFFFF", b=dict(width=64, height=36, x=32, y=22)),
            ],
        )

        def row(key, index, **kwargs):
            return dict(
                id=key,
                layer=2 * index,
                base=2 * index + 1,
                enabled=True,
                skin=None,
                anchor=[0, 0],
                parent="b" if index else None,
                pos=[220, 242],
                angle=0,
                opacity=100,
                motion=dict(position=["", [0, 0]], rotation=["", 0]),
                **kwargs,
            )

        self.style = dict(
            content="一号",
            post="SimHei",
            size=24,
            tracking=0,
            leading=28,
            color=[1, 1, 1],
            align="left",
        )
        graphic = [
            1,
            True,
            False,
            ["ADBE Vector Fill Color", [0.67, 0.73, 0.8, 1], 0, ""],
            ["ADBE Vector Rect Size", [100, 48], 0, ""],
            ["ADBE Vector Rect Roundness", 6, 0, ""],
        ]
        self.a = dict(
            board=100,
            revision="V01",
            layers=[
                row("b", 0),
                row("shape", 1, graphics=[graphic, None, None, None]),
                row("t", 2, text=self.style),
            ],
        )
        self.b = deepcopy(self.a)
        self.box = self.b["layers"][1]
        self.label = self.b["layers"][2]
        self.edit = self.label["text"]
        self.gfx = self.box["graphics"][0]

    def merge(self):
        return exchange.reconcile(self.doc, self.layout, self.scene, self.a, self.b)

    def test_reopen_agreement_alone_cannot_hide_wrong_justification(self):
        layout = dict(id="t", kind="text", parent=None, pos=[50, 50], angle=0, opacity=100)
        spec = dict(layout, align="center", size=24, text="一号")
        row = dict(layout, parked=False, layer=9, text=self.style)
        scene = dict(source="x", revision="V01", nodes=[spec])
        proof = dict(
            source="x", revision="V01", layers=[row], board=1, before=[], usersBefore=[], users=[]
        )
        with self.assertRaisesRegex(ValueError, "Changed text at t"):
            canvas.inspect_result(scene, proof, deepcopy(proof))
        row["text"]["align"] = "center"
        canvas.inspect_result(scene, proof, deepcopy(proof))
        del row["text"]["align"]  # Older reports do not record justification.
        canvas.inspect_result(scene, proof, deepcopy(proof))

    def test_all_three_native_text_alignments_return_to_pen(self):
        for original, new in (("left", "center"), ("center", "right"), ("right", "left")):
            self.style["align"] = original
            self.edit["align"] = new
            merged, edits, _ = self.merge()
            self.assertEqual(edits[0]["fields"], ["textAlign"])
            self.assertEqual(exchange.flat(merged)["t"]["textAlign"], new)

    def test_independent_edits_merge_without_mutating_design(self):
        self.edit.update(content="二号", size=26, tracking=20, leading=32, align="right")
        self.t["name"] = "Pen 里的新名字"
        merged, changes, accepted = self.merge()
        result = exchange.flat(merged)["t"]
        self.assertEqual(
            (result["fontSize"], result["content"], result["name"], result["letterSpacing"]),
            (26, "二号", self.t["name"], 0.52),
        )
        self.assertEqual(result["textAlign"], "right")
        self.assertAlmostEqual(result["lineHeight"], 32 / 26, places=5)
        self.assertEqual(self.t["content"], "一号")
        self.assertEqual(changes[0]["id"], accepted[0]["id"])

    def test_changed_shapes_and_text_in_one_pass(self):
        self.gfx[3][1] = [1, 0.55, 0.25, 1]
        self.gfx[4][1] = [80, 80]
        self.gfx[5][1] = 8
        self.edit.update(content="二号", color=[0, 1, 0.6])
        data, edits, _ = self.merge()
        a = exchange.flat(data)
        self.assertEqual(a["shape"]["fill"], "#FF8C4080")
        self.assertEqual(a["shape"]["width"], 80)
        self.assertEqual(a["shape"]["cornerRadius"], 8)
        self.assertEqual([a["shape"]["x"], a["shape"]["y"]], [30, -1])
        self.assertEqual(a["t"]["fill"], "#00FF99")
        self.assertEqual(len(edits), 2)

    def test_static_drag_and_rotation_preserve_center(self):
        self.label["motion"].update(position=["", [6, -12]], rotation=["", -3])
        result, edits, _ = self.merge()
        values = exchange.flat(result)["t"]
        pos = center(
            dict(x=values["x"], y=values["y"], width=64, height=36),
            -values["rotation"],
            dict(width=800, height=600),
        )
        self.assertTrue(exchange.same(pos, [32 + 32 + 6 - 400, 22 + 18 - 12 - 300]))
        self.assertEqual(edits[0]["consume"], ["position", "rotation"])

    def test_never_bake_expressions_or_a_keyframe(self):
        self.label["motion"].update(position=["", [[0, [5, 6]], [1, [2, 4]]]], rotation=["time*2", 20])
        self.assertEqual(self.merge()[1:], ([], []))

    def test_unresolved_colour_is_not_overridden(self):
        self.layout["nodes"][2]["fill"] = "$primary"
        self.edit["color"] = [1, 0, 0]
        self.assertRaises(ValueError, self.merge)

    def test_conflicting_text(self):
        self.t.update(content="Pen")
        self.edit.update(content="AE")
        with self.assertRaisesRegex(ValueError, r"t\.content"):
            self.merge()
        self.assertEqual(self.t["content"], "Pen")

    def test_same_change_is_not_a_conflict(self):
        self.t.update(content="合并")
        self.edit.update(content="合并")
        self.assertEqual(self.merge()[1][0]["fields"], ["content"])

    def test_deleted_in_pen(self):
        self.root["children"].pop()
        self.edit["content"] = "edited"
        self.assertRaises(ValueError, self.merge)

    def test_disallow_animated_appearance(self):
        self.gfx[3][2] = 1
        self.assertRaises(ValueError, self.merge)

    def test_changed_font_or_animated_text(self):
        for prop, value in (
            ("animated", True),
            ("post", "Other"),
            ("autoLeading", True),
            ("align", "other"),
        ):
            with self.subTest(prop=prop):
                self.edit[prop] = value
                self.assertRaises(ValueError, self.merge)
                self.edit.pop(prop)

    def test_prevent_unregistered_ae_id(self):
        self.label["base"] = 100
        self.assertRaises(ValueError, self.merge)

    def test_prevent_moving_auto_layout(self):
        self.layout["nodes"][0]["layout"] = "horizontal"
        self.label["motion"]["position"] = ["", [33, 0]]
        self.assertRaises(ValueError, self.merge)

    def test_write_copy_only_and_one_revision_receipt(self):
        self.edit.update(content="返回")
        with TemporaryDirectory() as d:
            folder = Path(d).resolve()
            (folder / "核验").mkdir()
            f = folder / "master.pen"
            raw = json.dumps(self.doc).encode()
            f.write_bytes(raw)
            self.assertIsNone(exchange.write_copy(f, raw, {}, [], [], self.scene, self.a))
            new = exchange.write_copy(f, raw, *self.merge(), self.scene, self.a)
            self.assertNotEqual(f, new)
            self.assertEqual(f.read_bytes(), raw)
            self.assertEqual(exchange.flat(load(new))["t"]["content"], "返回")
            history = dict(V01=dict(previous=None))
            self.assertEqual(exchange.receipt(new, self.scene, self.a, history)["previous"], "V01")
            self.assertIsNone(exchange.receipt(new, None, None, {}, "differentBoard"))
            self.assertRaises(
                ValueError, exchange.receipt, new, self.scene, dict(self.a, board=5), history
            )
            history["V02"] = dict(previous="V01")
            self.assertRaises(
                ValueError, exchange.receipt, new, dict(self.scene, revision="V02"), self.a, history
            )
            history["V02"].update(accepted=new.name)
            self.assertIsNone(exchange.receipt(new, dict(self.scene, revision="V02"), self.a, history))

    def test_missing_receipt_blocks_double_transform(self):
        with TemporaryDirectory() as d:
            copy = Path(d).resolve() / "Pen-from-AE-V01-11111111.pen"
            copy.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "Missing handback"):
                exchange.receipt(copy, self.scene, self.a, {})

    def test_changed_source_never_gets_a_copy(self):
        self.edit.update(content="新稿")
        with TemporaryDirectory() as d:
            f = Path(d).resolve() / "x.pen"
            f.write_bytes(b"changed")
            self.assertRaises(
                ValueError, exchange.write_copy, f, b"old", *self.merge(), self.scene, self.a
            )
            self.assertEqual(list(f.parent.iterdir()), [f])

    def test_local_instance_text_preserves_master(self):
        master = dict(type="frame", id="class", children=[self.t])
        self.doc["children"].append(master)
        self.root["children"][-1] = dict(id="instance", type="ref", ref="class")
        self.layout["resolved"] = deepcopy(self.layout["nodes"])
        self.layout["nodes"][-1] = dict(self.root["children"][-1], parent="b")
        self.scene["nodes"][-1]["origin"] = "instance/t"
        self.edit.update(content="override")
        merged = self.merge()[0]
        resolved = exchange.flat(merged)
        self.assertEqual(resolved["t"]["content"], "一号")
        self.assertEqual(resolved["instance"]["descendants"]["t"]["content"], "override")
        old = deepcopy(self.doc)
        self.t.update(content="updated outside")
        self.assertRaises(
            ValueError, exchange.reconcile, self.doc, self.layout, self.scene, self.a, self.b, old
        )

    def test_colour_keeps_disabled_layers_and_alpha(self):
        old = [dict(type="color", enabled=False, color="#000"), dict(type="color", color="#abc8")]
        updated = exchange.replace_colour(old, [1, 0.7, 0], "88")
        self.assertEqual(updated[0], old[0])
        self.assertEqual(updated[1]["color"], "#FFB20088")
        self.assertEqual(old[1]["color"], "#abc8")


class Panel(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        self.file = self.folder / "wave-0.pen"
        self.file.write_text(json.dumps(design()), encoding="utf8")

    def test_board_picker_and_exclusive_demo_writer(self):
        self.assertEqual(
            canvas.run("boards", self.file)["boards"], [dict(id="Orbit", name="Orbit Studio")]
        )
        path = example(self.folder / "demo")
        self.assertEqual(load(path / "orbit-1.pen"), design(True))
        self.assertRaises(FileExistsError, example, path)
        self.assertNotIn("核验", [p.name for p in self.folder.iterdir()])

    def test_exercise_two_modes_never_save_or_replace_an_existing_project(self):
        for mode in (False, True):
            path = example(self.folder / ("hold" if mode else "ease"), stress=mode)
            script = (path / "OrbitMotion.jsx").read_text(encoding="utf-8-sig")
            self.assertIn("var stress=" + str(mode).lower(), script)
            self.assertIn("Pen_V01.aep", script)
            self.assertIn("!project.dirty", script)
            self.assertIn("KeyframeInterpolationType.HOLD", script)
            self.assertNotIn(".save(", script)
            self.assertNotIn("__STRESS__", script)

    def test_wrong_board_or_duplicate_name(self):
        raw = design()
        frame = raw["children"][0]["children"][0]
        raw["children"][0]["children"].append(deepcopy(frame))
        self.assertRaises(ValueError, mapping.boards, raw)
        frame["id"] = "CON"
        self.assertRaises(ValueError, mapping.boards, raw)

    def test_recommendation_is_not_auto_binding(self):
        _, before = index_board(design(), "Orbit")
        _, after = index_board(design(True), "Orbit")
        data = mapping.inspect_layers(after.values(), before.values(), {}, "test")
        self.assertEqual(data["cross"], ["Kicker", "Caption"])
        self.assertTrue(
            any(
                x["source"] == "Title" and x["target"] == "TitleNew" and "同名" in x["reason"]
                for x in data["suggestions"]
            )
        )
        self.assertNotIn("bindings", data)
        self.assertIn("Value", [n["id"] for n in data["donors"]])

    def test_tied_candidates_require_a_choice(self):
        n = dict(id="x", parent="b", name="Title", type="text", content="one")
        m = mapping.inspect_layers([n], [dict(n, id="a"), dict(n, id="c")], {}, "preview")
        self.assertTrue(all(hint["tied"] for hint in m["suggestions"]))
        self.assertEqual(len(m["suggestions"]), 2)

    def test_stale_preview_rejected_before_dispatch(self):
        prev = mapping.token(None, "Orbit", self.file.read_bytes())
        self.file.write_text(json.dumps(design(True)), encoding="utf8")
        with (
            patch("pen_canvas.host.exclusive", return_value=nullcontext(("", ""))),
            self.assertRaisesRegex(ValueError, "重新查看"),
        ):
            canvas.run(
                "sync", self.file, reviewed=prev, driver=lambda *a: self.fail("must not reach AE")
            )

    def test_panel_request_no_shell(self):
        fields = [
            "sync",
            str(self.file),
            "Orbit",
            "canvas",
            "2.5",
            "Title=TitleNew",
            "Value=Counter",
            "1",
            "",
            "a" * 64,
        ]
        argv = request("\n".join(fields).encode("utf-16-be").hex())
        for item in (
            "--bind=Title=TitleNew",
            "--reuse=Value=Counter",
            "--follow",
            "--reviewed=" + "a" * 64,
        ):
            self.assertIn(item, argv)
        for k, v in ((3, "manual"), (5, "a=b&x"), (6, ";bad"), (7, "yes"), (8, "V02"), (9, "q")):
            invalid = fields[:]
            invalid[k] = v
            self.assertRaises(ValueError, request, "\n".join(invalid).encode("utf-16-be").hex())

    def test_legacy_actions_and_read_only_picker(self):
        self.assertIn("--mode", command("sync", self.file, "", "smart", 2.5))
        self.assertIn("--open-copy", command("pull", self.file, "", "canvas", 2.5))
        self.assertIn("--target=V12", command("rollback", self.file, "", "canvas", 2.5, target="V12"))
        self.assertRaises(ValueError, command, "pull", self.file, "", "smart", 2.5)
        self.assertNotIn("--mode", command("boards", self.file, "", "manual", 2.5))

    def test_typed_output_escapes_names(self):
        payload = headers(dict(boards=[dict(id="A", name="a\nEND\ncopy <b>")]), "boards")
        self.assertEqual(len(payload), 3)
        self.assertNotIn("<b>", payload[1])
        self.assertNotIn("\n", payload[1])

    def test_template_compiles_headers(self):
        _, before = index_board(design(), "Orbit")
        _, after = index_board(design(True), "Orbit")
        data = mapping.inspect_layers(after.values(), before.values(), {}, "a" * 64)
        output = headers(dict(mapping=data), "mapping")
        self.assertTrue(any(k.startswith("hint Title TitleNew ") for k in output))
        self.assertTrue(any(k.startswith("cross Kicker") for k in output))

    def test_empty_history_does_not_start_an_app(self):
        self.assertEqual(canvas.run("status", self.file)["history"], [])
        self.assertRaises(ValueError, canvas.run, "mapping", self.file)


class FrameComparison(unittest.TestCase):
    def test_transparent_colour_is_ignored(self):
        a = Image.new("RGBA", (17, 13), (255, 16, 0, 0))
        b = Image.new("RGBA", a.size, (0, 0, 255, 0))
        self.assertEqual(metrics(a, b)["pixels"], 0)
        b.putpixel((16, 12), (0, 0, 0, 255))
        data = metrics(a, b)
        self.assertEqual((data["pixels"], data["peak"], data["tiles"][-1]["count"]), (1, 255, 1))

    def test_odd_sizes_and_threshold(self):
        a = Image.new("RGB", (83, 1375))
        b = Image.new("RGB", a.size, (10, 20, 0))
        self.assertEqual(metrics(a, b)["pixels"], 0)
        b.putpixel((23, 1122), (21, 0, 0))
        data = metrics(a, b)
        self.assertEqual(sum(r["count"] for r in data["tiles"]), 1)
        self.assertEqual(data["peak"], 21)

    def test_wrong_resolution(self):
        self.assertRaises(ValueError, metrics, Image.new("L", (2, 2)), Image.new("L", (3, 2)))

    def test_standalone_report_local_and_write_once(self):
        with TemporaryDirectory() as folder:
            out = Path(folder).resolve()
            a, b, h = out / "pen.png", out / "ae.png", out / "report.html"
            Image.new("RGB", (8, 8)).save(a)
            Image.new("RGB", (8, 8), "white").save(b)
            scene = dict(board="A</script>__W__", revision="V01", width=8, height=8)
            result = review(a, b, h, scene)
            self.assertEqual(result["percent"], 100)
            self.assertEqual(load(h.with_suffix(".json")), result)
            html = h.read_text(encoding="utf8")
            self.assertIn("A&lt;/script&gt;__W__", html)
            self.assertIn('id="zoom"', html)
            self.assertIn("#view.native{width:8px", html)
            self.assertRegex(html, r"#view img\{[^}]*background:")
            self.assertEqual(html.count("data:image/png;base64,"), 2)
            self.assertNotIn("https://", html)
            self.assertNotIn("__TILES__", html)
            self.assertRaises(ValueError, review, a, b, h, scene)


if __name__ == "__main__":
    unittest.main()
