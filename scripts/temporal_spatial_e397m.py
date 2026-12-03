"""Temporal quality proxy: identical-time control + motion-compensated review.
No claim of complete artistic or flicker certification.
"""
import json,subprocess,os
from pathlib import Path
import cv2
import numpy as np
from PIL import Image,ImageDraw
import base64
ROOT=Path('qa_spatial_e397m')
def frames(path):
    w,h=360,640
    raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-vf',f'scale={w}:{h}:flags=area','-f','rawvideo','-pix_fmt','rgb24','-'])
    return np.frombuffer(raw,np.uint8).reshape(-1,h,w,3)
def control(a):
    dif=np.abs(a.astype(np.int16)-a[0].astype(np.int16))
    return {'frames':len(a),'mean_delta':float(dif.mean()),'max_frame_mean':float(dif.mean(axis=(1,2,3)).max()),'fraction_pixels_delta_gt12':float((dif.max(axis=3)>12).mean())}
def temporal(a):
    # Use luminance and backward optical flow; exclude intentional cuts.
    # A high score flags a review candidate, not a diagnosis.
    gs=[cv2.cvtColor(x,cv2.COLOR_RGB2GRAY) for x in a]
    yy,xx=np.mgrid[0:640,0:360].astype(np.float32)
    out=[]
    for i in range(1,len(gs)-1):
        if i in (119,120,121,239,240,241):continue
        c=gs[i];before=gs[i-1];after=gs[i+1]
        def align(other):
            f=cv2.calcOpticalFlowFarneback(c,other,None,.5,3,17,3,5,1.1,0)
            return cv2.remap(other,xx+f[:,:,0],yy+f[:,:,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
        x=c.astype(np.float32);p=align(before).astype(np.float32);n=align(after).astype(np.float32)
        # Only a transient in the same direction against both neighbours.
        r=np.maximum(0,np.minimum(np.abs(x-p),np.abs(x-n)))*((x-p)*(x-n)>0)
        roi=r[145:460,12:348]
        out.append({'frame':i,'time':round(i/30,3),'mean':round(float(roi.mean()),4),'fraction_gt20':round(float((roi>20).mean()),5)})
    return sorted(out,key=lambda x:x['fraction_gt20'],reverse=True)
def main():
    a=frames(ROOT/'portrait.mp4');b=frames(ROOT/'stability.mp4');assert len(a)==360 and len(b)==8
    c=control(b);scores=temporal(a);worst=scores[:6]
    report={'publish':False,'case':os.environ['MAP_CASE'],'fixed_time_control':c,'motion_frames_reviewed':len(scores),'worst_transients':worst,'visual_approval':'PENDING','limitation':'Motion compensation can flag genuine occlusion/rotation; not all flicker is detectable.'}
    (ROOT/'temporal.json').write_text(json.dumps(report,indent=2))
    sheet=Image.new('RGB',(3*180,6*340),'#111');draw=ImageDraw.Draw(sheet)
    for row,item in enumerate(worst):
        i=item['frame']
        for col,j in enumerate([i-1,i,i+1]):
            sheet.paste(Image.fromarray(a[j]).resize((180,320)),(col*180,row*340));draw.text((col*180+4,row*340+320),str(j)+' / '+str(round(j/30,2))+'s',fill='white')
    sheet.save(ROOT/'temporal-contact.jpg',quality=83)
    (ROOT/'temporal-contact.base64.json').write_text(json.dumps({'content':base64.b64encode((ROOT/'temporal-contact.jpg').read_bytes()).decode(),'mime':'image/jpeg'}))
    assert c['max_frame_mean']<.75 and c['fraction_pixels_delta_gt12']<.005,('E397M-FIXED-POSE-UNSTABLE',c)
    # Flag only gross full-region transients, not small occlusion edges.
    assert worst[0]['fraction_gt20']<.22,('E397M-GROSS-TRANSIENT',worst[0])
if __name__=='__main__':main()
