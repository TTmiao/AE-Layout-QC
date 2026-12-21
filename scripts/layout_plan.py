"""Compose editable Pen text blocks using measured runs and explicit reading roles."""
import argparse
from functools import lru_cache
from html import escape
import json
import math
import os
from pathlib import Path
import re
import sys
import unicodedata

from layout_knowledge import INDEX, by_topic, local_path, read


OPEN = "（【「『《〈“‘([{"
CLOSE = "，。！？、；：）】」』》〉”’)]},.:;!?"
WORD = re.compile(r"[A-Za-z0-9]+(?:[./_:@+-][A-Za-z0-9]+)*")
QUANTITY = re.compile(r"[-+−]?\d+(?:[.,]\d+)*[ \u00a0]*(?:[A-Za-zµμΩ]+[²³]?(?:/[A-Za-zµμΩ]+[²³]?)?|"
                      r"千瓦时|千瓦|千克|公斤|小时|公里|千米|厘米|毫米|平方米|万人次|人次|"
                      r"亿元|万元|万台|分钟|°C|[万亿年月日台人元米秒吨%％℃Ω°㎡])")
ANCHORS = ("left", "right", "top", "bottom")
# Default values are examples for a 1920 x 1080 composition, not QC thresholds.
ROLES = {"title":(86,700,"#F7F9F8"), "subtitle":(46,400,"#F7F9F8"),
         "body":(36,400,"#CED8E0"), "label":(28,400,"#FFB781"),
         "metric":(74,700,"#FFB781"), "note":(26,400,"#BECBD4"),
         "product":(62,700,"#F7F9F8"), "emphasis":(42,700,"#FFB781")}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def number(x, lo, hi):
    require(type(x) in (int, float) and lo <= x <= hi, f"Expected a number in [{lo}, {hi}]")
    return x


def color(s):
    require(isinstance(s, str) and re.fullmatch("#[0-9A-Fa-f]{6}", s), "Use a six-digit hex color")
    return s


def box(rect, size):
    require(isinstance(rect, list) and len(rect)==4, "Expected [left, top, right, bottom]")
    a,b,c,d = [number(v, 0, size[i%2]) for i,v in enumerate(rect)]
    require(a < c and b < d, "Invalid rectangle or safe area")
    return [a,b,c,d]


def blocked_breaks(value, phrases):
    locked = set()
    for term in phrases:
        require(isinstance(term, str) and term and term in value, "Check protected phrase")
        for m in re.finditer("(?="+re.escape(term)+")", value):
            locked.update(range(m.start()+1, m.start()+len(term)))
    for regex in (WORD, QUANTITY, re.compile(r"……|——|[\U0001F1E6-\U0001F1FF]{2}")):
        for m in regex.finditer(value):
            locked.update(range(m.start()+1, m.end()))
    for i in range(1, len(value)):
        a,b = value[i-1], value[i]
        if (value[:i].rstrip().endswith(tuple(OPEN)) or b in CLOSE or b.isspace() or a in "\u00a0\u200d" or b == "\u200d"
                or unicodedata.category(b).startswith("M") or "\U0001F3FB" <= b <= "\U0001F3FF"):
            locked.add(i)
    return locked


