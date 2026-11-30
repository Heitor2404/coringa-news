import json,subprocess,hashlib,os
from pathlib import Path
from PIL import Image,ImageDraw,ImageStat
from io import BytesIO
from scripts.qa_spatial_e397n import read,analyze
import numpy as np
ROOT=Path('qa_spatial_e40052')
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
    proj=json.loads((ROOT/'projection.json').read_text());by={x['frame']:x['rows'] for x in proj['frames']}
    assert set(range(frames))<=set(by),'MISSING_PROJECTION_FRAMES'
    annotations=[]
    for ann in p['annotations']:
        active=range(ann['start_frame'],ann['end_frame']);visible=[];missing=[]
        for i in active:
            r=next((x for x in by[i] if x['id']==ann['id']),None)
            if r and r['status']=='VISIBLE':
                if ann.get('surfaceLock'):assert r.get('surfaceLock')==ann['surfaceLock'],'SURFACE_LOCK_CHANGED'
                x,y,w,h=r['labelBox'];assert 40<=x and x+w<=660 and 315<=y and y+h<=910
                assert 30<=r['x']<=660 and 315<=r['y']<=900
                if ann['kind']=='rotation':assert r['direction'] in (-1,1)
                visible.append((i,r))
            else:missing.append(i)
        jumps=[float(np.hypot(b['x']-a['x'],b['y']-a['y'])) for (i,a),(j,b) in zip(visible,visible[1:]) if j==i+1]
        annotations.append({'id':ann['id'],'fact_id':ann['fact_id'],'planned_frames':len(active),'visible_frames':len(visible),'coverage':len(visible)/len(active),'max_anchor_step_px':max(jumps,default=0),'missing_frames':missing,'directions':sorted({r['direction'] for i,r in visible if 'direction' in r})})
    for i in range(frames):
        assert {x['id'] for x in by[i]}=={a['id'] for a in p['annotations'] if a['start_frame']<=i<a['end_frame']},'ANNOTATION_TIME'
    passed=all(r['coverage']>=.9 and r['max_anchor_step_px']<=35 and len(r['directions'])<=1 for r in annotations)
    for ann in annotations:
        from collections import Counter
        ann['hidden_reasons']=dict(Counter(r.get('reason','UNKNOWN') for i in ann['missing_frames'] for r in by[i] if r['id']==ann['id']))
    (ROOT/'annotation-qa.json').write_text(json.dumps({'publish':False,'technical_gate':passed,'annotations':annotations,'limitations':'Ray test against GLB only; not terrain or alpha-aware. Label box does not prove lack of occlusion of other relevant parts. No voice synchronization; human review pending.'},indent=2))
    (ROOT/'qa.json').write_text(json.dumps({'publish':False,'frames':frames,'duration':tl['duration'],'dimensions':[720,1280],'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'shots':tl['shots'],'tracks':tl['tracks'],'visual_approval':'PENDING','limitations':'Silent visual proof; structural validation does not prove artistic or physical correctness.'},indent=2,ensure_ascii=False))
    if not passed:(ROOT/'replan.json').write_text(json.dumps({'publish':False,'route':'replan_real_media_or_2d','reason':'FULL_FILM_ANNOTATION_GATE','failed':[r['id'] for r in annotations if r['coverage']<.9 or r['max_anchor_step_px']>35 or len(r['directions'])>1]},indent=2))
    assert passed,'ANNOTATION_VISIBILITY_OR_CONTINUITY'
if __name__=='__main__':main()
