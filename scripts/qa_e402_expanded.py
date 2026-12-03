"""Expanded-stage proof only. No admission to the old clean-layout registry."""
import base64,hashlib,json,subprocess,os
from pathlib import Path
import numpy as np
from scripts import qa_exatas_e4013 as prior
from src.v3 import previa_telegram as T
ROOT=Path('qa_clean_e402')

def main():
    prior.ROOT=ROOT;prior.main()
    p=json.loads((ROOT/'props.json').read_text())['plan']
    q=json.loads((ROOT/'qa.json').read_text())
    rows=json.loads((ROOT/'projection.json').read_text())['frames']
    f=ROOT/'portrait.mp4'
    proc=subprocess.Popen(['ffmpeg','-v','error','-i',str(f),'-vf','scale=360:640','-pix_fmt','rgb24','-f','rawvideo','-'],stdout=subprocess.PIPE)
    n=360*640*3;count=0;worst=0;min_stage_std=1000
    while True:
        b=proc.stdout.read(n)
        if not b:break
        assert len(b)==n
        a=np.frombuffer(b,np.uint8).reshape(640,360,3)
        worst=max(worst,int(a[:145].max()),int(a[455:].max()))
        min_stage_std=min(min_stage_std,float(a[155:445].std()))
        count+=1
    assert proc.wait()==0
    errors=[]
    if count!=240 or worst>8 or min_stage_std<=6:errors.append('STAGE_OR_RESERVED_LANES')
    detail={}
    if p['kind']=='dna':
        close=[r for r in rows if r['frame']>=168]
        span=[r['pairSpan'] for r in close]
        if len(close)!=72 or min(span,default=0)<250:errors.append('PAIR_TOO_SMALL')
        if any(not (25<=x<=695 and 75<=y<=575) for r in close for x,y in r['pairEndpoints']):errors.append('PAIR_CLIPPED')
        detail={'minimum_pair_span_px':min(span,default=0),'overview_pair_span_px':rows[0]['pairSpan'],'base_pair':rows[-1]['basePair'],'close_frames':len(close)}
    sheet=ROOT/'portrait-contact.jpg'
    (ROOT/'contact-envelope.json').write_text(json.dumps({'mime':'image/jpeg','base64':base64.b64encode(sheet.read_bytes()).decode(),'sha256':hashlib.sha256(sheet.read_bytes()).hexdigest()}))
    (ROOT/'expanded-proof.json').write_text(json.dumps({'schema':'coringa.clean.expanded.private.v1','publish':False,'sha256':q['sha256'],'frames':count,'stage':[0,300,720,900],'prior_stage':[0,315,720,785],'reserved_lanes_max_rgb':worst,'minimum_stage_std':min_stage_std,'detail':detail,'technical_gate':not errors,'errors':errors,'visual_approval':'PENDING','editorial_integration':'NOT_ADMITTED'},indent=2))
    assert not errors,errors

def deliver():
    f=ROOT/'portrait.mp4'
    if not f.is_file():return
    p=ROOT/'expanded-proof.json'
    ok=p.is_file() and json.loads(p.read_text()).get('technical_gate') is True
    out=ROOT/'telegram'/'portrait.mp4';out.parent.mkdir(exist_ok=True)
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(f),'-f','lavfi','-i','anullsrc=channel_layout=stereo:sample_rate=48000','-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-shortest','-movflags','+faststart',str(out)],check=True)
    chat,_=T.chat_autorizado()
    r=T._api('sendVideo',{'chat_id':chat,'caption':'E402.2b · '+os.environ['MAP_CASE']+' · palco ampliado, prova limpa sem identidade editorial · '+('QA técnica aprovada' if ok else 'QA pendente/reprovada')+' · NÃO PUBLICAR','supports_streaming':'true','width':720,'height':1280},('video',T._caber(out)))
    assert isinstance(r,dict) and r.get('message_id') and r.get('video')
    (ROOT/'delivery.json').write_text(json.dumps({'publish':False,'complete':True,'message_id':r['message_id'],'sha256':hashlib.sha256(f.read_bytes()).hexdigest()}))

if __name__=='__main__':
    import sys
    deliver() if '--deliver' in sys.argv else main()
