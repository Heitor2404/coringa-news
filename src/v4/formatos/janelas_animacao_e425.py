"""Single bounded decode for proposing real source windows, not factual review."""
import math,subprocess
import numpy as np

def nominees(frames,duration,*,fps=2.,length=6.,limit=5):
    a=np.asarray(frames,dtype=np.int16)
    if a.ndim!=3 or len(a)<2 or duration<length or not 1<=limit<=8:raise ValueError('E425-SOURCE-SAMPLES')
    last=int(math.floor((duration-length)*30))
    # At least one candidate from each temporal region; avoid rewarding only
    # motion at cuts. Within a region prefer sustained source changes.
    starts=list(range(0,last+1,30))
    if starts[-1]!=last:starts.append(last)
    scores=[]
    for start in starts:
        lo=math.floor(start/30*fps);hi=min(len(a),math.ceil((start/30+length)*fps))
        f=a[lo:hi]
        if len(f)<max(2,math.floor(length*fps)-1):continue
        d=np.abs(np.diff(f,axis=0))
        activity=(d>18).mean(axis=(1,2))
        valid=(f>16).mean(axis=(1,2))
        # Scene cuts are not automatically action; black transitions lose.
        score=float(np.clip(activity,0,.3).mean()+.07*(activity>.02).mean()-.20*(activity>.55).mean()-.5*(valid<.1).mean())
        scores.append((start,score))
    if not scores:raise ValueError('E425-NO-SOURCE-WINDOW')
    chosen=[]
    for i in range(limit):
        l=last*i/limit;r=last*(i+1)/limit
        options=[(s,v) for s,v in scores if l<=s<r or (i==limit-1 and s==last)]
        if options:chosen.append(max(options,key=lambda x:(x[1],-x[0])))
    return [{'start':s/30,'duration':length,'motion_score':round(v,5),'semantic_approval':False} for s,v in sorted(set(chosen))]
def scan(path,duration):
    if not 24<duration<=300:return None
    raw=subprocess.check_output(['ffmpeg','-v','error','-nostdin','-threads','2','-i',str(path),'-an','-vf','fps=2,scale=160:90:flags=area,format=gray','-f','rawvideo','-'],timeout=120)
    if not raw or len(raw)%14400:raise ValueError('E425-SOURCE-DECODE')
    return nominees(np.frombuffer(raw,np.uint8).reshape(-1,90,160),duration)
