"""Single actual-media facility map proof, not a documentary production.

Restore the old authenticated geographic review, then use the same ATLAS
renderer with the local-scale camera. Public licensed raster QA has a hard
request/byte/time cap. No provider/voice/Telegram/publication.
"""
import json,os,sys,shutil,subprocess
from pathlib import Path
from scripts import ensaio_pos_voz_e407 as E
from scripts.prova_visual_preservada_e408 import offline_env
from src.v4.formatos.escala_cartografica_e409 import detalhe
REF='refs/heads/chatgpt-e409-integracao-20261214'
RUN=48637421190
COMMIT='33a6ceeb21a3'
CASE='tibete_avioes'
OUT=E.ROOT/'stage_documental/e409-local-map'
def read(p):return json.loads(p.read_text())
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2))
def guard():
    if os.getenv('GITHUB_REF')!=REF:raise ValueError('E409-LOCAL-MAP-REF')
def restore():
    guard()
    from scripts.qa_recuperar_cofre_e405 import LeituraExata,C
    meta=LeituraExata().get('/repos/'+C.REPO)
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('COFRE_PRIVADO_NAO_CONFIRMADO')
    E.restaurar_imutavel(CASE,RUN,COMMIT)
def prove():
    guard();OUT.mkdir(parents=True,exist_ok=True)
    summary={'publish':False,'authorizes_production':False,'status':'BLOCKED','source_run':RUN,'scope':'LOCAL_FACILITY_MAP_QA','visual_approval':'PENDING'}
    try:
        imut=E.ROOT/'stage_documental'/f'restaurado-{RUN}'
        m=read(imut/'.manifesto-ensaio.json')
        if (m['run_id'],m['commit'],m['case'])!=(RUN,COMMIT,CASE):raise ValueError('E409-LOCAL-MAP-SOURCE')
        from scripts.entregas_integral_e405 import review_scope,map_render
        report=read(imut/'revisao.json')
        if E.sha(imut/'revisao.json')!=m['arquivos']['revisao.json']:raise ValueError('E409-LOCAL-MAP-REVIEW-HASH')
        from src.v4.formatos import narrativa_evidencia_e406 as NE
        report=NE.aplicar_derivados(report,NE.ler_derivados(imut))
        needs={n['id']:n for n in report['triagem']}
        candidates={}
        reviews=list(report['case'].get('atlas_reviews') or [])
        plans=list((imut/'_atlas').rglob('planejamento.json'))
        for path in plans:
            if E.sha(path)!=m['arquivos'][path.relative_to(imut).as_posix()]:raise ValueError('E409-LOCAL-MAP-PLAN-HASH')
            review=read(path).get('review')
            if review:reviews.append(review)
        # Older checkpoints may omit the planner's raster metadata. Re-derive
        # only from the preserved verified factual documents, not from a guess.
        factual=imut/'verificacao-factual.json'
        if factual.is_file():
            if E.sha(factual)!=m['arquivos'][factual.name]:raise ValueError('E409-LOCAL-MAP-FACT-HASH')
            from src.v4.formatos.geografia_documental_e406 import resolve
            verification=read(factual)
            for n in needs.values():
                if n.get('necessidade')!='territorio':continue
                if not any(k in str(n.get('sujeito','')).lower() for k in ('lhasa','gonggar')):continue
                v=resolve(n,report['case'],imut,verification)
                if v:reviews.append(v)
        for review in reviews:
            if review.get('need_id') not in needs:continue
            n=needs[review['need_id']]
            new=detalhe(review_scope(n,review,CASE))
            if new.get('facility_detail'):candidates.setdefault(n['id'],[]).append((n,new))
        summary.update(review_count=len(reviews),restored_map_plans=len(plans),
                       facility_need_ids=sorted(candidates))
        if len(candidates)!=1:raise ValueError('E409-LOCAL-MAP-REVIEW-NOT-UNIQUE')
        variants=next(iter(candidates.values()))
        # Reuse the earliest authenticated review; duplicate copies of the
        # same need are not multiple editorial obligations.
        if len({json.dumps(v[1]['atlas']['lonlat']) for v in variants})!=1:
            raise ValueError('E409-LOCAL-MAP-REVIEW-DIVERGENT')
        n,m=variants[0]
        from src.v4.aquisicao_documental import Transporte
        # This is a separate bounded visual QA, not a canonical acquisition
        # attempt or a replacement of the production ledger.
        t=Transporte(max_bytes=48_000_000,max_http=140,max_wait=20,max_elapsed=240)
        # map_render uses the native licensed acquisition and native ATLAS
        # compositor. No synthetic runway geometry, no enlarging old MP4.
        delivery=map_render(n,m,imut,t)
        clip=Path(delivery['local_source']);proof=Path(delivery['atlas_proof'])
        if E.sha(clip)!=delivery['expected_sha256']:raise ValueError('E409-LOCAL-MAP-VIDEO-HASH')
        q=read(proof)
        detail=q.get('facility_detail') or {}
        if detail.get('camera_final_zoom',0)<12:raise ValueError('E409-LOCAL-MAP-SCALE')
        props=read(clip.parent/'props_atlas_formato.json')
        if q.get('facility_clean_layout') is not True or props.get('facility_clean_layout') is not True or props.get('rotulos') or props.get('camadas'):
            raise ValueError('E409-LOCAL-MAP-CALLOUT-NOT-REMOVED')
        locator=q.get('facility_locator_receipt') or {}
        if locator.get('style')!='PERIPHERAL_FINE_LEADER' or locator.get('frames_checked')!=round(m['duration_s']*30) or locator.get('min_gap_to_roi_px',0)<20:
            raise ValueError('E409-LOCAL-MAP-LOCATOR-PROOF')
        summary['facility_clean_layout']=True
        summary['facility_locator']=locator
        shutil.copyfile(clip,OUT/'mapa.mp4')
        shutil.copyfile(proof,OUT/'comprovante_atlas.json')
        shutil.copyfile(clip.parent/'planejamento.json',OUT/'planejamento.json')
        write(OUT/'delivery.json',delivery)
        shutil.copyfile(clip.parent/'props_atlas_formato.json',OUT/'props_atlas_formato.json')
        subprocess.run(['ffmpeg','-v','error','-y','-i',str(clip),'-vf','fps=1,scale=270:480,tile=5x1','-frames:v','1',str(OUT/'contact.jpg')],check=True,capture_output=True)
        summary.update(status='RENDERED_DIAGNOSTIC_ONLY',duration_s=m['duration_s'],camera_zoom=detail['camera_final_zoom'],
                       video_sha256=E.sha(clip),need_id=n['id'])
    except Exception as exc:
        summary['reason']=str(exc)[:120] if isinstance(exc,ValueError) else type(exc).__name__
        raise RuntimeError(summary['reason']) from None
    finally:
        write(OUT/'map-summary.json',summary)
        print('E409 local map:',summary['status'],summary.get('camera_zoom'),flush=True)
if __name__=='__main__':
    if sys.argv[1:]==['restore']:restore()
    elif sys.argv[1:]==['prove']:prove()
    else:raise SystemExit(2)
