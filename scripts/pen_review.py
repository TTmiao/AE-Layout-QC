"""Read-only local comparison of two archived canvas renders, not the live AE project."""

import base64
from collections import Counter
import hashlib
from html import escape
from io import BytesIO
from string import Template

from PIL import Image


def _frame(path):
    # Flatten animated inputs and drop all ancillary chunks (including local metadata).
    with Image.open(path, formats=["PNG"]) as source:
        frame = source.convert("RGBA")
    frame.info.clear()
    return frame


def _image(frame, key, label):
    png = BytesIO()
    frame.save(png, format="PNG", compress_level=2)
    payload = base64.b64encode(png.getbuffer()).decode("ascii")
    return (
        f'<img id="{key}" alt="{label}" width="{frame.width}" height="{frame.height}" '
        f'src="data:image/png;base64,{payload}" draggable="false">'
    )


def _row(row):
    kind = row["kind"]
    color = {"新增": "add", "移除": "remove"}.get(kind, "edit")
    return (
        f'<li><span class="tag {color}">{escape(kind)}</span>'
        f'<div><b>{escape(row["name"] or row["id"])}</b> <code>{escape(row["id"])}</code>'
        f'<p>{escape(row["fields"])}</p></div></li>'
    )


def _scope(details):
    coverage = details.get("coverage") or {}
    lines = []
    for key, title in (("checked", "已收录"), ("missing", "未覆盖"),
                       ("unreadable", "采集异常"), ("manual", "人工复核")):
        if coverage.get(key):
            style = ' class="alert"' if key in ("missing", "unreadable") else ""
            lines.append(f'<p{style}><b>{title}</b><span>{escape(coverage[key])}</span></p>')
    return '<div class="coverage">' + "".join(lines) + '</div>' if lines else ""


def render_review(before, after, rows, details):
    """Return standalone HTML. No project paths, external dependencies or write actions."""
    rows = list(rows)
    first = _frame(before) if before is not None else None
    last = _frame(after)
    same_size = first is not None and first.size == last.size
    labels = {
        k: escape(str(details.get(k) or ""))
        for k in ("revision", "baseline", "branch", "title", "author", "date", "status", "note", "checks")
    }
    labels["title"] = labels["title"] or "版面修改审核"
    labels["author"] = labels["author"] or "来源未记录"
    labels["status"] = labels["status"] or "状态未记录"
    labels["checks"] = labels["checks"] or "未提供核验结果"
    context = details.get("context") or {}
    labels["ledger"] = escape("生成对照时　当前 {} · 确认 {} · 待审 {}".format(
        context.get("current") or "无", context.get("confirmed") or "无", context.get("pending", 0)))
    labels["coverage"] = _scope(details)
    labels["empty_text"] = ("已比较的属性中没有记录到图层改动。请核对未覆盖项。"
                            if any(details.get("coverage", {}).get(k) for k in ("missing", "unreadable"))
                            else "已比较的属性中没有记录到图层改动。")
    labels["instruction"] = ("请在 AE 面板的「版本与审核」中提交审核决定"
                             if details.get("canReview") else "仅供查阅 · 以 AE 面板中最新审核状态为准")
    if same_size:
        # Match the Pen ↔ AE checker, including its treatment of alpha.
        from pen_pixel_compare import metrics

        result = metrics(first, last)
        amount = f'{result["percent"]:.2f}%'
        if result["pixels"] and amount == "0.00%":
            amount = "&lt;0.01%"
        message = (
            f'画面差异 <strong>{amount}</strong> · {result["pixels"]:,} 个像素'
            f'。黑、白底任一通道差值超过 {result["threshold"]}/255 时计入。'
        )
    elif first is not None:
        message = "画布尺寸不同，可分别查看原图。已停用分割对照和像素统计。"
    else:
        message = "本次仅有选中版本的画面，未计算版本间差异。"
    counts = Counter(row["kind"] for row in rows)
    options = "".join(
        f'<option value="{escape(kind)}">{escape(kind)} · {n}</option>' for kind, n in counts.items()
    )
    script_hash = base64.b64encode(hashlib.sha256(SCRIPT.encode("utf-8")).digest()).decode("ascii")
    # A single substitution pass prevents supplied labels from becoming placeholders.
    if labels["note"]:
        labels["note"] = f'<p class="note">{labels["note"]}</p>'
    return PAGE.substitute(
        **labels,
        w=last.width,
        h=last.height,
        left=_image(first, "left", "基准版快照") if first is not None else "",
        right=_image(last, "right", "选中版快照"),
        left_hidden="" if first is not None else "hidden",
        split_hidden="" if same_size else "hidden",
        mode="split" if same_size else "after",
        message=message,
        count=len(rows),
        changes="".join(map(_row, rows)),
        options=options,
        empty='hidden' if rows else '',
        filters='' if rows else 'hidden',
        script=SCRIPT,
        script_hash=script_hash,
    )


