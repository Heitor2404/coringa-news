"""Localized temporal diagnostic. Scores are review indicators, not approval."""
import json, subprocess, os
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw
ROOT=Path('qa_spatial_e397m1')
def read(path):
    b=subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-f','rawvideo','-pix_fmt','rgb24','-'])
    return np.frombuffer(b,np.uint8).reshape(-1,1280,720,3)
def score(a):
    h,w=a.shape[1:3]
    yy,xx=np.mgrid[:h,:w].astype(np.float32)
    gs=[cv2.resize(cv2.cvtColor(x,cv2.COLOR_RGB2GRAY),(w//2,h//2),interpolation=cv2.INTER_AREA) for x in a]
    out=[]
    for i in range(1,len(a)-1):
        def aligned(j):
            f=cv2.calcOpticalFlowFarneback(gs[i],gs[j],None,.5,3,17,3,5,1.1,0)
            f=cv2.resize(f,(w,h),interpolation=cv2.INTER_LINEAR)*2
            return cv2.remap(a[j],xx+f[:,:,0],yy+f[:,:,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT).astype(np.int16)
        c=a[i].astype(np.int16); p=c-aligned(i-1); n=c-aligned(i+1)
        r=np.max(np.minimum(np.abs(p),np.abs(n))*((p.astype(np.int32)*n)>0),axis=2)
        # Avoid fixed title and caption; scan overlapping local windows.
        best=(0.,0,0)
        for y in range(int(h*.26),int(h*.73)-32,16):
            for x in range(16,w-48,16):
                value=float((r[y:y+32,x:x+32]>20).mean())
                if value>best[0]:best=(value,x,y)
        out.append({'frame':i,'local_fraction':best[0],'x':best[1],'y':best[2]})
    return sorted(out,key=lambda x:x['local_fraction'],reverse=True)
def selftest():
    a=np.zeros((5,256,192,3),np.uint8)+80
    assert score(a)[0]['local_fraction']==0
    a[2,100:132,64:96,0]=220
    s=score(a)[0]
    assert s['frame']==2 and s['local_fraction']>.5,s
def main():
    selftest()
    a=read(ROOT/'portrait.mp4');assert len(a)==60
    s=score(a);worst=s[:6]
    report={'publish':False,'variant':os.environ['VARIANT'],'source_window_s':[10,12],'frames':len(a),'synthetic_control':'PASS','p95_local_fraction':float(np.percentile([x['local_fraction'] for x in s],95)),'worst':worst,'visual_approval':'PENDING','limitation':'Local RGB transients may be occlusion or genuine reflectance; periodic or subtle defects can escape. Review MP4.'}
    (ROOT/'diagnostic.json').write_text(json.dumps(report,indent=2))
    sheet=Image.new('RGB',(540,6*340),'#111');draw=ImageDraw.Draw(sheet)
    for row,item in enumerate(worst):
        i=item['frame'];x=item['x'];y=item['y']
        for col,j in enumerate([i-1,i,i+1]):
            im=Image.fromarray(a[j]);d=ImageDraw.Draw(im);d.rectangle((x,y,x+32,y+32),outline='#ff0000',width=3)
            sheet.paste(im.resize((180,320)),(col*180,row*340));draw.text((col*180+4,row*340+320),str(j+300),fill='white')
    sheet.save(ROOT/'diagnostic-contact.jpg',quality=90)
if __name__=='__main__':main()
