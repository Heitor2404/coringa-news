"""CPU virtual-camera geometry on independently observed per-frame boxes.
No object identification, no synthetic pixels, no silent fallback to center crop.
Normalized output crop coordinates; original resolution and anchor visibility gates.
"""
import math

def plan_vertical(width,height,boxes,*,min_source_height=864,padding=.025,smoothing=.28):
    if type(width) is not int or type(height) is not int or width<1 or height<1:raise ValueError("dimensions")
    if not boxes or not 0<=padding<.2 or not 0<smoothing<=1:raise ValueError("invalid plan inputs")
    # Fixed largest exact-aspect window, integer and even for video encoding.
    scale=min(width//18,height//32)
    cw,ch=18*scale,32*scale
    if ch<min_source_height or not cw:return {"status":"NEEDS_ALTERNATIVE","reason":"SOURCE_RESOLUTION","crops":[]}
    rw,rh=cw/width,ch/height
    intervals=[]
    for frame in boxes:
        if not frame:return {"status":"NEEDS_ALTERNATIVE","reason":"MISSING_ANCHOR","crops":[]}
        for b in frame:
            if len(b)!=4 or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in b) or not (0<=b[0]<b[2]<=1 and 0<=b[1]<b[3]<=1):raise ValueError("invalid anchor")
        l=max(0,min(b[0] for b in frame)-padding);t=max(0,min(b[1] for b in frame)-padding)
        r=min(1,max(b[2] for b in frame)+padding);b=min(1,max(b[3] for b in frame)+padding)
        # integer even origins, so rendering will match containment precisely
        lo_x=max(0,math.ceil((r*width-cw)/2)*2);hi_x=min((width-cw)//2*2,math.floor(l*width/2)*2)
        lo_y=max(0,math.ceil((b*height-ch)/2)*2);hi_y=min((height-ch)//2*2,math.floor(t*height/2)*2)
        if lo_x>hi_x or lo_y>hi_y:return {"status":"NEEDS_ALTERNATIVE","reason":"ANCHORS_CANNOT_FIT","crops":[]}
        intervals.append((lo_x,hi_x,lo_y,hi_y,((l+r)*width-cw)/2,((t+b)*height-ch)/2))
    def clamp(v,lo,hi):return max(lo,min(hi,round(v/2)*2))
    crops=[];x=y=None
    for lx,hx,ly,hy,tx,ty in intervals:
        x=clamp(tx if x is None else x+smoothing*(tx-x),lx,hx)
        y=clamp(ty if y is None else y+smoothing*(ty-y),ly,hy)
        crops.append([x,y,cw,ch])
    return {"status":"CANDIDATE_PRIVATE_REVIEW","crops":crops,"coverage_credit":False,"publish":False,"synthetic_pixels":False}

def relative_displacement(background_dx,subject_dx,*,min_points=8):
    """Subtract robust background translation from subject flow. Not a semantic verdict."""
    from statistics import median
    if len(background_dx)<min_points or len(subject_dx)<3:return None
    if not all(math.isfinite(v) for v in [*background_dx,*subject_dx]):raise ValueError("invalid motion")
    bg=median(background_dx)
    if median(abs(v-bg) for v in background_dx)>3:return None
    return median(subject_dx)-bg

def optical_flow_pair(first,second,box):
    """Pyramidal LK feature flow in/out of known pixel box; reject unreliable pairs."""
    import cv2
    import numpy as np
    a=cv2.cvtColor(first,cv2.COLOR_BGR2GRAY);b=cv2.cvtColor(second,cv2.COLOR_BGR2GRAY)
    if a.shape!=b.shape:raise ValueError("frame mismatch")
    h,w=a.shape;x0,y0,x1,y1=map(int,box)
    if not 0<=x0<x1<=w or not 0<=y0<y1<=h:raise ValueError("box")
    subject=np.zeros((h,w),np.uint8);subject[y0:y1,x0:x1]=255
    def flow(mask):
        p=cv2.goodFeaturesToTrack(a,maxCorners=160,qualityLevel=.01,minDistance=4,mask=mask)
        if p is None:return []
        q,s,_=cv2.calcOpticalFlowPyrLK(a,b,p,None)
        if q is None:return []
        back,s2,_=cv2.calcOpticalFlowPyrLK(b,a,q,None)
        if back is None:return []
        valid=(s.ravel()==1)&(s2.ravel()==1)&(np.linalg.norm((p-back).reshape(-1,2),axis=1)<1.5)
        return (q-p).reshape(-1,2)[valid,0].tolist()
    return relative_displacement(flow(255-subject),flow(subject))
