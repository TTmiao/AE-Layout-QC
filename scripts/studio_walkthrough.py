"""Generate original Pen practice boards using the same planner and role metadata as a real brief."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

from callout_demo import diagram
from layout_knowledge import local_path
from layout_plan import plan, pen, preview, require, save


def brief(revised=False):
    return dict(
        board="Studio", size=[1920,1080], safe=[96,272,1824,855],
        protect=[[684,150,1890,920]], prefer="left", gap=25,
        background="#0C2134", focus="Reading", minContrast=4.5,
        items=[
            dict(id="Headline", role="title", text="星载成像仪" if revised else "光谱成像仪", size=84),
            dict(id="Subhead", role="body", text="光学、数据与供电模块" if revised else "光路与信号采集", size=35),
            dict(id="Reading", role="metric", text="865 nm" if revised else "760 nm", size=94),
            dict(id="Caption", role="label", text="示例波长   /   DEMO BAND", size=26, color="#A5D6DD"),
        ],
    )


def artwork():
    doc = diagram()
    frame = doc["children"][0]
    frame["children"] = [r for r in frame["children"] if r["type"]!="text"]
    return doc


def compose(data, result, revised):
    doc = deepcopy(data)
    frame = doc["children"][0]
    labels = [r for r in diagram()["children"][0]["children"] if r["id"] in ("Index", "Foot")]
    items = pen(result)["children"][0]["children"]
    require(all(r["type"]=="text" for r in items), "Use the editable artwork behind the text")
    frame["children"].extend(labels+items)
    if revised:
        frame["children"].insert(1, dict(type="rectangle", id="Revision", name="Revision", x=1780, y=91,
                                         width=54, height=5, fill="#86DDE4"))
    return doc


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2)+"\n"


def prepare(directory):
    root=local_path(Path(directory).absolute())
    require(root.resolve()==root and root.parent.is_dir(), "Use a local folder under an existing parent")
    root.mkdir(exist_ok=False)
    name=root/"study-00.pen"
    save({name:encode(artwork())})
    return name


def design(directory, plate, library=None, measure=None):
    root=local_path(Path(directory).absolute())
    require(root.resolve()==root and root.is_dir(), "Use the same practice folder")
    plate=local_path(Path(plate).absolute())
    require(plate.resolve()==plate and plate.parent.resolve().is_relative_to(root), "Use the practice PNG")
    art=artwork()
    source=root/"study-00.pen"
    require(local_path(source).resolve()==source and source.read_bytes()==encode(art).encode("utf8"),
            "The background exercise changed. Use a new directory.")
    outputs={}
    for rev in (1,2):
        b=brief(rev==2)
        result=plan(b, measure, [plate], library)
        require(result["options"], "No safe layout with this font")
        stem=f"study-{rev:02d}"
        outputs[root/(stem+".pen")]=encode(compose(art,result,rev==2))
        outputs[root/(stem+".json")]=encode(dict(brief=b,result=result))
        shown=deepcopy(result)
        # A generated path is used only in the HTML, never as an import in the editable document.
        from urllib.parse import quote
        shown["plate"]=quote(plate.relative_to(root).as_posix(),safe="/")
        outputs[root/(stem+".html")]=preview(shown)
    save(outputs)
    return list(outputs)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare","design"])
    parser.add_argument("directory",type=Path)
    parser.add_argument("--plate",type=Path)
    parser.add_argument("--collection",type=Path)
    args=parser.parse_args()
    if args.action=="prepare":
        if args.plate or args.collection:
            parser.error("Run design after syncing the background")
        print(prepare(args.directory))
    else:
        if not args.plate:
            parser.error("Supply the corresponding reopened background PNG with --plate")
        for f in design(args.directory,args.plate,args.collection):
            print(f)


if __name__=="__main__":
    main()
