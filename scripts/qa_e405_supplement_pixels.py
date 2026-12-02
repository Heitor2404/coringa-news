"""Isolated SILENT pixel regression, not a narrated or autonomous episode.
Reuses native archived clips and the exact production motion component.
Uses a real, source-bound explanatory quantity; silent timing is editorial QA, never measured speech.
"""
import base64,copy,json,os,subprocess,sys
from pathlib import Path
from PIL import Image,ImageDraw,ImageChops,ImageStat
from scripts import qa_e405_animation_phases as N
from scripts.qa_e4022_integrity import frame
from src.v4.formatos import aderencia_motor_e405 as A
from src.v4.formatos.stage_bytes_e405 import digest
ROOT=Path('qa_e405_supplement');PUBLIC=Path('motor4/remotion/public')
CASE=os.environ['SUPPLEMENT_CASE']
assert CASE=='dna'
def read(p):return json.loads(Path(p).read_text())
def write(name,data):(ROOT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
def prepare():
    ROOT.mkdir(exist_ok=True)
    os.environ['MAP_CASE']='dna';N.prepare()
    film=read(N.ROOT/'props.json');manifest=read(N.ROOT/'identity.json')
    shot=film['shots'][0];asset=PUBLIC/shot['asset'];h=digest(asset)
    proof=shot['animation_proof'];dims=proof['dimensions']
    assert asset.stem==h==proof['sha256'] and shot['type']=='animation_clip'
    assert film['documentary_contract_version']==A.VERSION and film.get('scene_narration_asset') is None
    assert proof['source']=='https://www.rcsb.org/structure/1BNA'
    # The existing reference is a simplified double helix, with two strands
    # and base pairs. The reviewed envelope covers both strands, not a moving
    # individual base; no claim of tracking or molecular measurement.
    source_ref='e405-animation-dna-46743726287-1/contact.jpg, 0.44–4.0s; both strands visible in central envelope'
    target=[.35,.40,.74,.52];slot=[.008,.39,.31,.50]
    review={'schema':'coringa.motion.attached.review.v1','publish':False,'sha256':h,'review_ref':source_ref,'source_dimensions':dims,'target':target,'protected':[target],'slot_candidates':[slot],'source_in':0.,'reviewed_span':4.}
    from src.v4.formatos.motion_intake_e3888 import claim_from_fact
    fact={'id':'dna-strands','fonte':proof['source'],'quantitative_review':{'schema':'coringa.fact.quantity.review.private.v1','publish':False,'reviewed':True,'fact_id':'dna-strands','relevance':'central','source_url':proof['source'],'source_sha256':h,'source_date':'1981','statement':'The registered 1BNA double-helix model depicts two DNA strands; this is a structural count, not a measurement of a video.','review_id':'e405-animation-dna-46743726287-1/contact.jpg; 1BNA model','measurement':{'kind':'measurement','title':'DUPLA HÉLICE','scope':'Estrutura do DNA','unit':'fitas','qualifier':'exact','values':[{'label':'Fitas de DNA','value':2}]}}}
    claim,reason=claim_from_fact(fact);assert claim is not None,reason
    geom=A.supplement_geometry(shot,review,h,claim)
    assert geom is not None,('E405-QA-GEOMETRY',CASE,review)
    a={'schema':'coringa.motion.anchor.private.v1','publish':False,'at':1.2,'word':'QA_NO_SPEECH'}
    window=A.supplement_window(shot,review,a,geom)
    assert window is not None
    overlay={'schema':'coringa.motion.supplement.private.v1','publish':False,'asset':shot['asset'],'kind':shot['type'],'sha256':h,'claim':claim,'anchor':a,'review':review,'geometry':geom,'window':window}
    # QA only: do not populate production measured-voice metadata.
    write('fixture.json',{'publish':False,'scope':'SILENT_FACTUAL_PIXEL_QA_ONLY','film':film,'overlay':overlay,'fact':fact})
    write('identity.json',manifest)
def finish():
    d=read(ROOT/'fixture.json');film=d['film'];ov=d['overlay'];w=ov['window'];g=ov['geometry'];span=film['duracao'];errors=[]
    base=ROOT/'baseline.mp4';out=ROOT/'portrait.mp4'
    for video in (base,out):
        streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(video)]))['streams']
        v=next(s for s in streams if s['codec_type']=='video')
        if (v['width'],v['height'],int(v['nb_frames']),v['r_frame_rate'])!=(720,1280,round(span*30),'30/1'):errors.append('GEOMETRY:'+video.name)
        subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(video),'-f','null','-'],check=True)
    q=read(ROOT/'portrait-chart.json');ctx=read(ROOT/'portrait-context.json')
    baseline=read(ROOT/'baseline-chart.json')
    if baseline:errors.append('BASELINE_HAS_OVERLAY')
    if not ctx or min(r['at'] for r in ctx)>=w['from'] or max(r['at'] for r in ctx)<span-.12 or any(r['asset']!=ov['asset'] or r['media']!=g['media'] for r in ctx):errors.append('CONTEXT_PROBES')
    if not q or any(not w['from']-.001<=r['at']<w['until'] or r['claim']!=ov['claim'] or r['rect']!=g['rect'] or r['target']!=g['target'] or not r['fit'] or not r['leader'] for r in q):errors.append('OVERLAY_PROBES')
    if q and (min(r['at'] for r in q)>w['from']+.12 or max(r['at'] for r in q)<w['until']-.12 or not any(r['progress']<.5 for r in q) or not any(r['progress']>=.99 and r['value_font']>=42 and r['scope_font']>=24 for r in q)):errors.append('WINDOW_OR_READABILITY')
    # Compare against a fresh baseline, outside an expanded envelope covering
    # the card, target and leader. This is sampled pixel evidence, not tracking.
    def box(coords,pad=0):
        return tuple(max(0,min(limit,round(v*2/3)+(-pad if i<2 else pad))) for i,(v,limit) in enumerate(zip(coords,(720,1280,720,1280))))
    rect=box(g['rect']);envelope=box([min(g['rect'][0],g['target'][0]),min(g['rect'][1],g['target'][1]),max(g['rect'][2],g['target'][2]),max(g['rect'][3],g['target'][3])],12)
    mask=Image.new('L',(720,1280),255);ImageDraw.Draw(mask).rectangle(envelope,fill=0)
    times=[max(0,w['from']-.2),w['from']+.6,(w['from']+w['until'])/2,w['until']-.12]
    if w['until']+.12<span:times.append(w['until']+.12)
    else:times.append(span-.06)
    sheet=Image.new('RGB',(540,502*len(times)),'#111');draw=ImageDraw.Draw(sheet);diffs=[]
    for i,t in enumerate(times):
        t=round(t*30)/30
        a=frame(base,t);b=frame(out,t);delta=ImageChops.difference(a,b)
        outside=sum(ImageStat.Stat(delta,mask).mean)/3;inside=sum(ImageStat.Stat(delta.crop(rect)).mean)/3
        active=w['from']<=t<w['until']
        diffs.append({'at':t,'active':active,'outside_mae':outside,'card_mae':inside})
        if outside>8 or (not active and inside>8) or (active and t>=w['from']+.45 and inside<3):errors.append('PIXEL_DIFFERENCE:'+str(t))
        for k,img in enumerate((a,b)):
            img.thumbnail((270,480));sheet.paste(img,(270*k,502*i));draw.text((270*k+4,502*i+480),('BASE' if k==0 else 'MOTION QA')+' '+str(round(t,2))+'s',fill='white')
    sheet.save(ROOT/'contact.jpg',quality=90)
    # Keep the baseline canonical fiscal separate; a silent overlay is not
    # eligible for the ordinary narrated fiscal or editorial approval.
    fiscal=A.fiscalizar_cenas(film,read(ROOT/'identity.json'),read(ROOT/'baseline-text.json'))
    write('baseline-fiscal.json',fiscal)
    if fiscal['status']=='FAIL':errors.append('BASELINE_FISCAL')
    write('qa.json',{'publish':False,'technical_gate':not errors,'errors':errors,'case':CASE,'scope':'SILENT_FACTUAL_PIXEL_QA_ONLY','sha256':digest(out),'baseline_sha256':digest(base),'window':w,'sample_diffs':diffs,'voice_alignment':'NOT_TESTED','editorial_approval':'PENDING','new_ai':0,'new_tts':0})
