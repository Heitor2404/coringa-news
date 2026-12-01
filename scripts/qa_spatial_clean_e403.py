"""E403 clean spatial handoff using the existing renderer and authenticated E40052 plan.
No origin downloads, TTS, new geometry or permission to publish.
The candidate is not registered in E213 until this real proof is reviewed.
"""
import base64,hashlib,json,subprocess,sys
from pathlib import Path
from io import BytesIO
import numpy as np
from PIL import Image
from scripts import qa_clean_compositor_e4022 as Q
from scripts.qa_e4024_mixed import acquire
from scripts.asset3d_e397e import read_catalog
from scripts.asset3d_cache_replay import restore
from scripts import qa_spatial_e40052 as V
ROOT=Path('qa_spatial_e40052')
PUBLIC=Path('motor4/public/e397f')
FOLDER='e40052-wind-46488286023-1'
OLD_SHA='13e22f2fdeec58e197c8e49ab4324c3c4ed73c001ae4b604bf1d23b8a7c1e5e2'
ASSET_SHA='e8c204e92a0ce737fe8abca491befbd42bc454ea58f6adad13f69e7c017ef357'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(n,obj):(ROOT/n).write_text(json.dumps(obj,ensure_ascii=False,indent=2))
def prepare():
    ROOT.mkdir(exist_ok=True)
    assert Q.gh('api','repos/'+Q.COFRE,'--jq','.private and (.id == 1454059520)')=='true'
    p=Q.read(FOLDER,'selected-props.json');qa=Q.read(FOLDER,'qa.json')
    ann=Q.read(FOLDER,'annotation-qa.json');delivery=Q.read(FOLDER,'delivery.json')
    assert qa['sha256']==OLD_SHA and qa['frames']==240 and ann['technical_gate'] and delivery['complete']
    assert delivery['items'][0]['original_sha256']==OLD_SHA
    plan=p['plan'];tl=plan['timeline']
    assert tl['asset_sha256']==ASSET_SHA and tl['duration']==8 and plan['publish'] is False
    assert tl['shots']==qa['shots'] and tl['tracks']==qa['tracks']
    assert plan['id']=='wind' and all(x['mode']!='scale' for x in plan['beats'])
    assert any(a.get('surfaceLock') for a in plan['annotations'])
    entry=next(x for x in read_catalog() if x['id']==plan['id'])
    receipt=restore(entry,PUBLIC)
    assert receipt['replayed'] and receipt['origin_requests']==0
    assert sha(PUBLIC/(plan['id']+'.glb'))==ASSET_SHA
    old=acquire(FOLDER,'portrait.mp4',OLD_SHA,ROOT/'reference')
    assert sha(old)==OLD_SHA
    write('source-props.json',p);write('props.json',{**p,'cleanEditorial':True})
    write('plan.json',{'plan':plan});write('origin.json',{'publish':False,'reference_run':46488286023,'old_sha256':OLD_SHA,'asset_sha256':ASSET_SHA,'receipt':receipt})
def rgb(p,t):
    b=subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(p),'-frames:v','1','-f','image2pipe','-vcodec','png','-'])
    return np.asarray(Image.open(BytesIO(b)).convert('RGB'),dtype=np.int16)
def finish():
    V.main()
    p=json.loads((ROOT/'props.json').read_text());old=json.loads((ROOT/'source-props.json').read_text())
    assert p=={**old,'cleanEditorial':True}
    geo=json.loads((ROOT/'clean-geometry.json').read_text())['frames']
    assert {r['frame'] for r in geo}==set(range(240))
    for r in geo:
        x,y,w,h=r['bbox']
        assert not r['measureVisible']
        if w or h:
            assert x>=30 and x+w<=690 and y>=300 and y+h<=890,('ANNOTATION_CAPTION_OVERLAP',r)
    f=ROOT/'portrait.mp4';ref=ROOT/'reference/portrait.mp4'
    streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(f)]))['streams']
    assert len(streams)==1 and streams[0]['codec_type']=='video'
    diffs=[]
    for s in p['plan']['timeline']['shots']:
        for k in (.15,.5,.85):
            t=round((s['start']+(s['end']-s['start'])*k)*30)/30
            a,b=rgb(f,t),rgb(ref,t)
            diffs.append({'t':t,'center_mean_abs_rgb':float(np.abs(a[315:890]-b[315:890]).mean()),
                          'header_mean_abs_rgb':float(np.abs(a[175:300]-b[175:300]).mean()),
                          'caption_mean_abs_rgb':float(np.abs(a[930:1100]-b[930:1100]).mean())})
    write('pixel-comparison.json',{'publish':False,'samples':diffs,'limit':8,'scope':'Nine central samples, not full-frame identity.'})
    assert max(d['center_mean_abs_rgb'] for d in diffs)<=8,'SPATIAL_REFERENCE_DRIFT'
    assert max(d['header_mean_abs_rgb'] for d in diffs)>1 and max(d['caption_mean_abs_rgb'] for d in diffs)>1,'EDITORIAL_LAYER_NOT_REMOVED'
    write('clean-proof.json',{'schema':'coringa.clean.spatial.private.v1','publish':False,'technical_gate':True,'editorial_text_baked':False,'sha256':sha(f),'dimensions':[720,1280],'frames':240,'fps':30,'geometry':{'canvas':[0,0,720,1280],'annotation_bbox_max_y':max(r['bbox'][1]+r['bbox'][3] for r in geo),'caption_overlay_allowed':'PENDING_REVIEW'},'asset_sha256':ASSET_SHA,'reference_sha256':OLD_SHA,'visual_approval':'PENDING','limitations':'Exterior turbine only; no generator interior. No automatic registration, no audio, visual and ROI review pending.'})
    write('contact-envelope.json',{'mime':'image/jpeg','base64':base64.b64encode((ROOT/'portrait-contact.jpg').read_bytes()).decode()})
if __name__=='__main__':
    (finish if '--finish' in sys.argv else prepare)()