PAGE = Template("""<!doctype html>
<html lang="zh-Hans">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'sha256-$script_hash'; base-uri 'none'; form-action 'none'">
<title>$revision · $title · AE Layout QC</title>
<style>
:root{color-scheme:dark;--page:#11151a;--panel:#191f25;--edge:#333c44;--dim:#adbcc4;--ink:#edf4f6;--mint:#8ce5ce;--warm:#ffb28d}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:auto;max-width:1840px;padding:clamp(14px,3vw,44px);background:var(--page);color:var(--ink);
 font:14px/1.6 system-ui,"Microsoft YaHei",sans-serif;overflow-wrap:anywhere}
header,.heading,.bar,.group,.track,.filters,h2,footer{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header,.heading,.bar,h2,footer{justify-content:space-between}
header,footer{font-size:13px;color:var(--dim)}
header{border-bottom:1px solid var(--edge);padding-bottom:15px}
header b{letter-spacing:.06em;color:var(--ink)}
header b:before{content:"";display:inline-block;width:14px;height:14px;border-radius:3px;
 border:2px solid var(--mint);box-shadow:4px 4px 0 -1px var(--page),5px 5px var(--mint);
 margin-right:13px;vertical-align:-2px}
.heading{padding:20px 0}
h1,h2,p,ul{margin:0}
h1{font-size:clamp(21px,2.2vw,32px);font-weight:600;line-height:1.35;letter-spacing:-.025em}
h1 code{font-size:.95em;color:var(--mint);margin-right:12px}
small,code{font:13px/1.6 Consolas,monospace;color:var(--dim)}
.sub{margin-top:6px;color:var(--dim);font-size:13px}
.status{color:var(--mint);border:1px solid #42655f;border-radius:20px;padding:4px 14px}
main{display:grid;grid-template-columns:minmax(0,1fr) minmax(324px,30%);align-items:start;gap:20px}
.viewer,aside{min-width:0;background:var(--panel);border-radius:10px;border:1px solid var(--edge);overflow:hidden}
.bar,.track{padding:12px 16px}
.group{gap:5px}
button,select,input{font:inherit;font-size:13px;border-radius:5px;color:var(--ink);accent-color:var(--mint)}
button,input[type=search],select{background:var(--page);border:1px solid var(--edge);padding:7px 11px}
button,select,input[type=range]{cursor:pointer}
button:hover,button[aria-pressed=true]{color:var(--mint);background:#20312f;border-color:#72beaf}
:focus-visible{outline:2px solid var(--mint);outline-offset:2px}
#scroller{max-height:62vh;overflow:auto;background:#0c1015}
#stage{margin:auto;position:relative;line-height:0;user-select:none;
 background:repeating-conic-gradient(#1c242c 0% 25%,#242e37 0% 50%) 0 0/20px 20px;
 width:min(100%,calc(61vh * var(--w) / var(--h)));aspect-ratio:var(--w) / var(--h)}
#stage.native{width:calc(var(--w) * 1px)}
#stage img{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
#stage[data-mode=before] #right,#stage[data-mode=after] #left,#stage:not([data-mode=split]) #line{display:none}
#stage[data-mode=split]{cursor:ew-resize;touch-action:pan-y}
#stage.native[data-mode=split]{touch-action:auto}
#stage[data-mode=split] #left{clip-path:inset(0 calc(100% - var(--x)) 0 0)}
#stage[data-mode=split] #right{clip-path:inset(0 0 0 var(--x))}
#line{position:absolute;top:0;bottom:0;left:var(--x);width:2px;background:white;box-shadow:0 0 5px #000;pointer-events:none}
.track{flex-wrap:nowrap;font-size:13px;border-bottom:1px solid var(--edge)}
.track input{min-width:0;flex:1}
.readout,.checks{padding:13px 16px;font-size:13px;color:var(--dim)}
.readout strong{color:var(--warm);font:600 15px Consolas,monospace}
.checks{border-top:1px solid var(--edge);white-space:pre-wrap}
.checks b{color:var(--ink);margin-right:10px}
.coverage{padding:3px 16px 14px;color:var(--dim);font-size:13px}
.coverage p{display:grid;grid-template-columns:4.6em minmax(0,1fr);gap:7px;padding:6px 0;white-space:pre-wrap}
.coverage b{color:var(--mint);font-weight:550}
.coverage .alert,.coverage .alert b{color:var(--warm)}
h2{font-size:16px;padding:16px 16px 12px;font-weight:550}
.note{white-space:pre-wrap;border-left:2px solid var(--mint);padding:4px 12px;margin:0 16px 12px;color:var(--dim)}
.filters{padding:0 16px 15px;gap:7px}
.filters input,.filters select{min-width:0;max-width:100%}
.filters input{flex:1 1 130px}
ul{list-style:none;padding:0;max-height:57vh;overflow:auto;scrollbar-gutter:stable}
li{display:grid;grid-template-columns:auto minmax(0,1fr);gap:12px;align-items:start;padding:14px 16px;border-top:1px solid var(--edge)}
li p{margin-top:4px;color:var(--dim);font-size:13px;white-space:pre-wrap}
li code{font-size:12px;margin-left:4px}
.tag{font-size:12px;padding:2px 6px;border-radius:4px;max-width:90px}
.add{background:#233e37;color:var(--mint)}.remove{background:#422e27;color:var(--warm)}.edit{background:#253849;color:#acd8ff}
#empty{padding:12px 16px 20px;color:var(--dim)}
footer{margin-top:18px;border-top:1px solid var(--edge);padding-top:14px}
footer b{font-weight:500;color:var(--ink)}
@media(max-width:970px){main{grid-template-columns:100%}ul{max-height:none}.heading{padding:16px 0}}
@media(max-width:530px){.bar,.track{padding:10px}.group{gap:4px}button{padding:7px}.track{gap:5px}.track span{max-width:35%}}
</style>
</head>
<body>
<header><b>AE LAYOUT QC &nbsp; / &nbsp; 版本与审核</b><span>$ledger</span></header>
<div class="heading"><div><h1><code>$revision</code>$title</h1>
<p class="sub">方案　$branch　 /　 $author　 /　 $date</p></div><span class="status">$status</span></div>
<main>
<section class="viewer" aria-label="历史画面对照">
<div class="bar">
<div class="group" role="group" aria-label="查看模式">
<button data-view="before" $left_hidden>基准 $baseline</button>
<button data-view="split" $split_hidden>分割对照</button>
<button data-view="after">选中 $revision</button>
</div>
<div class="group"><code id="size">$w × $h px</code><button id="zoom" aria-pressed="false" title="按原始像素显示">1∶1</button></div>
</div>
<div id="scroller" tabindex="0" aria-label="快照，可在原尺寸下滚动">
<div id="stage" data-mode="$mode" style="--w:$w;--h:$h;--x:50%">$left$right<div id="line"></div></div>
</div>
<div class="track" id="track" $split_hidden><span>基准 $baseline</span>
<input type="range" min="0" max="100" value="50" step="0.1" aria-label="移动分割线" id="slider"><span>选中 $revision</span></div>
<p class="readout">$message</p>
<p class="checks"><b>核验记录</b>$checks</p>
$coverage
</section>
<aside>
<h2>图层改动 <small id="count" aria-live="polite">$count 项</small></h2>
$note
<div class="filters" $filters>
<input id="search" type="search" placeholder="搜索图层、ID 或属性" aria-label="搜索图层、ID 或属性">
<select id="kind" aria-label="筛选改动类型"><option value="">全部类型</option>$options</select>
</div>
<ul id="rows">$changes</ul>
<p id="empty" $empty>$empty_text</p>
</aside>
</main>
<footer><span>同步静帧仅供参考。即使像素完全相同，关键帧和效果仍可能有改动。</span>
<b>$instruction</b></footer>
<script>$script</script>
</body>
</html>
""")