def wrap(value, width, measure, phrases=(), max_lines=4):
    """Minimize line count, then penalize poor semantic breaks and raggedness."""
    require(isinstance(value, str) and len(value)<=240, "Use up to 240 characters per block")
    raw = value.replace("\r\n","\n").replace("\r","\n")
    require(all(s.strip() for s in raw.split("\n")) and
            all(ch == "\n" or unicodedata.category(ch) not in ("Cc","Cs") for ch in raw),
            "Expected nonempty lines without control characters")
    require(isinstance(phrases,(list,tuple)) and len(phrases)<=32, "Invalid phrases")
    require(type(max_lines) is int and 1 <= max_lines <= 8, "Invalid maxLines")
    number(width, .01, 65536)
    locked = blocked_breaks(raw, phrases)
    advice = []
    if re.search(r"[，。！？；：、][）」』】”’]|[」』】”’][、，。！？]", raw):
        advice.append("punctuation")
    if "\n" in raw:
        lines = raw.split("\n")
        if any(s.lstrip()[0] in CLOSE or s.rstrip()[-1] in OPEN for s in lines):
            advice.append("manualBreak")
    elif measure(raw) <= width:
        lines = [raw]
    else:
        n = len(raw)
        dp = {0: (0, 0., [])}
        for i in range(n):
            if i not in dp or dp[i][0] >= max_lines:
                continue
            for j in range(i+1, n+1):
                if j in locked:
                    continue
                line = raw[i:j]
                actual = measure(line)
                if actual > width:
                    # Only prune once well past the edge to allow small kerning changes.
                    if actual > width*1.15:
                        break
                    continue
                if not line.strip():
                    continue
                # Keep a complete measurement on a new line ahead of an arbitrary
                # split within the preceding Chinese phrase.
                boundary = (j==n or line[-1] in CLOSE or line[-1].isspace() or
                            bool(QUANTITY.match(raw, j)) or raw[j] in OPEN)
                if any(line.endswith(s) or raw[j:].startswith(s) for s in phrases):
                    boundary = True
                cost = (1-actual/width)**2 + (0 if boundary else .18)
                if j<n and raw[j] in "的了着吗呢，。":
                    cost += .35
                if len(line.strip()) == 1:
                    cost += .8
                option = (dp[i][0]+1, dp[i][1]+cost, dp[i][2]+[line])
                if j not in dp or option[:2] < dp[j][:2]:
                    dp[j] = option
        if n not in dp:
            return None
        lines = dp[n][2]
        if any(len(s.strip())==1 for s in lines):
            advice.append("orphan")
    widths = [measure(s) for s in lines]
    if len(lines)>max_lines or max(widths)>width:
        return None
    return dict(lines=lines, widths=[round(x,3) for x in widths], advice=advice)


def example():
    return dict(board="Studio",size=[1920,1080],focus="Headline",prefer="left",
                items=[
                    dict(id="Headline", role="title", text="从星光中读懂时间",phrases=["读懂时间"]),
                    dict(id="Subhead", role="body", text="观测站开放日 · 近地轨道观测", phrases=["近地轨道"]),
                    dict(id="Reading", role="metric", text="16,200 km"),
                    dict(id="Caption", role="label", text="ORBITAL DISTANCE")])


class Fonts:
    """One local type family, two explicit weights. AE remains authoritative."""
    def __init__(self, regular=None, bold=None):
        from PIL import ImageFont
        windows = Path(os.environ.get("WINDIR", ""))/"Fonts"
        self.paths = {400:regular or windows/"msyh.ttc", 700:bold or windows/"msyhbd.ttc"}
        self.loader = ImageFont.truetype

    @lru_cache(maxsize=48)
    def __call__(self, weight, size):
        p = local_path(Path(self.paths[weight]))
        require(p.is_file(), "Specify local --regular and --bold font files")
        f = self.loader(str(p), size*2)
        @lru_cache(maxsize=512)
        def width(s):
            l, _, r, _ = f.getbbox(s)
            return (max(r, f.getlength(s))-min(0,l))/2
        return width