def deliver():
    from src.v3 import previa_telegram as T
    q=read(ROOT/'qa.json');f=ROOT/'portrait.mp4';assert q['sha256']==digest(f)
    chat,_=T.chat_autorizado();label='REVISÃO PENDENTE' if q['technical_gate'] else 'REPROVADA PELO FISCAL'
    receipts=[]
    for name in ('portrait',):
        source=ROOT/(name+'.mp4');target=ROOT/'telegram'/(name+'.mp4');target.parent.mkdir(exist_ok=True)
        subprocess.run(['ffmpeg','-v','error','-y','-i',str(source),'-f','lavfi','-i','anullsrc=channel_layout=stereo:sample_rate=48000','-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-shortest','-movflags','+faststart',str(target)],check=True)
        sent=T._caber(target)
        r=T._api('sendVideo',{'chat_id':chat,'caption':'CORINGA · E405 · '+CASE+' · '+name+' · PROVA FACTUAL SEM VOZ · '+label,'supports_streaming':'true'},('video',sent))
        if not isinstance(r,dict) or not r.get('message_id'):raise ValueError('E405-QA-DELIVERY')
        receipts.append({'name':name,'message_id':r['message_id'],'sha256':digest(source),'sent_sha256':digest(sent)})
        write('delivery.json',{'publish':False,'status':'PARTIAL','receipts':receipts})
    # The side-by-side contact is also an explicit review asset.
    sheet=ROOT/'contact.jpg'
    r=T._api('sendDocument',{'chat_id':chat,'caption':'CORINGA · E405 · '+CASE+' · comparação de quadros base/motion QA'},('document',sheet))
    if not isinstance(r,dict) or not r.get('message_id'):raise ValueError('E405-QA-CONTACT-DELIVERY')
    receipts.append({'name':'contact','message_id':r['message_id'],'sha256':digest(sheet)})
    write('delivery.json',{'publish':False,'status':'DELIVERED','receipts':receipts})
if __name__=='__main__':{'prepare':prepare,'finish':finish,'deliver':deliver}[sys.argv[1]]()
