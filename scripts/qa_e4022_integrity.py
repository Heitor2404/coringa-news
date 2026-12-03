import json,subprocess,hashlib,base64
from pathlib import Path
from PIL import Image,ImageDraw,ImageChops,ImageStat
from io import BytesIO
ROOT=Path('qa_e4022')
def frame(path,t):
    return Image.open(BytesIO(subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(path),'-frames:v','1','-f','image2pipe','-vcodec','png','-']))).convert('RGB')
def main():
    b=json.loads((ROOT/'bridge.json').read_text());p=json.loads((ROOT/'props.json').read_text());rows=json.loads((ROOT/'text-probe.json').read_text());f=ROOT/'portrait.mp4'
    v=next(s for s in json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(f)]))['streams'] if s['codec_type']=='video')
    assert (v['width'],v['height'],int(v['nb_frames']),v['r_frame_rate'])==(720,1280,240,'30/1')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(f),'-f','null','-'],check=True)
    expected={' '.join(w['w'] for w in c['words']) for c in p['documentary_captions']}
    seen={x['text'] for x in rows if x['role']=='subtitle'}
    errs=[]
    if seen!=expected or not {'section','source','subtitle'}<={x['role'] for x in rows} or any(not x['fits'] or x['evidenceCollision'] for x in rows):errs.append('TEXT_FIT_OR_COVERAGE')
    expanded=b['layout']['layout']=='E402_EXPANDED_TAIWAN_PRIVATE';stage=(0,300,720,900) if expanded else (0,315,720,785)
    sheet=Image.new('RGB',(810,1506),'#111');d=ImageDraw.Draw(sheet);diffs=[]
    for i,t in enumerate([.3,1.1,2,2.8,3.6,4.5,5.3,6.3,7.6]):
        a=frame(b['source'],t);c=frame(f,t)
        diffs.append(sum(ImageStat.Stat(ImageChops.difference(a.crop(stage),c.crop(stage))).mean)/3)
        c.thumbnail((270,480));x=i%3*270;y=i//3*502;sheet.paste(c,(x,y));d.text((x+4,y+480),str(t)+'s',fill='white')
    sheet.save(ROOT/'portrait-contact.jpg',quality=90)
    if expanded:
        jpg=(ROOT/'portrait-contact.jpg').read_bytes()
        (ROOT/'contact-envelope.json').write_text(json.dumps({'mime':'image/jpeg','base64':base64.b64encode(jpg).decode(),'sha256':hashlib.sha256(jpg).hexdigest()}))
        if any(x['role']=='subtitle' and x['rect']!=[66,1360,905,1510] for x in rows):errs.append('EXPANDED_CAPTION_LANE')
    if max(diffs)>8:errs.append('STAGE_DRIFT')
    (ROOT/'qa.json').write_text(json.dumps({'publish':False,'technical_gate':not errs,'errors':errs,'frames':240,'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'stage_diff':diffs,'caption_groups':len(seen),'visual_approval':'PENDING','limitations':'Silent editorial timing, no actual voice; sample RGB and DOM probes not artistic approval.'},indent=2))
    assert not errs,errs
if __name__=='__main__':main()
