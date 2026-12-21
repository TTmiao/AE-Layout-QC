"""Rank text placements against explicitly supplied stills. No claims of object identity."""
import hashlib
import math
import re

import numpy as np
from PIL import Image

from check_contrast import luminance, read_png
from layout_knowledge import local_path


def channel_tables():
    tables=[]
    for i in range(3):
        rgb=np.zeros((256,3),dtype=np.uint8)
        rgb[:,i]=np.arange(256,dtype=np.uint8)
        tables.append(luminance(rgb))
    return tables


TABLES=channel_tables()


def intersects(a, b):
    return max(a[0],b[0]) < min(a[2],b[2]) and max(a[1],b[1]) < min(a[3],b[3])


def propose(image):
    """Bound a dominant connected region of color change relative to the outer border."""
    h,w = image.shape[:2]
    small = np.asarray(Image.fromarray(image).resize((64,36),Image.Resampling.BOX),dtype=np.float32)
    border = np.concatenate((small[0],small[-1],small[:,0],small[:,-1]))
    dist = np.linalg.norm(small-np.median(border,axis=0),axis=2)
    mask = dist > max(25., float(np.median(dist))*1.8)
    if not mask.any() or mask.mean()>.55:
        return None
    groups = []
    for y,x in zip(*np.nonzero(mask)):
        if not mask[y,x]:
            continue
        stack, points = [(int(x),int(y))], []
        while stack:
            u,v=stack.pop()
            if not (0<=u<64 and 0<=v<36 and mask[v,u]):
                continue
            mask[v,u]=False
            points.append((u,v))
            stack.extend([(u+1,v),(u-1,v),(u,v-1),(u,v+1)])
        if len(points)>=25:
            groups.append((sum(float(dist[v,u]) for u,v in points),points))
    if not groups:
        return None
    xs,ys=zip(*max(groups,key=lambda g:g[0])[1])
    bounds=[max(0,int((min(xs)-1)*w/64)), max(0,int((min(ys)-1)*h/36)),
            min(w,math.ceil((max(xs)+2)*w/64)), min(h,math.ceil((max(ys)+2)*h/36))]
    if (bounds[2]-bounds[0])*(bounds[3]-bounds[1])>w*h*.75:
        return None
    return bounds


def measure(crop, color, threshold, previous):
    # Downsample only the temporal reference. Spatial checks see every pixel.
    old=Image.fromarray(crop).resize((32,16),Image.Resampling.BOX)
    tiny=luminance(np.asarray(old))
    change=float(np.abs(tiny-previous).mean()) if previous is not None else 0.
    fg=float(luminance([int(color[i:i+2],16) for i in (1,3,5)]))
    light=TABLES[0][crop[:,:,0]]
    light+=TABLES[1][crop[:,:,1]]
    light+=TABLES[2][crop[:,:,2]]
    ratio=np.maximum(light,fg)
    ratio+=.05
    ratio/=np.minimum(light,fg)+.05
    below_count=int(np.count_nonzero(ratio<threshold))
    below=below_count/ratio.size
    p05=float(np.percentile(ratio,5,overwrite_input=True))
    del ratio
    low,high=np.percentile(light,(5,95))
    # Ignore slight compression noise. This is a local texture heuristic.
    dx,dy=np.abs(np.diff(light,axis=1)),np.abs(np.diff(light,axis=0))
    edges=float(np.count_nonzero(dx>.08)+np.count_nonzero(dy>.08))/max(1,dx.size+dy.size)
    span=float(high-low)
    tags=[]
    if below>0:
        tags.append("contrast")
    if edges>=.065 or span>=.45 or change>=.22:
        tags.append("background")
    penalty=below*10 + 3*min(edges*5,1) + span + change*2
    return dict(contrastP05=round(p05,3), below=below, belowCount=below_count, pixels=light.size,
                edges=round(edges,5), spread=round(span,5), change=round(change,5),
                penalty=round(penalty,5),advice=tags),tiny


def digest(image):
    return hashlib.sha256(np.ascontiguousarray(image)).hexdigest()


def fingerprint(file, image):
    with file.open("rb") as stream:
        header=stream.read(25)
        if len(header)!=25 or header[24] not in (8,16):
            raise ValueError("Unreadable plate")
        result=dict(rgbSha256=digest(image),sourceBits=header[24],analysisBits=8)
        if header[24]==16:
            # Reduced RGB cannot distinguish changes confined to the low bytes.
            h=hashlib.sha256(header)
            for chunk in iter(lambda: stream.read(1024*1024), b""):
                h.update(chunk)
            result["sourceSha256"]=h.hexdigest()
    return result


