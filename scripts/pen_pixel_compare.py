"""Offline wipe, change density and pixel coordinates for a Pen / AE frame pair."""

import base64
import html
import json
import math

import numpy as np
from pen_bridge import require, write_new
from pen_sync import safe
from PIL import Image

LIMIT = 20


def _premultiplied(frame, box):
    strip = frame.crop(box)
    if strip.mode != "RGBA":
        strip = strip.convert("RGBA")
    # Pillow RGBa keeps alpha and rounds each channel as (value * alpha + 127) // 255.
    return np.asarray(strip.convert("RGBa"))


def metrics(first, second):
    """Evaluate every pixel on black and white. Invisible RGB is not a difference."""
    require(first.size == second.size, "Different comparison dimensions")
    w, h = first.size
    cols, rows = min(w, 16), min(h, 10)
    xs, ys = [k * w // cols for k in range(cols + 1)], [k * h // rows for k in range(rows + 1)]
    # Bound the scratch space by pixels rather than using 96 full-width rows at 4K.
    stride = max(1, min(96, 32768 // w))
    tiles = []
    count = error = peak = 0
    for j in range(rows):
        local = np.zeros(cols, dtype=np.int64)
        for top in range(ys[j], ys[j + 1], stride):
            box = (0, top, w, min(top + stride, ys[j + 1]))
            a, b = _premultiplied(first, box), _premultiplied(second, box)
            if np.array_equal(a, b):
                continue
            # On white, add (255 - alpha) to each black-background channel.
            # Subtract as signed values; accumulate full-frame totals as 64-bit.
            offset = np.subtract(b[:, :, 3], a[:, :, 3], dtype=np.int16)
            for channel in range(3):
                diff = np.subtract(a[:, :, channel], b[:, :, channel], dtype=np.int16)
                absolute = np.maximum(abs(diff), abs(diff + offset))
                error += int(absolute.sum(dtype=np.int64))
                if channel == 0:
                    strongest = absolute
                else:
                    np.maximum(strongest, absolute, out=strongest)
            peak = max(peak, int(strongest.max()))
            mask = strongest > LIMIT
            local += np.add.reduceat(mask.sum(axis=0, dtype=np.int64), xs[:-1])
        for k, amount in enumerate(local.tolist()):
            count += amount
            size = (xs[k + 1] - xs[k]) * (ys[j + 1] - ys[j])
            tiles.append(
                dict(
                    x=xs[k],
                    y=ys[j],
                    w=xs[k + 1] - xs[k],
                    h=ys[j + 1] - ys[j],
                    count=amount,
                    ratio=round(100 * amount / size, 3),
                )
            )
    return dict(
        width=w,
        height=h,
        threshold=LIMIT,
        pixels=count,
        percent=round(100 * count / w / h, 5),
        mae=round(error / (3 * w * h), 5),
        peak=peak,
        tiles=tiles,
    )


def review(pen, ae, output, scene, current=False, sample=None):
    """The Pen frame is always the saved sync snapshot, even for a live comparison."""
    output = safe(output)
    data = safe(output.with_suffix(".json"))
    require(not output.exists() and not data.exists(), "Comparison already exists")
    with Image.open(pen, formats=["PNG"]) as left, Image.open(ae, formats=["PNG"]) as right:
        require(left.size == (scene["width"], scene["height"]), "Unexpected preview size")
        result = metrics(left, right)
    seconds = (sample or {}).get("seconds", 3)
    require(type(seconds) in (int, float) and math.isfinite(seconds) and seconds >= 0, "Invalid frame time")
    shared = (sample or {}).get("shared", True)
    result.update(
        board=scene["board"],
        revision=scene["revision"],
        seconds=seconds,
        shared=shared,
        source="live" if current else "sync",
    )
    page = PAGE
    for key, value in (("PEN", pen), ("AE", ae)):
        page = page.replace("__" + key + "__", base64.b64encode(value.read_bytes()).decode("ascii"))
    # Pass only numbers to JS. Board labels cannot introduce scripts or markup.
    page = page.replace("__TILES__", json.dumps(result["tiles"], separators=(",", ":")))
    for key, value in dict(
        SECONDS=f"{seconds:.3f}",
        TIME=f"{seconds:.3f} 秒" + ("" if shared else "，各层没有共同停留帧，请分段验收"),
        REV=result["revision"],
        W=result["width"],
        H=result["height"],
        RATE=f"{result['percent']:.2f}",
        PEAK=result["peak"],
        MAE=f"{result['mae']:.2f}",
        LIMIT=LIMIT,
        MODE="当前工程 / Live" if current else "同步快照 / Sync",
        BOARD=result["board"],
    ).items():
        page = page.replace("__" + key + "__", html.escape(str(value)))
    write_new(data, json.dumps(result, ensure_ascii=False, indent=1))
    write_new(output, page)
    return result


PAGE = """<!doctype html>
<html lang="zh-Hans">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>__BOARD__ · Pen × AE · __REV__</title>
<style>
:root{color-scheme:dark;--line:#30363c;--ink:#e9eff1;--dim:#97a7af;--accent:#8ce5ce;--warm:#ff9762}
*{box-sizing:border-box}body{background:#11151a;color:var(--ink);font:14px/1.55 system-ui,'Microsoft YaHei',sans-serif;margin:0 auto;padding:30px clamp(15px,4vw,64px);max-width:min(2000px, max(820px, calc((100vh - 312px) * __W__ / __H__ + 2 * clamp(15px,4vw,64px))))}
header,nav,.track,footer,.head{display:flex;justify-content:space-between;gap:16px;align-items:center;flex-wrap:wrap}
header{padding-bottom:17px;border-bottom:1px solid var(--line)}code,small,.mono,output{font:12px/1.5 Consolas,monospace;letter-spacing:.05em;color:var(--dim)}
header b{font-size:14px;letter-spacing:.05em}header i{display:inline-block;width:16px;height:16px;border:2px solid var(--accent);border-radius:4px;margin-right:13px;vertical-align:-3px;box-shadow:4px 4px 0 -1px #11151a,5px 5px var(--accent)}
h1{color:var(--ink);font-size:clamp(20px,3vw,32px);font-weight:570;letter-spacing:-.035em;margin:0;overflow-wrap:anywhere}
.head{padding:22px 0}.head>div{max-width:100%}.stats{flex-wrap:wrap}section div{font-size:13px;color:var(--dim)}.stats{display:flex;gap:clamp(16px,4vw,50px)}.stats strong{display:block;color:var(--ink);font:23px/1.4 Consolas,monospace;letter-spacing:-.02em}
.stats div:first-child strong{color:var(--warm)}#view{position:relative;line-height:0;overflow:hidden;touch-action:pan-y}
#scroller{overflow:auto;max-height:max(450px,calc(100vh - 312px));overscroll-behavior:contain}
#view{aspect-ratio:__W__ / __H__;margin:auto}#view:not(.native){max-width:calc(max(450px,100vh - 315px) * __W__ / __H__)}#view.native{width:__W__px;touch-action:auto}#view img{display:block;width:100%;height:100%;background:#18222c;object-fit:contain;pointer-events:none}
#overlay,#line,#heat,#pick{position:absolute;inset:0}#view{--split:50%;cursor:ew-resize;user-select:none;background:#18222c}
#overlay{clip-path:inset(0 0 0 var(--split))}#line{left:var(--split);width:2px;background:white;box-shadow:0 0 4px #101820;pointer-events:none}
#heat{pointer-events:none}#heat i{position:absolute;box-shadow:0 0 0 .5px #0005 inset}#pick{outline:2px solid var(--warm);outline-offset:-2px;pointer-events:none}
aside{border:1px solid var(--line);border-radius:9px;overflow:hidden}nav,.track{background:#191f25;padding:12px 16px}.track{flex-wrap:nowrap}input{flex:1;min-width:0;accent-color:var(--accent)}
button{background:none;font:inherit;color:var(--dim);padding:7px 12px;border:1px solid var(--line);border-radius:5px;cursor:pointer}
button:hover,button[aria-pressed=true]{border-color:var(--accent);color:var(--accent);background:#20312f}button:focus-visible{outline:2px solid white}
nav label,b{font-weight:550}nav button{font-size:13px}#band{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}#band button b{margin-left:12px;color:var(--warm)}
h2{font-size:15px;margin:24px 0 0}p,footer{color:var(--dim);font-size:13px;margin:8px 0}footer{border-top:1px solid var(--line);margin-top:23px;padding-top:14px}
[hidden]{display:none} @media(max-width:560px){.head{padding:16px 0}.stats strong{font-size:19px}.track{gap:6px}nav{gap:7px}nav button{padding:6px}#xy{order:3;font-size:11px}.stats div{font-size:12px}.stats{gap:12px}code{letter-spacing:0}}
</style>
</head>
<body>
<header><b><i></i>AE LAYOUT QC &nbsp; / &nbsp; 对照检查</b><code>__REV__ &nbsp; · &nbsp; __MODE__ &nbsp; · &nbsp; __SECONDS__ s</code></header>
<section class="head"><div><h1>__BOARD__</h1><code>__W__ × __H__ px &nbsp; / &nbsp; PEN + AFTER EFFECTS</code></div>
<div class="stats">
<div><strong>__RATE__%</strong>差异像素 / Pixels</div>
<div><strong>__MAE__</strong>平均差 / MAE</div>
<div><strong>__PEAK__</strong>峰值 / Max</div>
</div></section>
<aside>
<nav><div><button data-x="100">Pen</button> <button data-x="50" aria-pressed="true">拖动对比 / Wipe</button> <button data-x="0">AE</button></div>
<output id="xy" aria-live="off">X — &nbsp; Y —</output><div><button id="zoom" aria-label="原尺寸 / Actual pixels" aria-pressed="false">1∶1</button> <button id="toggle" aria-pressed="false">差异分布 / Heatmap</button></div></nav>
<div id="scroller"><div id="view">
<img alt="Saved Pen artboard" src="data:image/png;base64,__PEN__">
<img id="overlay" alt="After Effects at __SECONDS__s" src="data:image/png;base64,__AE__">
<div id="heat" hidden></div><div id="pick" hidden></div><div id="line"></div></div></div>
<div class="track"><b>Pen</b><input type="range" min="0" max="100" step="0.1" value="50" aria-label="拖动比较分割线"><b>AE</b></div></aside>
<h2>优先复查区域 &nbsp; <small>HOTSPOTS</small></h2>
<div id="band"></div>
<p>点击坐标定位，选 1∶1 放大原图。橙色越深，区域内差异像素比例越高。按 <b>Esc</b> 清除定位。</p>
<p>Pen 取上次同步参考图，AE 取第 __TIME__。黑白背景上逐通道比较，任一差值超过 __LIMIT__ / 255 即计入。动态位移、字体渲染和材质近似都会产生差异，需结合画面判断。</p>
<footer>Last synced Pen snapshot vs AE at __SECONDS__s. Max channel delta &gt; __LIMIT__/255 on black or white. Motion and font rendering affect the result. Click a region to inspect. Use 1∶1 for actual pixels and Esc to clear.<code>OFFLINE · RGB + ALPHA</code></footer>
<script>
const by=id=>document.getElementById(id),stage=by('view'),slider=document.querySelector('input'),pick=by('pick'),band=by('band'),tiles=__TILES__,W=__W__,H=__H__;
const modes=document.querySelectorAll('button[data-x]');
function split(x){
 slider.value=x;stage.style.setProperty('--split',slider.value+'%');
 by('line').hidden=slider.value==0||slider.value==100;
 modes.forEach(b=>b.setAttribute('aria-pressed',Number(b.dataset.x)===Number(slider.value)));
}
slider.oninput=()=>split(slider.value);
modes.forEach(b=>b.onclick=()=>split(b.dataset.x));
function move(e,drag){
 const r=stage.getBoundingClientRect(),x=Math.max(0,Math.min(1,(e.clientX-r.left)/r.width)),y=Math.max(0,Math.min(1,(e.clientY-r.top)/r.height));
 by('xy').textContent='X '+Math.min(W-1,Math.floor(W*x))+'   Y '+Math.min(H-1,Math.floor(H*y));
 if(drag)split(x*100);
}
stage.onpointerdown=e=>{stage.setPointerCapture(e.pointerId);move(e,true)};
stage.onpointermove=e=>move(e,stage.hasPointerCapture(e.pointerId));
function place(div,t){
 Object.assign(div.style,{left:100*t.x/W+'%',top:100*t.y/H+'%',width:100*t.w/W+'%',height:100*t.h/H+'%'});
}
const hot=tiles.filter(t=>t.count).sort((a,b)=>b.ratio-a.ratio);
hot.forEach(t=>{
 const i=document.createElement('i');place(i,t);i.style.background='rgba(255,111,31,'+Math.min(.8,.08+Math.sqrt(t.ratio/100)*.85)+')';by('heat').appendChild(i)
});
by('toggle').onclick=()=>{by('heat').hidden=!by('heat').hidden;by('toggle').setAttribute('aria-pressed',!by('heat').hidden)};
const viewport=by('scroller');
function focusPoint(x,y,reveal){
 viewport.scrollLeft=stage.offsetWidth*x-viewport.clientWidth/2;
 viewport.scrollTop=stage.offsetHeight*y-viewport.clientHeight/2;
 if(reveal)viewport.scrollIntoView({block:'nearest'});
}
by('zoom').onclick=()=>{
 const x=pick.hidden ? Number(slider.value)/100 : (pick.offsetLeft+pick.offsetWidth/2)/stage.offsetWidth;
 const y=pick.hidden ? .5 : (pick.offsetTop+pick.offsetHeight/2)/stage.offsetHeight;
 by('zoom').setAttribute('aria-pressed',stage.classList.toggle('native'));focusPoint(x,y,false)
};
function clear(){pick.hidden=true;band.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',false))}
document.addEventListener('keydown',e=>{if(e.key==='Escape')clear()});
hot.slice(0,6).forEach(t=>{
 const b=document.createElement('button'),v=document.createElement('b');b.textContent=t.x+' , '+t.y;
 v.textContent=t.ratio.toFixed(1)+'%';b.appendChild(v);band.appendChild(b);
 b.onclick=()=>{const active=b.getAttribute('aria-pressed')==='true';clear();if(active)return;pick.hidden=false;b.setAttribute('aria-pressed',true);place(pick,t);split(100*(t.x+t.w/2)/W);focusPoint((t.x+t.w/2)/W,(t.y+t.h/2)/H,true)}
});
if(!hot.length)band.textContent='没有超出阈值的像素 · No pixels above threshold';
</script>
</body></html>"""
