"""E409 private diagnostic excerpt of the authenticated, quarantined ninth cut.

No replanning, provider calls, new voice, publication or canonical gate override.
The existing compositor renders only a contiguous 450–600-frame excerpt.
A result is strictly a review candidate, NOT an admitted production.
"""
import json, os, re, subprocess, sys, time
from pathlib import Path
from scripts import ensaio_pos_voz_e407 as E
from scripts.prova_visual_preservada_e408 import offline_env
ROOT=E.ROOT
OUT=ROOT/'stage_documental/e409-art-preview'
REF='refs/heads/chatgpt-e409-direcao-artistica-20261214'
RUN=48637421190
COMMIT='33a6ceeb21a3'
CASE='tibete_avioes'
CINEMA=os.environ.get('E409_PREVIEW_STYLE')=='cinema'
REQUEST=ROOT/'docs/arquitetura/execucoes'/('E409_PREVIA_ARTISTICA_20261214_2.json' if CINEMA else 'E409_PREVIA_ARTISTICA_20261214_1.json')
EXPECTED={'schema':'coringa.e409.art_preview.request.v1','source_run':RUN,'source_commit':COMMIT,
          'case':CASE,'publish':False,'new_voice':False,'new_acquisition':False,'max_frames':600,
          'purpose':'PRIVATE_DIAGNOSTIC_EXCERPT'}
if CINEMA:EXPECTED.update(style='E409_CINEMA_PRIVATE')
def read(p):return json.loads(p.read_text())
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2))
def guard():
    if os.environ.get('GITHUB_REF')!=REF or read(REQUEST)!=EXPECTED:raise ValueError('E409-PREVIEW-SCOPE')
def restore():
    guard()
    from scripts.qa_recuperar_cofre_e405 import LeituraExata,C
    meta=LeituraExata().get('/repos/'+C.REPO)
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('COFRE_PRIVADO_NAO_CONFIRMADO')
    _,stat=E.restaurar_imutavel(CASE,RUN,COMMIT)
    OUT.mkdir(parents=True,exist_ok=True)
    write(OUT/'restore.json',stat)
    print('E409 authenticated restore complete',flush=True)
def select_range(p):
    shots=p['shots']; total=round(p['duracao']*30)
    candidates=[]
    for i,s in enumerate(shots):
        lo=round(s['start']*30)
        for j in range(i,len(shots)):
            hi=round(shots[j]['end']*30)
            if hi-lo>600:break
            if hi-lo<450 or lo<0 or hi>total:continue
            segment=shots[i:j+1]
            if any(round(a['end']*30)!=round(b['start']*30) for a,b in zip(segment,segment[1:])):continue
            if any(a.get('type') not in ('photo','video','atlas_map','animation_clip') or not a.get('asset') for a in segment):continue
            caps=[c for c in p['documentary_captions'] if c['start']<hi/30 and c['end']>lo/30]
            if not caps:continue
            # Prefer a useful motion + framing test, not the already-blocked opening.
            detail=sum(bool(a.get('documentary_detail_roi') or a.get('documentary_static_reveal') or a.get('documentary_observed_focus') or a.get('documentary_explanatory_focus')) for a in segment)
            crop=sum(bool(a.get('photo_crop_preview') or (a.get('documentary_roi_points') and a.get('framing_positions'))) for a in segment)
            video=sum(a['type']=='video' for a in segment)
            unique=len({a.get('asset') for a in segment})
            single=sum(sum(w.get('hl') is True for w in c['words'])==1 for c in caps)
            score=(detail>0,detail,crop,video>0,unique,single,-abs((hi-lo)-525),-lo)
            candidates.append((score,lo,hi,segment,{'detail_candidates':detail,'crop_candidates':crop,'video_scenes':video,'single_highlight_groups':single}))
    if not candidates:raise ValueError('E409-NO-BOUNDED-EXCERPT')
    _,lo,hi,segment,features=max(candidates,key=lambda x:x[0])
    return lo,hi,segment,features