SCRIPT = """'use strict';
const byId = id => document.getElementById(id);
const stage = byId('stage'), zoom = byId('zoom'), slider = byId('slider');
const views = document.querySelectorAll('[data-view]');
function setMode(mode) {
  stage.dataset.mode = mode;
  for (const button of views) button.setAttribute('aria-pressed', button.dataset.view === mode);
  byId('track').hidden = mode !== 'split';
  const img = byId(mode === 'before' ? 'left' : 'right');
  const width = img.getAttribute('width'), height = img.getAttribute('height');
  stage.style.setProperty('--w', width);
  stage.style.setProperty('--h', height);
  byId('size').textContent = width + ' × ' + height + ' px';
}
for (const button of views) button.onclick = () => setMode(button.dataset.view);
setMode(stage.dataset.mode);
zoom.onclick = () => zoom.setAttribute('aria-pressed', stage.classList.toggle('native'));
slider.oninput = () => stage.style.setProperty('--x', slider.value + '%');
function drag(e) {
  const rect = stage.getBoundingClientRect();
  slider.value = 100 * (e.clientX - rect.left) / rect.width;
  slider.oninput();
}
stage.onpointerdown = e => {
  if (stage.dataset.mode !== 'split' || e.button !== 0) return;
  if (stage.classList.contains('native') && e.pointerType === 'touch') return;
  stage.setPointerCapture(e.pointerId);
  drag(e);
};
stage.onpointermove = e => { if (stage.hasPointerCapture(e.pointerId)) drag(e); };
const items = byId('rows'), search = byId('search'), kind = byId('kind');
function filter() {
  const query = search.value.trim().toLowerCase();
  let shown = 0;
  for (const item of items.children) {
    item.hidden = (kind.value && item.firstElementChild.textContent !== kind.value)
                  || !item.textContent.toLowerCase().includes(query);
    if (!item.hidden) ++shown;
  }
  items.scrollTop = 0;
  byId('empty').hidden = shown > 0;
  byId('empty').textContent = '没有匹配的改动，请调整筛选条件。';
  byId('count').textContent = shown + ' / ' + items.children.length + ' 项';
}
search.oninput = kind.onchange = filter;"""
