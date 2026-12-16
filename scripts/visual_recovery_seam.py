"""Exterior-only, temporally consistent boundary harmonization.
No original pixels modified, no rerender by AI. Works for any aspect ratio.
A smooth residual taper removes the abrupt color/texture discontinuity while
retaining generated detail away from the original rectangle.
"""
from PIL import Image,ImageChops,ImageStat

def _top(im,x,y,w,band):
    if y<=0:return
    n=min(y,band)
    edge=im.crop((x,y,x+w,y+1)).tobytes()
    near=im.crop((x,y-1,x+w,y)).tobytes()
    residual=[a-b for a,b in zip(edge,near)]
    for d in range(n):
        t=d/max(1,n-1);weight=1-t*t*(3-2*t)
        row=im.crop((x,y-1-d,x+w,y-d)).tobytes()
        corrected=bytes(max(0,min(255,round(v+weight*r))) for v,r in zip(row,residual))
        im.paste(Image.frombytes("RGB",(w,1),corrected),(x,y-1-d))

def harmonize(frame,rect,band=None):
    if frame.mode!="RGB":raise ValueError("SEAM_RGB_REQUIRED")
    x,y,w,h=rect;W,H=frame.size
    if not(0<=x<x+w<=W and 0<=y<y+h<=H):raise ValueError("SEAM_RECT")
    band=band if band is not None else max(12,min(48,round(min(W,H)/18)))
    if type(band) is not int or not 2<=band<=96:raise ValueError("SEAM_BAND")
    out=frame.copy()
    if y:_top(out,x,y,w,band)
    if y+h<H:
        out=out.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        _top(out,x,H-y-h,w,band)
        out=out.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    if x:
        out=out.transpose(Image.Transpose.TRANSPOSE)
        _top(out,y,x,h,band)
        out=out.transpose(Image.Transpose.TRANSPOSE)
    if x+w<W:
        out=out.transpose(Image.Transpose.TRANSPOSE).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        _top(out,y,W-x-w,h,band)
        out=out.transpose(Image.Transpose.FLIP_TOP_BOTTOM).transpose(Image.Transpose.TRANSPOSE)
    if out.crop((x,y,x+w,y+h)).tobytes()!=frame.crop((x,y,x+w,y+h)).tobytes():
        raise ValueError("SEAM_PROTECTED_PIXELS_CHANGED")
    return out

def boundary_scores(im,rect):
    x,y,w,h=rect;W,H=im.size
    pairs=[]
    if y:pairs.append(((x,y-1,x+w,y),(x,y,x+w,y+1)))
    if y+h<H:pairs.append(((x,y+h-1,x+w,y+h),(x,y+h,x+w,y+h+1)))
    if x:pairs.append(((x-1,y,x,y+h),(x,y,x+1,y+h)))
    if x+w<W:pairs.append(((x+w-1,y,x+w,y+h),(x+w,y,x+w+1,y+h)))
    return [sum(ImageStat.Stat(ImageChops.difference(im.crop(a),im.crop(b))).mean)/3 for a,b in pairs]
