"""Generative seam repair: erase old boundary BEFORE inference, protect only deep core.
Private illustrative candidate; never a full original-pixel preservation claim.
"""
from PIL import Image

def seam_geometry(size, rect, margin=80, feather=24):
    W,H=size;x,y,w,h=rect
    if not (0<=x<x+w<=W and 0<=y<y+h<=H) or margin<8 or feather<8:
        raise ValueError("invalid seam geometry")
    left=margin if x else 0;right=margin if x+w<W else 0
    top=margin if y else 0;bottom=margin if y+h<H else 0
    # Keep a meaningful original core even for very narrow sources.
    if left+right: left,right=[min(v,max(0,(w-2*feather-32)//(int(bool(left))+int(bool(right))))) for v in (left,right)]
    if top+bottom: top,bottom=[min(v,max(0,(h-2*feather-32)//(int(bool(top))+int(bool(bottom))))) for v in (top,bottom)]
    if (x and left<8) or (x+w<W and right<8) or (y and top<8) or (y+h<H and bottom<8):
        raise ValueError("insufficient original core")
    known=(x+left,y+top,x+w-right,y+h-bottom)
    core=(known[0]+(feather if left else 0),known[1]+(feather if top else 0),known[2]-(feather if right else 0),known[3]-(feather if bottom else 0))
    if core[2]-core[0]<1 or core[3]-core[1]<1:raise ValueError("empty protected core")
    return known,core

def seam_condition(original,size,rect,margin=80,feather=24):
    known,core=seam_geometry(size,rect,margin,feather)
    x,y,w,h=rect
    if original.size!=(w,h):raise ValueError("source geometry mismatch")
    canvas=Image.new("RGB",size);mask=Image.new("L",size,255)
    canvas.paste(original.crop((known[0]-x,known[1]-y,known[2]-x,known[3]-y)),known[:2])
    mask.paste(0,known)
    return canvas,mask,known,core

def seam_compose(raw,original,rect,margin=80,feather=24):
    size=raw.size;x,y,w,h=rect
    known,core=seam_geometry(size,rect,margin,feather)
    l,t,r,b=known
    weights=bytearray()
    for j in range(t,b):
        for i in range(l,r):
            d=min(i-l if l>x else feather,r-1-i if r<x+w else feather,j-t if t>y else feather,b-1-j if b<y+h else feather)
            u=max(0,min(1,d/feather));weights.append(round(255*u*u*(3-2*u)))
    alpha=Image.frombytes("L",(r-l,b-t),bytes(weights))
    out=raw.convert("RGB").copy()
    out.paste(original.crop((l-x,t-y,r-x,b-y)),(l,t),alpha)
    expected=original.crop((core[0]-x,core[1]-y,core[2]-x,core[3]-y))
    if out.crop(core).tobytes()!=expected.tobytes():raise ValueError("protected core changed")
    return out,known,core