def prove():
    guard(); OUT.mkdir(parents=True,exist_ok=True)
    summary={'schema':'coringa.e409.art_preview.receipt.v1','publish':False,'authorizes_production':False,
             'source_run':RUN,'source_commit':COMMIT,'scope':'QUARANTINED_OLD_CUT_DIAGNOSTIC',
             'editorial_approval':False,'human_visual_approval':'PENDING','status':'BLOCKED'}
    started=time.monotonic()
    try:
        imut=ROOT/'stage_documental'/f'restaurado-{RUN}'
        m=read(imut/'.manifesto-ensaio.json')
        if (m.get('run_id'),m.get('commit'),m.get('case'))!=(RUN,COMMIT,CASE):raise ValueError('E409-SOURCE-IDENTITY')
        if any(not (imut/k).is_file() or E.sha(imut/k)!=h for k,h in m['arquivos'].items()):raise ValueError('E409-SOURCE-HASH')
        p=read(imut/'props.json')
        if p.get('preview') is not True or p.get('private_review_only') is not True or p.get('documentary_text_probe') is not True or p.get('documentary_contract_version')!='coringa.aderencia.e405.v1' or p.get('documentary_caption_origin')!='PALAVRAS_MEDIDAS':raise ValueError('E409-PRESERVED-PROPS')
        if not isinstance(p.get('documentary_captions'),list) or not p['documentary_captions']:raise ValueError('E409-MISSING-CAPTIONS')
        voice=p.get('scene_narration_asset','')
        if not re.fullmatch(r'e202/[0-9a-f]{64}\.wav',voice):raise ValueError('E409-VOICE-PATH')
        public=ROOT/'motor4/remotion/public'
        audio=public/voice
        if not audio.is_file() or E.sha(audio)!=audio.stem:raise ValueError('E409-VOICE-HASH')
        lo,hi,segment,features=select_range(p)
        for s in segment:
            name=s.get('asset','')
            file=(public/name).resolve()
            if not name or not file.is_relative_to(public.resolve()) or not file.is_file():raise ValueError('E409-MEDIA-MISSING')
        # Original props and full timeline preserved, renderMedia frameRange only.
        # Never mark original gate eligible; never run production render/dispatch.
        if CINEMA:
            from src.v4.formatos.legenda_cinematografica_e409 import anexar_tempos
            narration=read(imut/'narracao.json')
            if narration.get('audio_sha256')!=E.sha(audio) or narration.get('publish') is not False:
                raise ValueError('E409-VOICE-MEASUREMENT-BINDING')
            case=read(imut/'revisao.json')['case']
            context={'titulo':case.get('tema'),'narracao':{'fatos':case.get('fatos',[])}}
            p['documentary_captions']=anexar_tempos(p['documentary_captions'],narration['words'],p['duracao'],context)
            for shot in p['shots']:shot['documentary_cinema_style']=True
            write(OUT/'props.json',p)
            summary.update(style='E409_CINEMA_PRIVATE',word_sync='BOUND_TO_PRESERVED_VOICE',preview_props_sha256=E.sha(OUT/'props.json'))
        else:
            (OUT/'props.json').write_bytes((imut/'props.json').read_bytes())
        write(OUT/'range.json',{'publish':False,'from':lo,'to':hi-1})
        summary.update(range_frames=[lo,hi-1],duration_s=(hi-lo)/30,scene_count=len(segment),features=features,
                       source_props_sha256=E.sha(imut/'props.json'),source_voice_sha256=E.sha(audio),
                       altitude_component_included=False)
        env=offline_env();env['CORINGA_PRIVATE_FRAME_RANGE']='1'
        result=subprocess.run(['node','scripts/qa_clean_compositor_e4022.mjs',str(OUT),'candidate.mp4','0.5'],
                              cwd=ROOT/'motor4',env=env,capture_output=True,text=True,timeout=1200)
        (OUT/'renderer-diagnostic.txt').write_text((result.stdout+'\n'+result.stderr)[-30000:])
        if result.returncode:raise ValueError('E409-EXCERPT-RENDER')
        movie=OUT/'candidate.mp4'
        probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(movie)],env=env))
        v=next(x for x in probe['streams'] if x['codec_type']=='video')
        a=next(x for x in probe['streams'] if x['codec_type']=='audio')
        if (v['width'],v['height'])!=(540,960) or abs(float(probe['format']['duration'])-(hi-lo)/30)>.16:raise ValueError('E409-EXCERPT-DURATION')
        if abs(float(a.get('duration',probe['format']['duration']))-(hi-lo)/30)>.2:raise ValueError('E409-EXCERPT-AUDIO-DURATION')
        if int(v.get('nb_frames',hi-lo))!=hi-lo:raise ValueError('E409-EXCERPT-FRAMES')
        write(OUT/'probe.json',probe)
        if CINEMA:
            from src.v4.formatos.portao_visual_e408 import avaliar
            # Geometry from actual browser receipts. This is a diagnostic;
            # never declare editorial approval or use it to clear quarantine.
            rows=read(OUT/'text-probe.json')
            identity=read(imut/'identidade-documental.json')
            selected={s['id'] for s in segment}
            import numpy as np
            decoded=subprocess.check_output(['ffmpeg','-v','error','-i',str(movie),'-an','-vf','scale=108:192','-pix_fmt','rgb24','-f','rawvideo','-'],env=env)
            frames=np.frombuffer(decoded,dtype=np.uint8).reshape((-1,192,108,3))
            if len(frames)!=hi-lo:raise ValueError('E409-PIXEL-COUNT')
            samples=[]
            for shot in segment:
                start=round(shot['start']*30)-lo;end=round(shot['end']*30)-lo
                for ix in range(start,end,15):
                    samples.append({'shot':shot['id'],'near_black_fraction':float((frames[ix].max(axis=2)<=18).mean())})
            check=avaliar({**p,'shots':segment},identity,[r for r in rows if r.get('shot') in selected],samples)
            check['pixel_samples']=samples
            write(OUT/'e409-visual-repair.json',check)
            summary.update(geometry_ok=check['ok'],repair_requests=len(check['repair_requests']))
        # A private contact sheet and existing layout receipts for human diagnosis.
        subprocess.run(['ffmpeg','-v','error','-y','-i',str(movie),'-vf','fps=1/2,scale=216:384,tile=5x2','-frames:v','1',str(OUT/'contact.jpg')],env=env,check=True,capture_output=True)
        summary.update(status='RENDERED_DIAGNOSTIC_ONLY',video_sha256=E.sha(movie),audio_stream=True,dimensions=[540,960])
    except Exception as exc:
        summary['reason']=str(exc) if isinstance(exc,ValueError) and re.fullmatch(r'E409-[A-Z-]+',str(exc)) else type(exc).__name__
        # A failed candidate must not be offered as a valid excerpt.
        (OUT/'candidate.mp4').unlink(missing_ok=True)
        raise RuntimeError(summary['reason']) from None
    finally:
        summary['elapsed_s']=round(time.monotonic()-started,1)
        write(OUT/'preview-summary.json',summary)
        import zipfile
        with zipfile.ZipFile(OUT/'e409-review.zip','w',zipfile.ZIP_DEFLATED) as z:
            for n in ('preview-summary.json','restore.json','props.json','range.json','probe.json','contact.jpg','renderer-diagnostic.txt','text-probe.json','detail-probe.json','chart-probe.json','chart-context-probe.json','e409-visual-repair.json'):
                if (OUT/n).is_file():z.write(OUT/n,n)
        print('E409 excerpt status:',summary['status'],'seconds:',summary.get('duration_s'),'features:',summary.get('features'),flush=True)
if __name__=='__main__':
    if sys.argv[1:]==['restore']:restore()
    elif sys.argv[1:]==['prove']:prove()
    else:raise SystemExit(2)
