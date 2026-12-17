"""E417: recover one rejected silent review and test bounded, content-preserving reframing.
No new sources, GPU, semantic credit, or canonical approval. Retain every source frame.
"""
import hashlib,json,math,subprocess,sys
from pathlib import Path
import numpy as np
from scripts import media_contract_e418 as MC

TAG='review-e416-hydro-visual-50114010067-1'
VIDEO_SHA='e21bd8b0f1835622c08bc88f045d0e775f39813601986c3e11fbd0de65c8c143'
PROPS_SHA='eb8d5ded4568c31dce0f9a5b5a6e568063269a4b578254d283b29c4f310e34a3'
W,H,USE=1080,1920,1770
BLACK=6
MARGIN=24

def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(Path(p).read_text())
def write(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2))

def recover(root):
    from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,C
    from scripts.retomar_lancamento_e406 import localizar_por_tag
    c=LeituraExata();m=c.get('/repos/'+C.REPO)
    if m.get('private') is not True or m.get('id')!=1454059520:raise ValueError('E417_PRIVATE_VAULT')
    t=TransporteHistorico(c,localizar_por_tag(c,TAG,paginas=10),TAG)
    root.mkdir(parents=True,exist_ok=False)
    for n in ('filme.mp4','props.json','plano.json','status.json','qa-tela-e414.json','qa-deterministico.json'):
        t.baixar(n,root/n)
    q=read(root/'status.json');p=read(root/'props.json');screen=read(root/'qa-tela-e414.json')
    if (q.get('status')!='SILENT_VISUAL_DIAGNOSTIC_REJECTED' or q.get('publish') is not False
        or q.get('voice') is not False or p.get('private_review_only') is not True or p.get('preview') is not True
        or sha(root/'filme.mp4')!=VIDEO_SHA or sha(root/'props.json')!=PROPS_SHA
        or q.get('video_sha256')!=VIDEO_SHA or q.get('props_sha256')!=PROPS_SHA
        or sha(root/'qa-tela-e414.json')!=q.get('screen_sha256') or sha(root/'qa-deterministico.json')!=q.get('deterministic_sha256')
        or screen.get('video_sha256')!=VIDEO_SHA or screen.get('props_sha256')!=PROPS_SHA):
        raise ValueError('E417_SOURCE_BINDING')
    return p,q,screen

