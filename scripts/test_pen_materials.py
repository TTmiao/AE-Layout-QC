"""Saved-copy, paint isolation, clipping and native path regressions."""

import json
import math
import unittest
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image

import pen_artwork as art
import pen_canvas as canvas
from pen_capture import board_nodes
from pen_lab_demo import example, lab
from pen_materials import effects, fallback, listing, prepare, ramp
from pen_paths import contours, convert
from pen_scene import compile_scene


def node(key, kind, owner=None, **props):
    return dict(id=key, type=kind, parent=owner, bounds=dict(x=1, y=1, width=100, height=60), **props)


class SVG(unittest.TestCase):
    def test_subpaths_relative_close(self):
        a, b = convert("M0,0h10v10l-10 0z m2 2 2 2 0 -2Z", [0, 0, 10, 10], 20, 20)
        self.assertTrue(a["closed"])
        self.assertEqual(a["vertices"], [[-10, -10], [10, -10], [10, 10], [-10, 10]])
        self.assertEqual(b["vertices"], [[-6, -6], [-2, -2], [-2, -6]])

    def test_quadratic_reflection(self):
        a = convert("M0 0 Q3 6 6 0 T12 0", [0, -3, 12, 6], 12, 6)[0]
        self.assertEqual(a["outTangents"], [[2, 4], [2, -4], [0, 0]])
        self.assertEqual(a["inTangents"][-1], [-2, -4])

    def test_tight_bounds_use_extrema(self):
        a = convert("M0 0 C0 100 100 100 100 0", None, 100, 75)[0]
        self.assertAlmostEqual(a["vertices"][0][1], -37.5)
        self.assertAlmostEqual(a["outTangents"][0][1], 100)

    def test_cubic_close_preserves_incoming_tangent(self):
        a = convert("M5 5c2 -2 4 0 4 4S4 9 5 5z", [0, 0, 10, 10], 10, 10)[0]
        self.assertEqual(len(a["vertices"]), 2)
        self.assertEqual(a["inTangents"][0], [-1, 4])
        self.assertEqual(a["outTangents"][1], [0, 4])

    def test_rotated_elliptical_arc(self):
        parts = contours("M10 0 A10 10 45 0 1 0 10 l-8 -2")[0][0]
        self.assertEqual(parts[-2][-1], 10j)
        self.assertEqual(parts[-1][-1], -8 + 8j)
        self.assertAlmostEqual(parts[0][1].real, 10, places=5)
        self.assertGreater(parts[0][1].imag, 0)

    def test_empty_thin_and_invalid(self):
        self.assertEqual(convert("M2e1 7h6", None, 6, 2)[0]["vertices"], [[-3, 0], [3, 0]])
        for geom in (
            "...",
            "Z",
            "M0 0Z",
            "L2 2",
            "M3 4H",
            "M0 0A9 9 0 0 2 2 3",
            "M0 0 X3",
            "M1 1L0 9e300",
        ):
            with self.subTest(geometry=geom), self.assertRaises(ValueError):
                contours(geom)
        with self.assertRaises(ValueError):
            convert("M0 0l1 1", [0, 0, 0, 1], 3, 4)