def ident(v):
    require(isinstance(v,str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,62}", v), "Invalid ID")
    return v


def prepare(doc, measure):
    require(isinstance(doc,dict), "Expected a composition brief")
    size = doc.get("size")
    require(isinstance(size,list) and len(size)==2 and
            all(type(x) is int and 128<=x<=16384 for x in size), "Invalid canvas size")
    width,height = size
    margin = round(min(size)*.08)
    safe = box(doc.get("safe",[margin,margin,width-margin,height-margin]),size)
    gap = number(doc.get("gap",round(min(size)*.027)),0,height)
    items = doc.get("items")
    require(isinstance(items,list) and 1<=len(items)<=20, "Choose one to twenty items")
    board = ident(doc.get("board","Studio"))
    require(not re.fullmatch(r"(?i:con|prn|aux|nul|com[0-9]|lpt[0-9])",board),
            "Unsafe frame ID for PNG export")
    ids, data = {board}, []
    for x in items:
        require(isinstance(x,dict) and isinstance(x.get("role"),str) and x["role"] in ROLES,
                "Unknown or missing role")
        require(isinstance(x.get("text"), str) and x["text"].strip(), "Missing text")
        key = ident(x.get("id"))
        require(key not in ids, "Duplicate board or item ID")
        ids.add(key)
        default,weight,fill = ROLES[x["role"]]
        px = x.get("size",max(12,round(default*min(size)/1080)))
        require(type(px) is int and 6<=px<=1296, "Check font size")
        weight = x.get("weight",weight)
        require(type(weight) is int and weight in (400,700), "Choose a 400 or 700 font face")
        data.append(dict(id=key, role=x["role"], size=px, weight=weight, color=color(x.get("color",fill)),
                         leading=number(x.get("leading",1.28),1,3), raw=x.get("text"),
                         maxLines=x.get("maxLines",4), phrases=x.get("phrases",[]),
                         measure=measure(weight, px)))
    focus = ident(doc.get("focus",data[0]["id"]))
    require(focus in ids-{board}, "Missing focus item")
    prefer = doc.get("prefer","left")
    require(prefer in ANCHORS, "Invalid preferred edge")
    return board, size, safe, gap, data, focus, prefer


def layout(items, width, gap):
    rows, y = [], 0.
    for item in items:
        wrapped = wrap(item["raw"],width,item["measure"],item["phrases"],item["maxLines"])
        if not wrapped:
            return None
        row = {k:item[k] for k in ("id","role","size","weight","color","leading")}
        h = math.ceil(item["size"]*item["leading"]*len(wrapped["lines"]))
        row.update(wrapped, text="\n".join(wrapped["lines"]), dy=y, h=h, w=math.ceil(max(wrapped["widths"])))
        rows.append(row)
        y += h+gap
    return rows,y-gap


def candidate(layout_result, safe, anchor, width):
    if not layout_result:
        return None
    rows,h = layout_result
    left,top,right,bottom = safe
    if h>bottom-top:
        return None
    # Pin the actual text group to the right edge, keeping all lines left aligned.
    x = right-max(row["w"] for row in rows) if anchor=="right" else left
    y = top if anchor=="top" else bottom-h if anchor=="bottom" else round((top+bottom-h)/2,3)
    placed = []
    for row in rows:
        item = dict(row)
        start = y+item.pop("dy")
        item["box"] = [x,start,x+item.pop("w"),start+item.pop("h")]
        if item["box"][2]>right or item["box"][3]>bottom+.001 or start<top-.001:
            return None
        placed.append(item)
    return dict(anchor=anchor, width=width, items=placed,
                bounds=[x,y,max(r["box"][2] for r in placed),y+h])


def plan(doc, measure=None, plates=(), collection=None):
    board,size,safe,gap,items,focus,prefer = prepare(doc, measure or Fonts())
    family = doc.get("family","Microsoft YaHei")
    require(isinstance(family,str) and family.isprintable() and family.strip() and len(family)<=80
            and not family.startswith("$"), "Specify a single font family")
    result = dict(schema=1, board=board, size=size, safe=safe, focus=focus,
                  background=color(doc.get("background","#111E2A")), family=family,
                  reading=[focus]+[r["id"] for r in items if r["id"]!=focus],
                  options=[], rejected=[], advice=[],
                  unverified=["Verify font coverage, final glyph bounds and alignment in Pen and AE",
                              "Check first fixation and readability at viewing size"])
    scores = {x["id"]:x["size"]*(1.10 if x["weight"]==700 else 1) for x in items}
    if any(v>=scores[focus] and k!=focus for k,v in scores.items()):
        result["advice"].append("hierarchy")
    measured = {}
    protected = doc.get("protect", [])
    require(isinstance(protected, list) and len(protected) <= 100, "Specify up to 100 protected boxes")
    protected = [box(p, size) for p in protected]
    for anchor in ANCHORS:
        fraction = .52 if anchor in ("left","right") else .82
        width = int((safe[2]-safe[0])*fraction)
        if width < 1:
            continue
        if width not in measured:
            measured[width] = layout(items,width,gap)
        option = candidate(measured[width],safe,anchor,width)
        # A longer revision can still fit by wrapping inside the free side column.
        # Keep manual line breaks, unbreakable names, font sizes and the protected boxes.
        if option and protected and anchor in ("left", "right"):
            from layout_background import intersects
            for _ in protected:
                hits = [p for p in protected if any(intersects(r["box"], p) for r in option["items"])]
                if not hits:
                    break
                available = min(p[0]-safe[0] if anchor=="left" else safe[2]-p[2] for p in hits)
                narrow = math.floor(available)
                if not 0 < narrow < option["width"]:
                    break
                if narrow not in measured:
                    measured[narrow] = layout(items, narrow, gap)
                wrapped = candidate(measured[narrow], safe, anchor, narrow)
                if not wrapped:
                    break
                option = wrapped
                option["reflow"] = dict(previousWidth=width, reason="protectedColumn")
        if not option:
            result["rejected"].append(dict(anchor=anchor, reason="doesNotFit"))
            continue
        option["score"] = round(sum(len(r["lines"])-1 for r in option["items"])*2 +
                                sum("orphan" in r["advice"] for r in option["items"])*3 +
                                (0 if anchor==prefer else .8) + fraction*.2, 3)
        result["options"].append(option)
    if plates or any(k in doc for k in ("protect", "avoidInferred", "minContrast")):
        from layout_background import rank
        rank(result, doc, plates, box)
    result = finish(result)
    topics = [k for k in result["advice"] if k in INDEX] + ["hierarchy", "reading", "wrap", "motion"]
    if any(re.search(r"[，。！？、“”《》：；]", x["raw"]) for x in items):
        topics.append("punctuation")
    if plates:
        topics.extend(["subject", "contrast"])
    result["knowledge"] = by_topic(topics, collection)
    return result


def finish(result):
    result["options"].sort(key=lambda o:o["score"])
    result["status"] = "candidate" if result["options"] else "blocked"
    if result["options"]:
        result["advice"].extend(result["options"][0].get("risk",{}).get("advice",[]))
        for x in result["options"][0]["items"]:
            result["advice"].extend(x["advice"])
    result["advice"] = list(dict.fromkeys(result["advice"]))
    result["methods"] = [INDEX[k]["action"] for k in result["advice"] if k in INDEX]
    return result


def pen(result, choice=0):
    require(0<=choice<len(result["options"]), "No applicable candidate at that index")
    o = result["options"][choice]
    w,h = result["size"]
    nodes = []
    if result.get("plate"):
        nodes.append(dict(id="LayoutPlate",type="rectangle",name="Background",x=0,y=0,
                          width=w,height=h,fill=dict(type="image",url=result["plate"],mode="cover")))
    for row in o["items"]:
        x,y = row["box"][:2]
        position = result["reading"].index(row["id"]) + 1
        nodes.append(dict(id=row["id"], type="text", name=f'{row["role"]} / {row["id"]} / {position:02d}',
                          content=row["text"], x=x, y=y, fontFamily=result["family"],
                          fontWeight=str(row["weight"]), fontSize=row["size"], textGrowth="auto",
                          lineHeight=row["leading"], fill=row["color"]))
    board = dict(id=result["board"], type="frame", name="Layout / "+o["anchor"], x=0, y=0,
                 layout="none", width=w, height=h, fill=result["background"], children=nodes)
    return dict(version="2.28", children=[board])


def preview(result):
    w,h = result["size"]
    labels = dict(left="左侧", right="右侧", top="上方", bottom="下方")
    out = ['<!doctype html><html lang="zh"><meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width,initial-scale=1">',
           '<title>排版候选 · Layout QC</title><style>',
           'body{margin:4vw;background:#f7f6f1;color:#1b2832;font:16px system-ui}header{font-weight:700}',
           'main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,480px),1fr));gap:24px}',
           'figure{margin:0}svg{display:block;width:100%}figcaption{margin:12px 0 22px}',
           '</style><header>AE　/　LAYOUT QC</header><h1>排版候选</h1>',
           '<p>阅读顺序　'+' → '.join(map(escape,result["reading"]))+'</p><main>']
    if not result["options"]:
        out.append("<p>没有满足当前版面约束的候选。请核查保护区、字号与可用空间。</p>")
    for i,o in enumerate(result["options"]):
        out.append(f'<figure><svg viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">')
        out.append(f'<rect width="{w}" height="{h}" fill="{result["background"]}"/>')
        if result.get("plate"):
            out.append(f'<image href="{escape(result["plate"],quote=True)}" width="{w}" height="{h}"/>')
        for x,y,r,b in result.get("protect", []):
            out.append(f'<rect x="{x}" y="{y}" width="{r-x}" height="{b-y}" fill="#959EA5" fill-opacity=".28"/>')
        for row in o["items"]:
            x,y = row["box"][:2]
            for j,t in enumerate(row["lines"]):
                base = y+row["size"]*(1+row["leading"]*j)
                out.append(f'<text x="{x}" y="{base}" xml:space="preserve" font-size="{row["size"]}" '
                           f'font-family="{escape(result["family"],quote=True)}" font-weight="{row["weight"]}" '
                           f'fill="{row["color"]}">{escape(t)}</text>')
        note = ""
        if "risk" in o:
            sample = o["risk"]["worst"]
            share = "&lt;0.1%" if 0<sample["below"]<.001 else f'{sample["below"]:.1%}'
            note = (f' · 底图 {sample["plate"]} / {escape(sample["id"])}'
                    f' · 对比不足 {share} · 边缘 {sample["edges"]:.1%}')
        out.append(f'</svg><figcaption>0{i+1}　{labels[o["anchor"]]} · {o["width"]} px{note}</figcaption></figure>')
    out.append('</main><p>浏览器示意，按实机字形与最终背景复核。灰色区域表示主体保护区。</p>')
    if any(x.get("sourceBits")==16 for x in result.get("sampling",{}).get("frames",[])):
        out.append("<p>含 16 位底片，排版风险按 8 位 RGB 估算。请在母版复核细节与对比度。</p>")
    if result["options"]:
        out.append('<h2>进入 AE</h2><p>按节点 ID 同步画板。多选点文本，打开「文字动效」，'
                   '通过「内容优先」读取图层名里的顺序。核对第一行、型号与参数，先在副本试播。</p>')
    out.append('<h2>本次设计建议</h2>')
    for r in result.get("knowledge", []):
        out.append(f'<details><summary>{escape(r["action"])}</summary>'
                   f'<p>适用情况　{escape(r["when"])}<br>例外　{escape(r["exception"])}'
                   f'<br>复核　{escape(r["check"])}</p>')
        for case in r["cases"]:
            out.append(f'<p>本地案例　{escape(case["id"])}　/　{case["start"]:g}–{case["end"]:g} 秒'
                       f'<br>{escape(case["when"])}　·　{escape(case["action"])}'
                       f'<br>例外　{escape(case["exception"])}<br>复核　{escape(case["check"])}</p>')
        out.append('</details>')
    out.append('</html>')
    return "".join(out)


def save(outputs):
    for path in outputs:
        if local_path(path).exists():
            raise FileExistsError(path)
        require(path.parent.is_dir() and path.resolve()==path.absolute(), "Use a new local path without links")
    for p,s in outputs.items():
        with p.open("x",encoding="utf8",newline="\n") as f:
            f.write(s)


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__)
    source = a.add_mutually_exclusive_group(required=True)
    source.add_argument("--brief", type=Path)
    source.add_argument("--example", action="store_true")
    a.add_argument("--regular", type=Path)
    a.add_argument("--bold", type=Path)
    a.add_argument("--out", type=Path)
    a.add_argument("--preview", type=Path)
    a.add_argument("--collection", type=Path, help="Include reviewed local cases in the report and preview only")
    a.add_argument("--pen", type=Path)
    a.add_argument("--choice", type=int, default=1)
    a.add_argument("--plate", type=Path, action="append", default=[], help="Ordered text-free sRGB PNG")
    a.add_argument("--place-plate", action="store_true", help="Link the first PNG in adjacent outputs")
    args = a.parse_args(argv)
    data = example() if args.example else json.loads(read(args.brief).decode("utf-8-sig"))
    require(isinstance(data,dict), "Expected a composition brief")
    require(bool(args.regular)==bool(args.bold) and (not args.bold or data.get("family")),
            "Provide a matching family, regular and bold together")
    require(args.bold or data.get("family","Microsoft YaHei")=="Microsoft YaHei",
            "Provide local font files for a custom family")
    result = plan(data, Fonts(args.regular,args.bold), args.plate, args.collection)
    if args.place_plate:
        from layout_background import attach
        attach(result, args.plate[0] if args.plate else None, args.pen, args.preview)
    outputs = {}
    raw = json.dumps(result,ensure_ascii=False,indent=2)
    if args.out:
        require(args.out.suffix.lower()==".json","Use a JSON report")
        outputs[args.out] = raw+"\n"
    if args.preview:
        require(args.preview.suffix.lower()==".html","Use an HTML preview")
        outputs[args.preview] = preview(result)
    if args.pen and result["options"]:
        require(args.pen.suffix.lower()==".pen","Use a .pen document")
        outputs[args.pen] = json.dumps(pen(result,args.choice-1),ensure_ascii=False,indent=2)+"\n"
    save(outputs)
    print(raw if not args.out else json.dumps(dict(status=result["status"], options=len(result["options"]))))
    return 0 if result["options"] else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError,OSError) as exc:
        print(str(exc),file=sys.stderr)
        sys.exit(2)