def rank(result, doc, plates, check_box):
    size=result["size"]
    known=doc.get("protect",[])
    infer=doc.get("avoidInferred",False)
    limit=doc.get("minContrast",4.5)
    if not isinstance(known,list) or len(known)>100:
        raise ValueError("Specify up to 100 protected boxes")
    if type(infer) is not bool or (infer and not plates):
        raise ValueError("avoidInferred requires a boolean and source plates")
    if type(limit) not in (int,float) or not 1<=limit<=21:
        raise ValueError("Check minContrast")
    if len(plates)>24 or plates and size[0]*size[1]>24_000_000:
        raise ValueError("Choose up to 24 stills of up to 24 megapixels each")
    result["protect"]=[check_box(p,size) for p in known]
    result["proposals"]=[]
    result["sampling"]=dict(count=len(plates),threshold=limit,exampleThreshold="minContrast" not in doc,
                            frames=[], noProposal=[],
                            area="text rectangles",subjectMode="border color heuristic" if plates else "manual")
    if plates:
        result["unverified"].append("Check individual glyphs, object identity, occlusion and unsampled times")
    else:
        result["unverified"].append("No text-free plates supplied. Contrast and texture were not measured.")
        if "minContrast" in doc:
            result["advice"].append("contrast")
    history={}
    for i,file in enumerate(plates,1):
        file=local_path(file)
        image=read_png(file.parent.resolve(),file.name,size,allow_16=True)
        mark=fingerprint(file,image)
        result["sampling"]["frames"].append(dict(plate=i,size=size,**mark))
        if mark["sourceBits"]==16:
            result["unverified"].append(f"Plate {i} analyzed at 8-bit RGB. Check the high-bit-depth master separately.")
        region=propose(image)
        if region:
            result["proposals"].append(dict(plate=i,box=region))
            if infer and region not in result["protect"]:
                result["protect"].append(region)
        else:
            result["sampling"]["noProposal"].append(i)
            if infer:
                result["unverified"].append(f"Plate {i} has no proposed region. Check manually.")
        for opt in result["options"]:
            risk=opt.setdefault("risk",dict(worst=None,samples=[],advice=[]))
            for row in opt["items"]:
                key=(opt["anchor"],row["id"])
                x,y,r,b=row["box"]
                view=image[math.floor(y):math.ceil(b), math.floor(x):math.ceil(r)]
                if view.size==0 or view.shape[0]*view.shape[1]>5_000_000:
                    raise ValueError("Invalid or excessive sample area")
                sample,history[key]=measure(view,row["color"],limit,history.get(key))
                sample.update(plate=i,id=row["id"])
                risk["samples"].append(sample)
                risk["advice"]=list(dict.fromkeys(risk["advice"]+sample["advice"]))
                if risk["worst"] is None or sample["penalty"]>risk["worst"]["penalty"]:
                    risk["worst"]=sample
    kept=[]
    for opt in result["options"]:
        hits=[row["id"] for row in opt["items"] if any(intersects(row["box"],a) for a in result["protect"])]
        if hits:
            result["rejected"].append(dict(anchor=opt["anchor"],reason="subject",items=hits))
            continue
        if plates:
            opt["score"]=round(opt["score"]+opt["risk"]["worst"]["penalty"],5)
        kept.append(opt)
    result["options"]=kept
    if infer and not result["proposals"]:
        result["unverified"].append("No reliable subject extent. Supply protect manually.")
    if not kept and result["protect"]:
        result["advice"].append("subject")


def attach(result, file, pen, preview):
    """Opt in to one adjacent, relative local image. Never copy source footage."""
    if not file or (not pen and not preview):
        raise ValueError("Choose a plate and either a Pen file or a preview")
    file=local_path(file)
    if (not re.fullmatch(r"[\w .-]+\.png",file.name,flags=re.I) or file.name.startswith(".")
            or file.name != file.name.strip()):
        raise ValueError("Choose an ordinary PNG filename")
    for path in (pen,preview):
        if path and local_path(path).parent.resolve()!=file.parent.resolve():
            raise ValueError("Keep the first plate next to the preview and Pen file")
    if "LayoutPlate" in [result["board"],*result["reading"]]:
        raise ValueError("LayoutPlate is reserved for the background")
    frames=result.get("sampling",{}).get("frames")
    mark=fingerprint(file,read_png(file.parent.resolve(),file.name,result["size"],allow_16=True))
    if not frames or any(frames[0].get(k)!=v for k,v in mark.items()):
        raise ValueError("The first plate has changed. Analyze the current source again.")
    result["plate"]=file.name
