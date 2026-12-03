"""Object-only RGB temporal audit, excludes chroma background and silhouette edges.
The test is diagnostic, not proof of absence of flicker."""
import json,os,subprocess
from pathlib import Path
import cv2
import numpy as np
from PIL import Image,ImageDraw
ROOT=Path('qa_spatial_object')
def read(p):
    b=subprocess.check_output(['ffmpeg','-v','error','-i',str(p),'-f','rawvideo','-pix_fmt','rgb24','-'])
    return np.frombuffer(b,np.uint8).reshape(-1,1280,720,3)
def mask(a):
    r,g,b=a.astype(np.int16).transpose(2,0,1)
    bg=(r>120)&(b>120)&(r-g>75)&(b-g>75)
    return cv2.erode((~bg).astype(np.uint8),np.ones((9,9),np.uint8)).astype(bool)
def scores(a):
    h,w=a.shape[1:3];yy,xx=np.mgrid[:h,:w].astype(np.float32)
    gs=[cv2.resize(cv2.cvtColor(x,cv2.COLOR_RGB2GRAY),(w//2,h//2),interpolation=cv2.INTER_AREA) for x in a]
    masks=[mask(x) for x in a];out=[]
    for i in range(1,len(a)-1):
        if i%24 in (0,23):continue
        def align(j):
            f=cv2.calcOpticalFlowFarneback(gs[i],gs[j],None,.5,3,17,3,5,1.1,0)
            f=cv2.resize(f,(w,h),interpolation=cv2.INTER_LINEAR)*2
            mx,my=xx+f[:,:,0],yy+f[:,:,1]
            return cv2.remap(a[j],mx,my,cv2.INTER_LINEAR).astype(np.int16),cv2.remap(masks[j].astype(np.uint8),mx,my,cv2.INTER_NEAREST).astype(bool)
        p,pm=align(i-1);n,nm=align(i+1);c=a[i].astype(np.int16)
        valid=masks[i]&pm&nm
        assert valid.sum()>500,'OBJECT-MASK-EMPTY'
        d=c-p;e=c-n
        r=np.max(np.minimum(np.abs(d),np.abs(e))*((d.astype(np.int32)*e)>0),axis=2)
        # Window ratio denominator includes only interior object pixels.
        hit=((r>20)&valid).astype(np.float32);v=valid.astype(np.float32)
        hits=cv2.boxFilter(hit,-1,(32,32),normalize=False);counts=cv2.boxFilter(v,-1,(32,32),normalize=False)
        ratio=np.divide(hits,counts,out=np.zeros_like(hits),where=counts>=512)
        _,peak,_,(x,y)=cv2.minMaxLoc(ratio)
        out.append({'frame':i,'source_frame':[30,150,270][i//24]+i%24,'shot':i//24,'local_peak':float(peak),'object_fraction':float(hit.sum()/valid.sum()),'x':x,'y':y,'object_pixels':int(valid.sum())})
    return out
def selftest():
    a=np.zeros((5,256,192,3),np.uint8);a[:]=[255,0,255];a[:,32:224,32:160]=80
    assert max(x['local_peak'] for x in scores(a))==0
    a[2,100:132,64:96,0]=220
    assert max(x['local_peak'] for x in scores(a))>.5
def main():
    selftest();a=read(ROOT/'portrait.mp4');assert len(a)==72
    s=scores(a);assert len(s)==66
    worst=sorted(s,key=lambda x:x['local_peak'],reverse=True)[:6]
    per=[{'shot':k,'p95_local':float(np.percentile([x['local_peak'] for x in s if x['shot']==k],95)),'p95_object':float(np.percentile([x['object_fraction'] for x in s if x['shot']==k],95))} for k in range(3)]
    report={'publish':False,'variant':os.environ['VARIANT'],'source_ranges':[[30,53],[150,173],[270,293]],'frames_reviewed':len(s),'per_shot':per,'worst':worst,'visual_approval':'PENDING','limitations':'Object-only chroma mask may exclude magenta material; motion compensation can misclassify occlusions or miss periodic changes. No floor, person or text. Not a complete video.'}
    (ROOT/'object-report.json').write_text(json.dumps(report,indent=2))
    sheet=Image.new('RGB',(720,6*440),'#111');draw=ImageDraw.Draw(sheet)
    for row,item in enumerate(worst):
        i=item['frame'];x=item['x'];y=item['y']
        for col,j in enumerate([i-1,i,i+1]):
            im=Image.fromarray(a[j]);ImageDraw.Draw(im).rectangle((x-16,y-16,x+16,y+16),outline='red',width=4)
            sheet.paste(im.resize((240,426)),(col*240,row*440));draw.text((col*240+4,row*440+426),str(j),fill='white')
    sheet.save(ROOT/'object-contact.jpg',quality=85)
if __name__=='__main__':main()