class MaterialTests(unittest.TestCase):
    def test_solid_ramp_and_isolated_alpha(self):
        f = lab()["children"][0]["children"][1]
        self.assertIsNone(fallback(f))
        ends = ramp(f["fill"], dict(height=100), "r")
        self.assertEqual(ends[0][1], -50)
        self.assertEqual(ends[1][1], 50)
        c = f["fill"]
        c["colors"][0]["color"] = "#2344"
        self.assertEqual(fallback(f), "gradient")
        c["colors"][0]["color"] = "#222"
        c["rotation"] = 41
        self.assertEqual(fallback(f), "gradient")

    def test_isolated_board_stroke_is_clipped_once(self):
        gradient = dict(type="gradient", gradientType="linear", rotation=38,
                        colors=[dict(color="#def", position=0), dict(color="#123", position=1)])
        board = node("root", "frame", fill=gradient, stroke="#fff3", strokeWidth=1,
                     cornerRadius=7, children=[dict(type="text", content="Keep editable")])
        for alignment in ("center", "outer", "inner"):
            for clip in (False, True):
                with self.subTest(alignment=alignment, clip=clip):
                    root = dict(board, strokeAlignment=alignment, clip=clip)
                    _, reason, wrapper = art.material_sheet([root])[0]
                    self.assertEqual(reason, "gradient")
                    self.assertTrue(wrapper["clip"])
                    self.assertEqual((wrapper["width"], wrapper["height"]), (100, 60))
                    face, = wrapper["children"]
                    self.assertEqual(face["type"], "rectangle")
                    self.assertNotIn("children", face)
                    for field in ("fill", "stroke", "strokeWidth", "strokeAlignment", "cornerRadius"):
                        self.assertEqual(face[field], root[field])
                    clean, extra = prepare(dict(root, art={"url": "skin.png"}))
                    self.assertEqual(extra["art"]["url"], "skin.png")
                    self.assertIsNone(clean["fill"])
                    self.assertIsNone(clean["stroke"])
                    self.assertEqual(bool(extra.get("clip")), clip)
        self.assertEqual(art.material_sheet([dict(board, fill="#abc", strokeAlignment="center")]), [])

    def test_isolated_stroke_does_not_crop_nested_art(self):
        board = node("root", "frame")
        leaf = node("leaf", "frame", "root", fill=["#111", "#222"], stroke="#fff")
        for alignment in ("center", "outer"):
            with self.assertRaisesRegex(ValueError, "leaf"):
                art.material_sheet([board, dict(leaf, strokeAlignment=alignment)])
        self.assertEqual(len(art.material_sheet([board, dict(leaf, strokeAlignment="inner")])), 1)
        with self.assertRaisesRegex(ValueError, "leaf"):
            art.material_sheet([dict(leaf, parent=None, strokeAlignment="unknown")])

    def test_no_group_flattening(self):
        rec = node(
            "test",
            "frame",
            fill=["#fff", "#11234466"],
            children=[dict(type="text", content="Never burn in")],
        )
        data = art.material_sheet([rec])
        self.assertEqual(len(data), 1)
        self.assertNotIn("Never burn in", json.dumps(data[0][2]))
        self.assertEqual(data[0][2]["children"][0]["type"], "rectangle")
        self.assertEqual(data[0][2]["children"][0]["fill"], rec["fill"])

    def test_do_not_flatten_type(self):
        text = node("t", "text", fill=["#abc", "#fff"], content="Editable")
        with self.assertRaises(ValueError):
            art.material_sheet([text])
        with self.assertRaises(ValueError):
            prepare(dict(text, content=[dict(text="Runs")]))

    def test_shadow_and_glass(self):
        g = node(
            "G",
            "rectangle",
            effect=[
                dict(type="shadow", color="#f004", blur=12, offset=dict(x=3, y=4)),
                dict(type="glass", tint="#fff4", blur=9),
            ],
        )
        clean, meta = prepare(g)
        self.assertEqual(clean["fill"], "#FFFFFF44")
        self.assertEqual(meta["fx"]["shadow"]["distance"], 5)
        self.assertAlmostEqual(meta["fx"]["shadow"]["angle"], math.degrees(math.atan2(3, -4)))
        self.assertEqual(meta["fx"]["background_blur"], 9)
        self.assertEqual(listing([g])["approximate"], ["G"])

    def test_unsupported_fx_fail(self):
        for value in (
            [dict(type="glow")],
            [dict(type="shadow")] * 2,
            [dict(type="background_blur", radius=-2)],
        ):
            with self.assertRaises(ValueError):
                effects(node("p", "rectangle", effect=value))
        with self.assertRaises(ValueError):
            prepare(node("p", "ellipse", flipY=True))

    def test_rounded_root_clips_descendants_only_when_enabled(self):
        root = node("frame", "frame", clip=True, cornerRadius=9)
        group = node("section", "frame", "frame", clip=True, cornerRadius=4)
        paint = node("panel", "rectangle", "section", fill="#fff")
        data = dict(nodes=[root, group, paint], board="frame", revision="V01", assets={}, source="1")
        scene = compile_scene(data)["nodes"]
        self.assertNotIn("clips", scene[0])
        self.assertEqual([c["r"] for c in scene[1]["clips"]], [9])
        self.assertEqual([c["r"] for c in scene[2]["clips"]], [9, 4])
        root["clip"] = False
        self.assertEqual([c["r"] for c in compile_scene(data)["nodes"][2]["clips"]], [4])

    def test_multi_clip_stack(self):
        a = node("b", "frame", clip=True)
        x = node("x", "frame", "b", clip=True, cornerRadius=12)
        y = node("y", "frame", "x", clip=True)
        z = node("z", "path", "y", geometry="M0 0 L10 10", stroke="#fab", strokeWidth=2)
        d = dict(nodes=[a, x, y, z], board="b", revision="V01", assets={}, source="1")
        target = compile_scene(d)["nodes"][-1]
        self.assertEqual([c["id"] for c in target["clips"]], ["x", "y"])
        self.assertEqual(target["kind"], "path")
        self.assertEqual(target["clips"][0]["r"], 12)

    def test_rounded_image(self):
        n = node(
            "I", "rectangle", "b", cornerRadius=9, fill=dict(type="image", url="i.png", mode="contain")
        )
        a = node("b", "frame")
        result = compile_scene(
            dict(nodes=[a, n], board="b", revision="V01", assets={"i.png": "x"}, source="x")
        )
        self.assertEqual(result["nodes"][1]["radius"], 9)
        self.assertEqual(result["nodes"][1]["fit"], "contain")

    def test_saved_material_files_are_frozen(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            data = b"test"
            (root / "face.png").write_bytes(data)
            node = dict(
                kind="group", art=dict(url="face.png", checksum=art.hashlib.sha256(data).hexdigest())
            )
            canvas.freeze_assets(root, dict(nodes=[node]))
            self.assertEqual((root / node["art"]["media"]).read_bytes(), data)
            (root / "face.png").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                canvas.freeze_assets(root, dict(nodes=[node]))


class CaptureTests(unittest.TestCase):
    def test_stroke_inferred_from_export_survives_paint_isolation(self):
        # Pen omits the default alignment in Get(), but includes its ink in Export().
        box = dict(x=0, y=0, width=40, height=24)
        gradient = dict(type="gradient", gradientType="linear", rotation=25,
                        colors=[dict(color="#345", position=0), dict(color="#123", position=1)])
        frame = dict(type="frame", id="card", stroke="#ddd", strokeWidth=1,
                     cornerRadius=5, clip=True, fill=gradient, **box)
        label = dict(type="text", id="title", fontFamily="Arial", fontSize=10,
                     fill="#fff", content="Test")
        tree = dict(version="2.28", children=[dict(frame, children=[label])])
        measured = "\n".join([json.dumps([frame, None, box, None]),
                              json.dumps([label, "card", dict(x=6, y=5, width=25, height=12), None])])
        with TemporaryDirectory() as folder:
            path = Path(folder).resolve() / "example.pen"
            path.write_text(json.dumps(tree), encoding="utf8")
            work = path.parent / "work" / "V01" / "pen"

            def call(tool, args):
                if tool != "execute":
                    return ""
                if args["description"] == "Resolve saved artboard":
                    return "## Print output\n" + measured
                if args["description"] == "Export saved board":
                    image = Image.new("RGBA", (82, 50), "navy")
                    image.paste("white", (14, 12, 20, 20))
                    image.save(next(work.glob("preview-*")) / "card.png")
                else:
                    self.assertEqual(args["description"], "Export isolated paints")
                    sheet = json.loads((work / "paints.pen").read_text("utf8"))
                    wrapper, = sheet["children"][0]["children"]
                    self.assertEqual(wrapper["children"][0]["strokeAlignment"], "center")
                    self.assertNotIn("title", json.dumps(wrapper))
                    target = next(work.glob("art-*")) / (wrapper["id"] + ".png")
                    Image.new("RGBA", (80, 48), "navy").save(target)
                return ""

            tools = {"open_document", "close_document"}
            with patch.object(art, "desktop", return_value=nullcontext((tools, call))):
                layout = art.capture(path, "V01", "card")
            data = json.loads(layout.read_text("utf8"))
            self.assertNotIn("strokeAlignment", data["nodes"][0])
            root, text = compile_scene(data)["nodes"]
            self.assertEqual(root["art"]["reason"], "gradient")
            self.assertIsNone(root["stroke"])
            self.assertEqual((text["kind"], text["text"]), ("text", "Test"))
            self.assertEqual(text["clips"][0]["r"], 5)
            self.assertEqual(json.loads(path.read_text("utf8")), tree)

    def test_legacy_separation(self):
        with self.assertRaises(ValueError):
            board_nodes(lab(), "Spectrum")
        board, index = art.index_board(lab(), "Spectrum")
        self.assertEqual(board, "Spectrum")
        self.assertEqual(listing(index.values())["instances"], ["Band01", "Band02"])

    def test_instance_identity_not_text(self):
        a, b = art.layer_id("A/T"), art.layer_id("B/T")
        self.assertNotEqual(a, b)
        self.assertEqual(a, art.layer_id("A/T"))
        for value in ("a|base", "A/..", None):
            with self.assertRaises(ValueError):
                art.layer_id(value)

    def test_resolve_uses_measured_parent_bounds(self):
        f = dict(id="board", type="frame", parent=None, clip=True)
        c = dict(id="i", type="ref", ref="master", parent="board")
        src = dict(board=f, i=c)
        b = dict(x=0, y=0, width=50, height=55)

        def read(clip):
            raw = "\n".join(
                json.dumps(t)
                for t in [
                    (dict(f, clip=clip), None, b, None),
                    (dict(type="frame", id="i"), "board", b, None),
                    (dict(type="text", id="i/T", content="Gain"), "i", b, "partially clipped"),
                ]
            )
            return art.resolve(raw, src)

        self.assertEqual(read(True)[2]["parent"], "i")
        self.assertEqual(read(True)[1]["instance"], "master")
        with self.assertRaises(ValueError):
            read(False)

    def test_active_and_external_content_rejected(self):
        for n in (
            dict(type="shader"),
            dict(type="browser"),
            dict(type="script"),
            dict(imports={"x": "file"}),
        ):
            obj = deepcopy(lab())
            obj["children"].append(n)
            with self.assertRaises(ValueError):
                art.index_board(obj, "Spectrum")

    def test_component_change_without_new_id(self):
        with TemporaryDirectory() as folder:
            root = example(Path(folder).resolve() / "lab")
            doc = root / "spectrum-0.pen"
            a = canvas.run("diff", doc, "Spectrum")
            self.assertIn("Volume", a["appearance"]["localPNG"])
            self.assertFalse((root / "核验").exists())
            self.assertNotIn("Lens", a["appearance"]["localPNG"])

    def test_reserved_geometry_is_requested(self):
        self.assertIn("includePathGeometry:true", art.MEASURE)
        self.assertNotIn("eval(", art.MEASURE)

    def test_snapshot_closes_owned_copy(self):
        with TemporaryDirectory() as folder:
            file = Path(folder).resolve() / "a.pen"
            file.write_text("{}")
            seq = []

            def mock(name, params):
                self.assertEqual(file.as_uri(), params["uri"])
                seq.append(name)

            with self.assertRaises(RuntimeError), art.snapshot(mock, file):
                raise RuntimeError("export stopped")
            self.assertEqual(seq, ["open_document", "close_document"])

    def test_existing_workspace_does_not_get_overwritten(self):
        with TemporaryDirectory() as folder:
            root = example(Path(folder).resolve() / "lab")
            (root / "work/V01").mkdir(parents=True)
            with patch.object(art, "desktop") as bridge, self.assertRaises(ValueError):
                art.capture(root / "spectrum-0.pen", "V01", "Spectrum")
            bridge.assert_not_called()


if __name__ == "__main__":
    unittest.main()
