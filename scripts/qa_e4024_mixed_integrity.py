"""Actual mixed output: compare reference-stage pixels, verify audio and review frames."""
import base64,hashlib,json,subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageChops,ImageStat
from scripts import qa_e4022_integrity as V,qa_e4023_integrity as A
from src.v3 import previa_telegram as T
ROOT=V.ROOT
def visual():
    f=ROOT/'portrait.mp4';b=json.loads((ROOT/'bridge.json').read_text());p=json.loads((ROOT/'props.json').read_text());rows=json.loads((ROOT/'text-probe.json').read_text())
    v=next(s for s in json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(f)]))['streams'] if s['codec_type']=='video')
    assert (v['width'],v['height'],int(v['nb_frames']),v['r_frame_rate'])==(720,1280,420,'30/1')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(f),'-f','null','-'],check=True)
    assert [s['type'] for s in p['shots']]==['video','animation_clip','video']
    expected={' '.join(w['w'] for w in c['words']) for c in p['documentary_captions']}
    seen={x['text'] for x in rows if x['role']=='subtitle'}
    errs=[]
    if seen!=expected or any(not x['fits'] or x['evidenceCollision'] for x in rows if x['shot']=='waves'):errs.append('TEXT_FIT_OR_COVERAGE')
    credits=json.loads((ROOT/'credits.json').read_text())
    if {x['shot'] for x in credits['credits']}!={s['id'] for s in p['shots']} or any(x['role']=='source' for x in rows):errs.append('TAIWAN_CREDIT_CONTRACT')
    if any(x['role']=='section' and x['rect']!=[66,370,1008,440] for x in rows):errs.append('TAIWAN_SECTION_GEOMETRY')
    if any(x['role']=='subtitle' and (x['rect'][0]!=66 or x['rect'][2]!=905 or x['font']>63) for x in rows):errs.append('TAIWAN_SUBTITLE_GEOMETRY')
    sheet=Image.new('RGB',(810,1506),'#111');d=ImageDraw.Draw(sheet);diffs=[]
    times=[.4,2,3.4,5,6.6,7.4,9,10.6,12.5]
    for i,t in enumerate(times):
        c=V.frame(f,t)
        if 3<=t<11:
            a=V.frame(b['source'],t-3)
            box=(36,329,684,889)
            diffs.append(sum(ImageStat.Stat(ImageChops.difference(a.crop(box),c.crop(box))).mean)/3)
        c.thumbnail((270,480));x=i%3*270;y=i//3*502;sheet.paste(c,(x,y));d.text((x+4,y+480),str(t)+'s',fill='white')
    sheet.save(ROOT/'portrait-contact.jpg',quality=90)
    jpg=(ROOT/'portrait-contact.jpg').read_bytes()
    (ROOT/'contact-envelope.json').write_text(json.dumps({'mime':'image/jpeg','base64':base64.b64encode(jpg).decode(),'sha256':hashlib.sha256(jpg).hexdigest()}))
    if max(diffs)>8:errs.append('REFERENCE_STAGE_DRIFT')
    (ROOT/'qa.json').write_text(json.dumps({'publish':False,'technical_gate':not errs,'errors':errs,'frames':420,'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'stage_diff':diffs,'caption_groups':len(seen),'visual_approval':'PENDING','scope':'14s private fragment, NOAA context only; no final production approval'},indent=2))
    assert not errs,errs
def main():
    # Reuse actual encoded speech check; substitute only the visual QA for mixed timeline.
    V.main=visual;A.main()
def deliver():
    f=ROOT/'portrait.mp4';q=json.loads((ROOT/'qa.json').read_text());assert q['technical_gate'] and q.get('audio_checks')
    chat,_=T.chat_autorizado();actual=T._caber(f)
    r=T._api('sendVideo',{'chat_id':chat,'caption':'E402.4 · DOCUMENTAL INTEGRADO · Ondas · 14s · voz de laboratório · revisão privada, NÃO PUBLICAR','supports_streaming':'true','width':720,'height':1280},('video',actual))
    assert isinstance(r,dict) and r.get('video') and r.get('message_id')
    (ROOT/'delivery.json').write_text(json.dumps({'publish':False,'complete':True,'message_id':r['message_id'],'original_sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'sent_sha256':hashlib.sha256(actual.read_bytes()).hexdigest()}))
if __name__=='__main__':
    import sys
    deliver() if '--deliver' in sys.argv else main()
