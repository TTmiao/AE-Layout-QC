"""Same-document components, namespaces and variable scoping. All fixtures stay in memory."""
from copy import deepcopy
import json
import unittest

from pen_artwork import index_board, layer_id, resolve
from pen_components import expand


def frame(key, *children, **style):
    return dict(type="frame", id=key, children=list(children), width=100, height=40, **style)


def ref(key, master, **props):
    return dict(type="ref", id=key, ref=master, **props)


def doc(*nodes, **fields):
    return dict(children=[dict(type="page", id="p", children=list(nodes))], **fields)


def text(key, content="default"):
    return dict(type="text", id=key, content=content, fontFamily="Arial", fontSize=14, fill="#abc")


def flatten(node, owner=None):
    yield [{k: v for k, v in node.items() if k != "children"}, owner, dict(x=0, y=0, width=10, height=10), None]
    for child in node.get("children", []):
        yield from flatten(child, node["id"])


class Components(unittest.TestCase):
    def setUp(self):
        self.badge = frame("badge", text("label"), reusable=True, x=200, y=200)

    def test_independent_instances_and_stable_ae_ids(self):
        board = frame("b", ref("copy", "badge", descendants={"label": {"content": "one"}}),
                      ref("another", "badge", x=15))
        source = doc(board, self.badge)
        old = deepcopy(source)
        tree = expand(source, "b")
        self.assertEqual(source, old)
        first, second = tree["children"]
        self.assertEqual((first["x"], first["y"], second["x"]), (0, 0, 15))
        self.assertEqual(second["children"][0]["content"], "default")
        lines = "\n".join(json.dumps(row) for row in flatten(tree))
        mapped = resolve(lines, index_board(source, "b")[1])
        self.assertEqual(mapped[2]["content"], "one")
        self.assertEqual(mapped[2]["id"], layer_id("copy/label"))
        self.assertEqual(mapped[2]["parent"], "copy")
        self.assertEqual(mapped[4]["origin"], "another/label")

    def test_nested_precedence_and_slot_children(self):
        inner = ref("inner", "badge", descendants={"label": {"content": "inner", "fontSize": 19}})
        template = frame("column", frame("wrap", inner), frame("slot", slot=["badge"]), reusable=True)
        inst = ref("card", "column", descendants={
            "inner/label": {"content": "outer"}, "slot": {"children": [ref("inserted", "badge")]}})
        tree = expand(doc(frame("b", inst), template, self.badge), "b")
        found = {f["id"]: f for f, *_ in flatten(tree)}
        self.assertEqual(found["card/inner/label"]["content"], "outer")
        self.assertEqual(found["card/inner/label"]["fontSize"], 19)
        self.assertIn("card/inserted/label", found)

    def test_reusable_ref_and_typed_replacement(self):
        template = ref("branch", "badge", reusable=True, descendants={"label": {"content": "branch"}})
        board = frame("b", ref("copy", "branch", descendants={"label": dict(type="rectangle", fill="#123")}))
        tree = expand(doc(self.badge, template, board), "b")
        item = tree["children"][0]["children"][0]
        self.assertEqual(item, dict(id="copy/label", type="rectangle", fill="#123"))

    def test_nested_properties_keep_unrelated_overrides(self):
        inner = ref("inner", "badge", descendants={"label": {"content": "kept", "fontSize": 19}})
        template = frame("column", inner, reusable=True)
        inst = ref("card", "column", descendants={"inner": {"descendants": {"label": {"fontSize": 20}}}})
        tree = expand(doc(frame("b", inst), template, self.badge), "b")
        target = next(f for f, *_ in flatten(tree) if f["id"] == "card/inner/label")
        self.assertEqual((target["fontSize"], target["content"]), (20, "kept"))

    def test_page_theme_and_default_boolean(self):
        options = [{"value": True}, {"value": False, "theme": {"mode": "night"}}]
        page = doc(frame("b", enabled="$active"), variables={"active": dict(type="boolean", value=options)},
                   themes={"mode": ["day", "night"]})
        self.assertTrue(expand(page, "b")["enabled"])
        page["children"][0]["theme"] = {"mode": "night"}
        self.assertFalse(expand(page, "b")["enabled"])

    def test_variables_theme_alias_and_percent(self):
        variables = dict(tone=dict(type="color", value=[dict(value="#fff"),
                         dict(theme={"mode": "night"}, value="#111")]),
                         tint=dict(type="color", value="$tone"), pct=dict(type="number", value=35),
                         title=dict(type="string", value="hi"), on=dict(type="boolean", value=True))
        self.badge.update(opacity="$pct", fill=dict(type="color", color="$tint"), enabled="$on")
        self.badge["children"] = [text("label", "$title")]
        board = frame("b", ref("one", "badge"), ref("two", "badge", theme=dict(mode="night")))
        source = doc(self.badge, board, variables=variables, themes={"mode": ["day", "night"]})
        first, second = expand(source, "b")["children"]
        self.assertEqual(first["fill"]["color"], "#fff")
        self.assertEqual(second["fill"]["color"], "#111")
        self.assertEqual(first["opacity"], .35)
        self.assertIs(first["enabled"], True)
        self.assertEqual(second["children"][0]["content"], "hi")

    def test_variant_axis_defaults_and_explicit_overrides(self):
        choices = dict(type="variants", id="options", reusable={"state": ["on", "off"]},
                       children=[frame("off", fill="#111", reusable={"state": "off"}),
                                 frame("on", fill="#eee", reusable={"state": "on"})])
        board = frame("b", ref("a", "options"), ref("z", "options", variant={"state": "off"}))
        first, second = expand(doc(choices, board), "b")["children"]
        self.assertEqual([first["fill"], second["fill"]], ["#eee", "#111"])
        board["children"][1]["variant"]["state"] = "absent"
        with self.assertRaises(ValueError):
            expand(doc(choices, board), "b")

    def test_invalid_inputs_fail_closed(self):
        loop = frame("loop", ref("again", "loop"), reusable=True)
        cycle = dict(a=dict(type="color", value="$b"), b=dict(type="color", value="$a"))
        cases = [doc(frame("b", ref("x", "unknown"))),
                 doc(frame("b", ref("x", "loop")), loop),
                 doc(frame("b", ref("x", "badge", descendants={"dead": {"fill": "#000"}})), self.badge),
                 doc(frame("b", ref("x", "badge", descendants={"label": {"id": "redirect"}})), self.badge),
                 doc(frame("b", fill="$a"), variables=cycle),
                 doc(frame("b", fill="$missing")), doc(frame("b", theme={"mode": "nope"})),
                 doc(frame("b", opacity="$bad"), variables={"bad": dict(type="number", value=123)}),
                 doc(frame("b", ref("x", "badge", descendants={"label": dict(type="script")})), self.badge),
                 doc(frame("b"), imports={"file": "other.pen"}),
                 doc(frame("b", art={"url": "unsafe.png"})),
                 doc(frame("b", fill=dict(type="image", url="../outside.png"))),
                 doc(frame("b", dict(type="script", id="active"))),
                 doc(frame("b", ref("x", "badge")), self.badge, self.badge)]
        for i, source in enumerate(cases):
            with self.subTest(i=i), self.assertRaises(ValueError):
                expand(source, "b")
