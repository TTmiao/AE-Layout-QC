"""Exercise a real, disposable Pen → AE → Pen round trip. Never take a user document."""
import json
from pathlib import Path
import re

BOARD = "QCSetup"
LABEL = "QCText"


def fixture(revised=False):
    def label(name, value, x, y, size):
        return dict(type="text", id=name, name=name, content=value, x=x, y=y,
                    fontFamily="Arial", fontWeight="400", fontSize=size,
                    lineHeight=1.2, fill="#F3F3F3")
    return dict(version="2.28", children=[
        dict(type="frame", id=BOARD, name="Panel / 01", width=720, height=300, x=0, y=0,
             layout="none", fill="#121315", children=[
                 dict(type="rectangle", id="QCAccent", name="Accent",
                      x=44, y=42, width=50, height=4, fill="#FF8137"),
                 label(LABEL, "Layout 02" if revised else "Layout 01", 72 if revised else 44, 86, 52),
                 label("QCInfo", "PEN    /    AFTER EFFECTS", 44, 216, 18)])])


def exercise(root, stage):
    """Target only the generated board in an exact, already checked AEP."""
    if stage not in ("keyframes", "return", "verify"):
        raise ValueError(stage)
    first = stage == "keyframes"
    revision = {"keyframes": "V01", "return": "V02", "verify": "V03"}[stage]
    body = """
(function () {
    var p=app.project, c, title, i, q, t, k;
    function require(ok){ if(!ok)throw Error("Unexpected setup fixture"); }
    require(!p.dirty && p.file && p.file.fsName===File(__TARGET__).fsName);
    for(i=1;i<=p.numItems;i++){
        q=p.item(i);
        if(q instanceof CompItem && q.comment==="PenQC.QCSetup"){require(!c);c=q;}
    }
    require(c && c.width===720 && c.height===300);
    for(i=1;i<=c.numLayers;i++){
        q=c.layer(i);
        if(q.comment==="PenArt|QCText|node"){require(!title);title=q;}
    }
    require(title && title instanceof TextLayer && !title.locked);
    t=title.text.sourceText.value;
    k=title.transform.position;
    require(!k.expressionEnabled && !title.text.sourceText.expressionEnabled);
    __MUTATION__
    __SAVE__
})();
"""
    if first:
        mutation = """
    require(t.text==="Layout 01" && !k.numKeys);
    k.setValueAtTime(0,[0,24]);
    k.setValueAtTime(0.8,[0,0]);
"""
    elif stage == "return":
        mutation = """
    require(t.text==="Layout 02" && k.numKeys===2);
    require(Math.abs(k.keyTime(1))<0.0001 && Math.abs(k.keyTime(2)-0.8)<0.0001);
    require(k.keyValue(1)[1]===24 && k.keyValue(2)[1]===0);
    t.text="Returned from AE";
    title.text.sourceText.setValue(t);
    require(title.text.sourceText.value.text==="Returned from AE");
"""
    else:
        mutation = """
    require(t.text==="Returned from AE" && !title.text.sourceText.numKeys && k.numKeys===2);
    require(Math.abs(k.keyTime(1))<0.0001 && Math.abs(k.keyTime(2)-0.8)<0.0001);
    require(k.keyValue(1)[0]===0 && k.keyValue(1)[1]===24);
    require(k.keyValue(2)[0]===0 && k.keyValue(2)[1]===0);
    require(!p.dirty);
"""
    body = body.replace("__SAVE__", "" if stage == "verify" else "p.save();")
    target = json.dumps(str(root / ("Pen_" + revision + ".aep")), ensure_ascii=True)
    return revision, body.replace("__TARGET__", target).replace("__MUTATION__", mutation)


def roundtrip(root, ae, server=None):
    import pen_canvas as canvas
    import pen_sync as host
    root = Path(root)
    if not root.is_absolute() or root.exists() or root.resolve() != root or not root.parent.is_dir():
        raise ValueError("Choose an unused local directory under an existing folder")
    host.desktop_ae(ae)
    root.mkdir(exist_ok=False)
    # A probe through the normal guarded dispatch rejects open and unsaved projects
    # before the first design document is opened.
    with host.exclusive(root) as lease:
        probe = root / "capabilities.jsx"
        host.bridge.write_new(probe, """
(function () {
    var p = app.project;
    if (p.dirty || p.file || p.numItems) throw Error("Use an empty AE project");
    if (!app.fonts || !app.fonts.getFontsByPostScriptName)
        throw Error("The AE font API is unavailable. Choose a compatible version.");
    var faces = app.fonts.getFontsByPostScriptName("ArialMT");
    if (!faces.length || faces[0].isSubstitute) throw Error("The sample needs Arial Regular.");
})();
""")
        host.dispatch(root, lease, "V00", None, "inspect", probe, ae, 30)
    for revised, stage in enumerate(("keyframes", "return")):
        source = root / ("setup-%d.pen" % revised)
        payload = json.dumps(fixture(bool(revised)), ensure_ascii=False, indent=2)
        source.write_text(payload, encoding="utf-8")
        result = canvas.run("sync", source, board=BOARD, ae=ae, server=server)
        rev, jsx = exercise(root, stage)
        if result.get("revision") != rev or result.get("status") != "pass":
            raise RuntimeError("The sample did not pass reopen verification")
        scene = canvas.load(canvas.record(root, rev, "scene.json"))
        titles = [node for node in scene["nodes"] if node["id"] == LABEL]
        if len(titles) != 1 or abs(titles[0]["b"]["x"] - (72 if revised else 44)) > 0.01:
            raise RuntimeError("The sample text did not move to its expected layout position")
        with host.exclusive(root) as lease:
            job = root / "work" / rev / ("setup-" + stage + ".jsx")
            host.bridge.write_new(job, jsx)
            host.dispatch(root, lease, rev, rev, "inspect", job, ae, 45)
    pulled = canvas.run("pull", source, board=BOARD, ae=ae, server=server)
    copy = Path(pulled.get("copy") or "")
    if (pulled.get("status") != "pass" or pulled.get("revision") != "V02"
            or copy.parent != root or copy == source or not copy.is_file() or copy.resolve() != copy
            or not re.fullmatch(r"Pen-from-AE-V02-[a-f0-9]{8}\.pen", copy.name)
            or source.read_text("utf-8") != payload):
        raise RuntimeError("Expected a separate Pen return copy with an unchanged source")
    returned = json.loads(copy.read_text("utf-8-sig"))
    if not any(n.get("id") == LABEL and n.get("content") == "Returned from AE"
               for n in returned["children"][0]["children"]):
        raise RuntimeError("Returned copy does not contain the expected editable text")
    result = canvas.run("sync", copy, board=BOARD, ae=ae, server=server)
    if result.get("revision") != "V03" or result.get("status") != "pass":
        raise RuntimeError("The returned Pen copy did not pass resync")
    rev, jsx = exercise(root, "verify")
    scene = canvas.load(canvas.record(root, rev, "scene.json"))
    titles = [n for n in scene["nodes"] if n["id"] == LABEL]
    if (len(titles) != 1 or titles[0]["text"] != "Returned from AE"
            or abs(titles[0]["b"]["x"] - 72) > 0.01 or source.read_text("utf-8") != payload):
        raise RuntimeError("The resync changed the original, text or layout position")
    with host.exclusive(root) as lease:
        job = root / "work" / rev / "setup-verify.jsx"
        host.bridge.write_new(job, jsx)
        host.dispatch(root, lease, rev, rev, "inspect", job, ae, 45)
    return dict(status="pass", text="editable", keys=2, reopen=3, resync=rev,
                copy=str(copy), workspace=str(root))
