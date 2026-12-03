import json,subprocess,hashlib,os
from pathlib import Path
from PIL import Image,ImageDraw,ImageStat
from io import BytesIO
from scripts.qa_spatial_e397n import read,analyze
import numpy as np
ROOT=Path('qa_spatial_e4002')
def main():
    p=json.loads((ROOT/'plan.json').read_text())['plan'];f=ROOT/'portrait.mp4'
    tl=p['timeline'];frames=round(tl['duration']*30)
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(f)]))
    v=next(x for x in probe['streams'] if x['codec_type']=='video')
    assert (v['width'],v['height'],int(v['nb_frames']),v['r_frame_rate'])==(720,1280,frames,'30/1')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(f),'-f','null','-'],check=True)
    times=[shot['start']+(shot['end']-shot['start'])*fraction for shot in tl['shots'] for fraction in (.15,.5,.85)]
    sheet=Image.new('RGB',(810,3*502),'#111');draw=ImageDraw.Draw(sheet)
    for i,t in enumerate(times):
        im=Image.open(BytesIO(subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(f),'-frames:v','1','-f','image2pipe','-vcodec','png','-']))).convert('RGB')
        assert max(ImageStat.Stat(im).stddev)>8
        im.thumbnail((270,480));x=i%3*270;y=i//3*502;sheet.paste(im,(x,y));draw.text((x+4,y+480),f'{t:.2f}s',fill='white')
    sheet.save(ROOT/'portrait-contact.jpg',quality=88)
    a=read(f);assert len(a)==frames
    local=[]
    for shot in tl['shots']:
        start=round(shot['start']*30);end=round(shot['end']*30)
        scores=analyze(a[start:end],[])
        if scores:local.append({'start_frame':start,'end_frame_exclusive':end,'frames_reviewed':len(scores),'p95_local':float(np.percentile([s['local_peak'] for s in scores],95)),'worst':max(scores,key=lambda s:s['local_peak'])})
    (ROOT/'local-temporal.json').write_text(json.dumps({'publish':False,'shots':local,'visual_approval':'PENDING','limitation':'RGB central region, includes background, excludes cuts; not proof of absence of flicker.'},indent=2))
    (ROOT/'qa.json').write_text(json.dumps({'publish':False,'frames':frames,'duration':tl['duration'],'dimensions':[720,1280],'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'shots':tl['shots'],'tracks':tl['tracks'],'visual_approval':'PENDING','limitations':'Silent visual proof; structural validation does not prove artistic or physical correctness.'},indent=2,ensure_ascii=False))
if __name__=='__main__':main()
