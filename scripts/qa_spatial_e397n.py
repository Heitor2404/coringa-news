"""E397N full-film local RGB audit. No automatic artistic approval."""
import json,os,subprocess
from pathlib import Path
import cv2,numpy as np
from PIL import Image,ImageDraw
from scripts import verificar_spatial_e397m as technical,temporal_spatial_e397m as temporal
ROOT=Path('qa_spatial_e397n')
def read(path):
    raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-f','rawvideo','-pix_fmt','rgb24','-'])
    return np.frombuffer(raw,np.uint8).reshape(-1,1280,720,3)
def analyze(a,cuts):
    h,w=a.shape[1:3]; yy,xx=np.mgrid[:h,:w].astype(np.float32)
    gs=[cv2.resize(cv2.cvtColor(x,cv2.COLOR_RGB2GRAY),(w//2,h//2),interpolation=cv2.INTER_AREA) for x in a]
    out=[]
    for i in range(1,len(a)-1):
        if any(abs(i-j)<=1 for j in cuts):continue
        def align(j):
            f=cv2.calcOpticalFlowFarneback(gs[i],gs[j],None,.5,3,17,3,5,1.1,0)
            f=cv2.resize(f,(w,h),interpolation=cv2.INTER_LINEAR)*2
            return cv2.remap(a[j],xx+f[:,:,0],yy+f[:,:,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT).astype(np.int16)
        c=a[i].astype(np.int16);p=c-align(i-1);n=c-align(i+1)
        r=np.max(np.minimum(np.abs(p),np.abs(n))*((p.astype(np.int32)*n)>0),axis=2)
        # Local windows below header and above captions; not an object mask.
        y0=int(h*.26);y1=int(h*.73);x0=16;x1=w-16
        roi=r[y0:y1,x0:x1];hits=cv2.boxFilter((roi>20).astype(np.float32),-1,(32,32),normalize=True)
        _,peak,_,(x,y)=cv2.minMaxLoc(hits[16:-16,16:-16])
        out.append({'frame':i,'shot':i//120,'local_peak':float(peak),'x':int(x+x0+16),'y':int(y+y0+16)})
    return out
def selftest():
    a=np.zeros((5,256,192,3),np.uint8)+80
    assert max(x['local_peak'] for x in analyze(a,[]))==0
    a[2,100:132,64:96,0]=220
    assert max(x['local_peak'] for x in analyze(a,[]))>.5
def main():
    technical.ROOT=ROOT;temporal.ROOT=ROOT
    technical.main()
    a=read(ROOT/'portrait.mp4');assert len(a)==360
    s=analyze(a,[120,240]);assert len(s)==352
    worst=sorted(s,key=lambda x:x['local_peak'],reverse=True)[:6]
    report={'publish':False,'case':os.environ['MAP_CASE'],'frames_reviewed':len(s),'p95_local_by_shot':[float(np.percentile([x['local_peak'] for x in s if x['shot']==i],95)) for i in range(3)],'worst':worst,'visual_approval':'PENDING','limitation':'Motion-compensated RGB full-resolution local windows. Includes ground and other subjects, excludes header/caption zones; not object-only, not equivalent to E397M.2 chroma audit. May flag real edges and miss periodic/subtle flicker.'}
    (ROOT/'full-local.json').write_text(json.dumps(report,indent=2))
    sheet=Image.new('RGB',(720,6*440),'#111');draw=ImageDraw.Draw(sheet)
    for row,item in enumerate(worst):
        i=item['frame'];x=item['x'];y=item['y']
        for col,j in enumerate([i-1,i,i+1]):
            im=Image.fromarray(a[j]);ImageDraw.Draw(im).rectangle((x-16,y-16,x+16,y+16),outline='red',width=4)
            sheet.paste(im.resize((240,426)),(col*240,row*440));draw.text((col*240+4,row*440+426),str(j),fill='white')
    sheet.save(ROOT/'full-local-contact.jpg',quality=85)
    del a
    temporal.main()
if __name__=='__main__':selftest();main()
