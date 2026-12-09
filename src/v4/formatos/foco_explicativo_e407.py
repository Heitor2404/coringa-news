"""Reviewed, source-relative camera/annotation plan, shared by external clips.
Coordinates are normalized source pixels, not fabricated component locations.
A pointer identifies a part; a flow arrow requires separately verified direction.
The renderer never guesses a target. The private lab uses editorial timing;
production must bind the cue to the measured spoken words before using it.
"""
import math,subprocess
from pathlib import Path

def validate(plan,digest,start,frames):
    def num(x):return type(x) in (int,float) and math.isfinite(x)
    def box(b):return isinstance(b,list) and len(b)==4 and all(num(v) for v in b) and 0<=b[0]<b[2]<=1 and 0<=b[1]<b[3]<=1
    if (not isinstance(plan,dict) or plan.get('publish') is not False or plan.get('source_sha256')!=digest
        or plan.get('source_start')!=start or plan.get('frames')!=frames or plan.get('origin') not in ('INSPECAO_ASSISTIDA_PRIVADA','CURADORIA_HUMANA')
        or plan.get('timing') not in ('EDITORIAL_QA_SEM_VOZ','PALAVRAS_MEDIDAS')):
        raise ValueError('E407-FOCUS-BINDING')
    cues=plan.get('cues')
    if not isinstance(cues,list) or not cues:raise ValueError('E407-FOCUS-CUES')
    end=0
    for c in cues:
        if (type(c.get('start_frame')) is not int or type(c.get('end_frame')) is not int or not end<=c['start_frame']<c['end_frame']<=frames
            or c['end_frame']-c['start_frame']<36 or not box(c.get('bbox')) or not isinstance(c.get('label'),str) or not 1<=len(c['label'].strip())<=40
            or c.get('mark') not in ('ellipse','pointer') or not num(c.get('zoom')) or not 1<=c['zoom']<=2.2
            or not isinstance(c.get('observation'),str) or len(c['observation'].strip())<35):
            raise ValueError('E407-FOCUS-CUE')
        if c.get('start_frame')<12 or c['end_frame']>frames-12:raise ValueError('E407-FOCUS-CONTEXT')
        end=c['end_frame']
    return cues

def pose(cues,frame,width,height):
    """One uniform scale; interpolate from integral view to a crop centered
    on the inspected region. Bound scale by the size of the target plus margin.
    Return source crop in floating pixels and annotation opacity."""
    for c in cues:
        a,b=c['start_frame'],c['end_frame']
        if not a<=frame<b:continue
        p=min(1.,(frame-a)/12,(b-1-frame)/12);p=max(0.,p);p=p*p*(3-2*p)
        l,t,r,d=c['bbox'];cx=(l+r)/2;cy=(t+d)/2
        limit=min(c['zoom'],.82/(r-l),.82/(d-t))
        z=1+(max(1.,limit)-1)*p
        w=width/z;h=height/z
        x=max(0.,min(width-w,cx*width-w/2));y=max(0.,min(height-h,cy*height-h/2))
        return (x,y,w,h),c,p
    return (0.,0.,float(width),float(height)),None,0.

def render(original,dest,start,frames,rect,plan,digest):
    import cv2,numpy as np
    cues=validate(plan,digest,start,frames)
    x0,y0,right,bottom=rect;w=right-x0;h=bottom-y0
    # Decode in the exact time base of the adapter. Transform source and
    # annotation together; never animate a separate disconnected card.
    dec=subprocess.Popen(['ffmpeg','-v','error','-ss',str(start),'-i',str(original),'-an','-vf',f'fps=30,scale={w}:{h}:flags=lanczos,format=bgr24','-frames:v',str(frames),'-f','rawvideo','pipe:1'],stdout=subprocess.PIPE)
    enc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pixel_format','bgr24','-video_size','1080x1920','-framerate','30','-i','pipe:0','-an','-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p',str(dest)],stdin=subprocess.PIPE)
    try:
        for i in range(frames):
            raw=dec.stdout.read(w*h*3)
            if len(raw)!=w*h*3:raise ValueError('E407-FOCUS-DECODE')
            src=np.frombuffer(raw,np.uint8).reshape(h,w,3)
            (x,y,cw,ch),cue,opacity=pose(cues,i,w,h)
            # Subpixel camera, no per-frame integer crop jitter.
            sx=w/cw;sy=h/ch
            view=cv2.warpAffine(src,np.float32([[sx,0,-x*sx],[0,sy,-y*sy]]),(w,h),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
            if cue is not None and opacity>.03:
                l,t,r,d=cue['bbox']
                l,t,r,d=(l*w-x)*sx,(t*h-y)*sy,(r*w-x)*sx,(d*h-y)*sy
                center=(round((l+r)/2),round((t+d)/2));axes=(max(5,round((r-l)/2+9)),max(5,round((d-t)/2+9)))
                layer=view.copy()
                if cue['mark']=='ellipse':
                    cv2.ellipse(layer,center,axes,0,0,360,(16,16,16),12,cv2.LINE_AA)
                    cv2.ellipse(layer,center,axes,0,0,360,(35,205,255),6,cv2.LINE_AA)
                else:
                    # A leader toward the selected object, not a claim about
                    # physical flow direction. Keep it away from the center.
                    side=1 if center[0]<w/2 else -1
                    tip=(round(center[0]+side*axes[0]),center[1])
                    tail=(max(22,min(w-22,tip[0]+side*105)),max(22,min(h-22,tip[1]-78)))
                    cv2.arrowedLine(layer,tail,tip,(16,16,16),13,cv2.LINE_AA,tipLength=.25)
                    cv2.arrowedLine(layer,tail,tip,(35,205,255),7,cv2.LINE_AA,tipLength=.25)
                view=cv2.addWeighted(layer,opacity,view,1-opacity,0)
            canvas=np.zeros((1920,1080,3),np.uint8);canvas[y0:bottom,x0:right]=view
            enc.stdin.write(canvas.tobytes())
        enc.stdin.close()
        if dec.wait(timeout=30) or enc.wait(timeout=60):raise ValueError('E407-FOCUS-ENCODE')
    finally:
        for p in (dec,enc):
            if p.poll() is None:p.kill();p.wait()