def safe_geometry(envelope,*,native=False):
    """Union of RGB maxima over EVERY decoded frame, not sampled ROI.
    Only remove near-black outside the union, with 24 px extra safety.
    Never split real footage crossing the technical bottom lane.
    """
    if envelope.shape!=(H,W):raise ValueError('E417_ENVELOPE')
    if np.any(envelope[USE-16:USE+16]>BLACK):return None,'CONTENT_CROSSES_BOUNDARY'
    ys,xs=np.nonzero(envelope[:USE]>BLACK)
    if not len(xs):return None,'EMPTY_SOURCE'
    l=max(0,int(xs.min())-MARGIN)//2*2
    t=max(0,int(ys.min())-MARGIN)//2*2
    r=min(W,(int(xs.max())+1+MARGIN+1)//2*2)
    b=min(USE,(int(ys.max())+1+MARGIN+1)//2*2)
    if np.any(envelope[:t]>BLACK) or np.any(envelope[b:USE]>BLACK) or np.any(envelope[t:b,:l]>BLACK) or np.any(envelope[t:b,r:]>BLACK):
        raise ValueError('E417_NONEMPTY_CROP')
    cw,ch=r-l,b-t
    if cw<160 or ch<160:return None,'TINY_CONTENT'
    z=min(W/cw,USE/ch,1.65 if native else 1.25)
    dw,dh=int(cw*z)//2*2,int(ch*z)//2*2
    x,y=(W-dw)//4*2,(USE-dh)//4*2
    old_center=(t+b)/2;new_center=y+dh/2
    gain=dh-ch
    if gain<60 and abs(old_center-USE/2)-abs(new_center-USE/2)<55:
        return None,'NO_MATERIAL_IMPROVEMENT'
    return {'crop':[l,t,r,b],'dest':[x,y,x+dw,y+dh],'scale':round(z,5),
            'height_gain_px':gain,'center_before_px':old_center,'center_after_px':new_center,
            'max_excluded_rgb':BLACK,'margin_px':MARGIN},'SAFE_BLANK_BORDER_ONLY'

def envelopes(video,shots):
    """Single full-resolution decode; build union only for the failed shots.
    Bounded memory: one RGB frame and one uint8 envelope per affected shot.
    """
    rows=sorted(shots,key=lambda s:s['start'])
    ranges=[(round(s['start']*30),round(s['end']*30),s['id']) for s in rows]
    out={i:np.zeros((H,W),np.uint8) for _,_,i in ranges}
    expr='+'.join(f'between(n,{a},{b-1})' for a,b,_ in ranges)
    cmd=['ffmpeg','-v','error','-nostdin','-threads','2','-i',str(video),'-an','-vf','select='+expr.replace(',','\\,'),'-fps_mode','vfr','-pix_fmt','rgb24','-f','rawvideo','pipe:1']
    unit=W*H*3
    proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    try:
        for a,b,i in ranges:
            for _ in range(a,b):
                raw=proc.stdout.read(unit)
                if len(raw)!=unit:raise ValueError('E417_DECODE_SHORT')
                im=np.frombuffer(raw,np.uint8).reshape(H,W,3)
                np.maximum(out[i],im.max(axis=2),out=out[i])
        if proc.stdout.read(1):raise ValueError('E417_DECODE_EXTRA')
        if proc.wait(timeout=30):raise ValueError('E417_DECODE_FAILED')
    finally:
        if proc.poll() is None:proc.kill();proc.wait()
        proc.stdout.close()
    return out

def filtergraph(shots,fixes):
    """Keep exact shot times and footer pixels. Non-target shots use no transform.
    Encode once from the archived master; no repeated Remotion render.
    """
    rows=MC.timeline(shots)
    if set(fixes)-{r[0] for r in rows}:raise ValueError('E418_UNKNOWN_FIX')
    n=len(rows);parts=['[0:v]split='+str(n)+''.join(f'[s{i}]' for i in range(n))]
    for i,(key,a,b) in enumerate(rows):
        s=shots[i]
        base=f'[s{i}]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS'
        if s['id'] not in fixes:parts.append(base+f',{MC.NORMALIZE}[o{i}]');continue
        g=fixes[s['id']];l,t,r,bt=g['crop'];x,y,rr,bb=g['dest']
        parts.extend([base+f',split=2[u{i}][f{i}]',
          f'[u{i}]crop={r-l}:{bt-t}:{l}:{t},scale={rr-x}:{bb-y}:flags=lanczos,pad={W}:{USE}:{x}:{y}:black[top{i}]',
          f'[f{i}]crop={W}:{H-USE}:0:{USE}[foot{i}]',f'[top{i}][foot{i}]vstack=inputs=2,{MC.NORMALIZE}[o{i}]'])
    parts.append(MC.concat_tail([f'[o{i}]' for i in range(n)]))
    return ';'.join(parts)

def raw_metrics(video,props):
    from scripts.e414_inspetor_tela import _decode_once,faixas
    frames,ts=_decode_once(video,props['duracao']);out={}
    for s in props['shots']:
        ids=np.flatnonzero((ts>=s['start'])&(ts<s['end']))
        v=[faixas(frames[i]) for i in ids]
        if not v:raise ValueError('E417_METRIC_EMPTY')
        out[s['id']]={'empty':round(float(np.mean([a+b for a,b in v])),4),
                      'off_center':round(float(np.mean([abs(a-b)/2 for a,b in v])),4)}
    return out

def run(root):
    from scripts.e416_hydro_visual import verify_video
    from scripts import e414_inspetor_tela as I,qa_deterministico_e405 as D
    from scripts.e411_silent_reflow import sample_reel
    from PIL import Image,ImageDraw
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    src=root/'original';p,q,screen=recover(src)
    bad={r['id'] for r in screen['cenas'] if r['erros']}
    shots=p['shots'];targets=[s for s in shots if s['id'] in bad]
    if not targets or len(targets)!=len(bad):raise ValueError('E417_TARGET_IDS')
    frame_count=MC.timeline(shots,p['duracao'])[-1][2]
    source_receipt=MC.verify(src/'filme.mp4',frame_count,strict_sar=False,archive_only=True)
    write(root/'source-media-contract.json',source_receipt)
    base=raw_metrics(src/'filme.mp4',p)
    env=envelopes(src/'filme.mp4',targets);fixes={};rows=[]
    for s in targets:
        g,reason=safe_geometry(env[s['id']],native=s['type']=='animation_clip')
        if g:fixes[s['id']]=g
        t=s.get('documentary_tela_e414') or {}
        row={'id':s['id'],'kind':s['type'],'source_dimensions':s.get('source_dimensions') or t.get('dims'),
             'camera_mode':t.get('modo'),'camera':t.get('camera'),'original_errors':next(r['erros'] for r in screen['cenas'] if r['id']==s['id']),
             'before':base[s['id']],'geometry':g,'reason':reason}
        rows.append(row);print('E417_TARGET',json.dumps(row,ensure_ascii=False),flush=True)
    status={'publish':False,'voice':False,'coverage_credit':False,'semantic_review':'PENDING','human_approval':'PENDING',
            'source_video_sha256':VIDEO_SHA,'source_props_sha256':PROPS_SHA,'duration_s':p['duracao'],
            'target_scenes':len(targets),'untouched_scenes':len(shots)-len(fixes),'rows':rows,'cost_usd':0}
    if not fixes:
        status.update(status='NO_SAFE_RASTER_CORRECTION',changed_scenes=0);write(root/'status.json',status);return
    status.update(status='ENCODING_PRIVATE_DIAGNOSTIC',changed_scenes=len(fixes),approved=False)
    write(root/'status.json',status)
    candidate=root/'candidate.mp4'
    temp=root/'candidate.part.mp4'
    f=root/'filtergraph.txt';f.write_text(filtergraph(shots,fixes))
    try:
        receipt=MC.encode_atomic(['ffmpeg','-v','error','-nostdin','-threads','2','-i',str(src/'filme.mp4'),'-filter_complex_threads','2','-filter_complex_script',str(f),'-map','[out]','-an','-c:v','libx264','-preset','fast','-crf','16','-pix_fmt','yuv420p','-r','30','-fps_mode','cfr','-movflags','+faststart',str(temp)],temp,candidate,frame_count)
        write(root/'media-contract.json',receipt)
    except Exception as exc:
        temp.unlink(missing_ok=True)
        status.update(status='ENCODE_OR_CONTRACT_FAILED',error_class=type(exc).__name__)
        write(root/'status.json',status)
        raise
    status.update(status='ENCODE_VERIFIED_INSPECTING',candidate_sha256=sha(candidate))
    write(root/'status.json',status)
    after=raw_metrics(candidate,p)
    # Same raw pixel metric before/after, and keep original canonical camera
    # inspection independent. Never issue a new canonical props/approval.
    for row in rows:
        row['after']=after[row['id']]
        row['pixel_gain']=round(row['before']['empty']-row['after']['empty'],4)
    d=D.analisar(D.decodificar(candidate),p)
    d.update(video_sha256=sha(candidate),props_sha256=PROPS_SHA)
    write(root/'qa-deterministico.json',d)
    check=I.inspecionar(p,candidate);check.update(video_sha256=sha(candidate),props_sha256=PROPS_SHA)
    write(root/'qa-original-camera.json',check)
    mid=[round((s['start']+s['end'])*15) for s in targets]
    old=sample_reel(src/'filme.mp4',mid,root/'before-frames');new=sample_reel(candidate,mid,root/'after-frames')
    sheet=Image.new('RGB',(540,510*len(mid)),(22,24,28));dr=ImageDraw.Draw(sheet)
    for k,(s,m) in enumerate(zip(targets,mid)):
        y=k*510;dr.text((8,y+5),s['id']+'  ANTES / DEPOIS',fill='white')
        sheet.paste(old[m],(0,y+25));sheet.paste(new[m],(270,y+25))
    sheet.save(root/'comparacao.jpg',quality=90)
    status.update(status='PRIVATE_RASTER_DIAGNOSTIC_ONLY',changed_scenes=len(fixes),
        candidate_sha256=sha(candidate),deterministic_status=d['status'],original_camera_status='PASS' if check['aprovada'] else 'FAIL',
        remaining_errors=[{'id':r['id'],'errors':r['erros']} for r in check['cenas'] if r['erros']],
        improved_scenes=sum(r.get('pixel_gain',0)>.02 for r in rows),approved=False)
    write(root/'status.json',status)
    print('E417_RESULT',json.dumps({k:v for k,v in status.items() if k!='rows'},ensure_ascii=False),flush=True)

if __name__=='__main__':run(sys.argv[1])
