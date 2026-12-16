"""Artistic overlap candidate for outpainting (not the strict factual compositor).

Use the model's *unrestored* full frame at the original boundary. Blend
low-frequency color and high-frequency texture independently within a finite
overlap INSIDE the original rectangle. The original core and distant generated
exterior are byte-identical. No artificial extrapolation of a single edge row.
"""
import numpy as np
from PIL import Image,ImageFilter

def _smooth(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)

def blend_overlap(original,generated,rect,band=None):
    if original.mode!="RGB" or generated.mode!="RGB":raise ValueError("OVERLAP_RGB")
    x,y,w,h=rect;W,H=generated.size
    if original.size!=(w,h) or not (0<=x<x+w<=W and 0<=y<y+h<=H):raise ValueError("OVERLAP_RECT")
    edges=(x>0,y>0,x+w<W,y+h<H)
    if not any(edges):return original.copy(),(x,y,w,h),0
    # Size relative to the actual original, not the portrait height.
    limit=min(w//3 if edges[0] or edges[2] else w,h//3 if edges[1] or edges[3] else h)
    width=min(limit,band if band is not None else max(24,round(min(w,h)*.23)))
    if width<4:raise ValueError("OVERLAP_TOO_SMALL")
    xx,yy=np.meshgrid(np.arange(w),np.arange(h))
    distances=[a for flag,a in zip(edges,(xx,yy,w-1-xx,h-1-yy)) if flag]
    dist=np.minimum.reduce(distances).astype(np.float32)
    low=_smooth(dist/width)[...,None]
    high=_smooth((dist-width*.22)/(width*.78))[...,None]
    raw_crop=generated.crop((x,y,x+w,y+h))
    a=np.asarray(original,dtype=np.float32);b=np.asarray(raw_crop,dtype=np.float32)
    sigma=max(2,width/8)
    la=np.asarray(original.filter(ImageFilter.GaussianBlur(sigma)),dtype=np.float32)
    lb=np.asarray(raw_crop.filter(ImageFilter.GaussianBlur(sigma)),dtype=np.float32)
    mixed=b+low*(la-lb)+high*((a-la)-(b-lb))
    mixed=np.clip(np.rint(mixed),0,255).astype(np.uint8)
    mixed[dist>=width]=a[dist>=width].astype(np.uint8)
    mixed[dist==0]=b[dist==0].astype(np.uint8)
    out=generated.copy();out.paste(Image.fromarray(mixed),(x,y))
    left=width if edges[0] else 0;top=width if edges[1] else 0
    right=width if edges[2] else 0;bottom=width if edges[3] else 0
    core=(x+left,y+top,w-left-right,h-top-bottom)
    cx,cy,cw,ch=core
    if out.crop((cx,cy,cx+cw,cy+ch)).tobytes()!=original.crop((left,top,w-right,h-bottom)).tobytes():
        raise ValueError("OVERLAP_CORE_CHANGED")
    return out,core,width

def stripe_metric(frame,rect,radius=64):
    """Report regional gradients, not just the single original seam.
    Diagnostic only; texture and subject motion can affect these values.
    """
    x,y,w,h=rect;W,H=frame.size
    im=np.asarray(frame,dtype=np.float32)
    rows=[]
    for edge,lo,hi,axis in [(y,x,x+w,0),(y+h,x,x+w,0),(x,y,y+h,1),(x+w,y,y+h,1)]:
        a=im if axis==0 else im.transpose(1,0,2)
        if not 0<edge<a.shape[0]:continue
        s=a[max(0,edge-radius):min(a.shape[0],edge+radius),lo:hi,:]
        gradients=np.abs(np.diff(s,axis=0)).mean(axis=(1,2))
        if gradients.size:
            rows.append({"axis":axis,"edge":edge,"p95":round(float(np.percentile(gradients,95)),3),"max":round(float(gradients.max()),3),"mean":round(float(gradients.mean()),3)})
    return rows
