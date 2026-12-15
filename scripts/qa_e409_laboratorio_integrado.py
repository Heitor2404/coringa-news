"""One integrated private E409 laboratory, never an integral publication.
Reuse the same authenticated snapshot; replan once; inspect only the new cut.
A blocked map or scene remains an explicit blocker, not a passed result.
"""
import json,os,shutil,subprocess,sys,zipfile
from pathlib import Path
from scripts import ensaio_pos_voz_e407 as E
from scripts import prova_visual_preservada_e408 as V
from scripts import qa_e409_instalacao_real as M
from src.v4.formatos import ponte_mapa_atlas as B
ROOT=E.ROOT
OUT=ROOT/'stage_documental/e409-integrated-lab'
REF='refs/heads/chatgpt-e409-integracao-20261214'

# These are the exact previously approved review archive and the map proof
# from the preceding laboratory; neither is a new acquisition.
INPUT=ROOT/'stage_documental/e409-replay-input'
MAP_TAG='review-e409-integrated-lab-49415356567-1'
MAP_FILES=('map-summary.json','delivery.json','mapa.mp4','comprovante_atlas.json','planejamento.json','contact.jpg')

def restore_map_archive(archive):
    M.OUT.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        for name in MAP_FILES:
            key='e409-local-map/'+name
            infos=[i for i in z.infolist() if i.filename==key]
            if len(infos)!=1 or not 0<infos[0].file_size<=30_000_000:
                raise ValueError('E409-REPLAY-MAP-MEMBER')
            (M.OUT/name).write_bytes(z.read(infos[0]))
    s=V.read(M.OUT/'map-summary.json')
    d=V.read(M.OUT/'delivery.json')
    if (s.get('source_run')!=M.RUN or s.get('publish') is not False
            or s.get('authorizes_production') is not False
            or s.get('status')!='RENDERED_DIAGNOSTIC_ONLY'
            or s.get('camera_zoom',0)<12
            or s.get('need_id')!=d.get('necessidade_id')
            or s.get('video_sha256')!=d.get('expected_sha256')
            or E.sha(M.OUT/'mapa.mp4')!=s.get('video_sha256')):
        raise ValueError('E409-REPLAY-MAP-SCOPE')

CLEAN_MAP_TAG='review-e409-local-map-49423894256-1'
CLEAN_MAP_RELEASE=482469807
CLEAN_MAP_SHA='f500902ef0ee014fbd7c2eb8408760237ad87c45cd23666b092d9c95c6bae8d5'
CLEAN_FILES=('map-summary.json','mapa.mp4','comprovante_atlas.json','planejamento.json','contact.jpg')

def bind_clean_map(old_summary, old_delivery, old_plan, summary, proof, plan, sha):
    """Re-bind the revised native clip ONLY to the same authenticated need.
    The standalone map release omitted delivery.json; no invented facts or
    obligation metadata are permitted. No human approval inferred.
    """
    from src.v4.formatos.escala_cartografica_e409 import validar_camera
    review=plan.get('review') or {}
    prior=old_plan.get('review') or {}
    if (summary.get('source_run')!=M.RUN or summary.get('publish') is not False
            or summary.get('authorizes_production') is not False
            or summary.get('status')!='RENDERED_DIAGNOSTIC_ONLY'
            or summary.get('facility_clean_layout') is not True
            or summary.get('need_id')!=old_summary.get('need_id')
            or summary.get('need_id')!=old_delivery.get('necessidade_id')
            or summary.get('video_sha256')!=sha or proof.get('video_sha256')!=sha
            or proof.get('facility_clean_layout') is not True
            or proof.get('editorial_title_baked') is not False
            or summary.get('camera_zoom',0)<12 or plan.get('publish') is not False):
        raise ValueError('E409-CLEAN-MAP-BINDING')
    if (review!=prior or not review or review.get('publish') is not False
            or review.get('case_id')!=M.CASE
            or review.get('need_id')!=old_delivery.get('necessidade_id')
            or review.get('fatos')!=old_delivery.get('fatos')
            or review.get('mostrar')!=old_delivery.get('mostrar')
            or plan.get('camera')!=old_plan.get('camera')
            or summary.get('camera_zoom')!=plan['camera'].get('zoom_fim')):
        raise ValueError('E409-CLEAN-MAP-OBLIGATION')
    validar_camera(review,plan['camera'],plan['rasters'])
    if (proof.get('facility_detail')!={**review['facility_detail'],'camera_final_zoom':summary['camera_zoom']}
            or proof.get('coordinate_receipt')!=review.get('coordinate_receipt')):
        raise ValueError('E409-CLEAN-MAP-RECEIPT')
    return {**old_delivery,'expected_sha256':sha}

LOCATOR_MAP_TAG='review-e409-local-map-49426154630-1'
LOCATOR_MAP_RELEASE=482480417
LOCATOR_MAP_SHA='be0bb201b315c1f2970742118c07b57590a26b046a7cc3c18d33eb1c6c1e3fd8'

def restore_clean_map(client, release, *, locator=False):
    expected_id,tag,expected_sha=(LOCATOR_MAP_RELEASE,LOCATOR_MAP_TAG,LOCATOR_MAP_SHA) if locator else (CLEAN_MAP_RELEASE,CLEAN_MAP_TAG,CLEAN_MAP_SHA)
    if (release.get('id')!=expected_id or release.get('draft') is not True
            or release.get('tag_name')!=tag):
        raise ValueError('E409-CLEAN-MAP-RELEASE')
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        files=CLEAN_FILES+('delivery.json','props_atlas_formato.json') if locator else CLEAN_FILES
        for name in files:
            assets=[a for a in release.get('assets',[]) if a.get('name')==name]
            if len(assets)!=1 or type(assets[0].get('size')) is not int or not 0<assets[0]['size']<=30_000_000:
                raise ValueError('E409-CLEAN-MAP-ASSET')
            client.asset(assets[0],root/name)
        sha=E.sha(root/'mapa.mp4')
        if sha!=expected_sha:raise ValueError('E409-CLEAN-MAP-SHA')
        d=bind_clean_map(V.read(M.OUT/'map-summary.json'),V.read(M.OUT/'delivery.json'),
                         V.read(M.OUT/'planejamento.json'),V.read(root/'map-summary.json'),
                         V.read(root/'comprovante_atlas.json'),V.read(root/'planejamento.json'),sha)
        if locator:
            summary=V.read(root/'map-summary.json');proof=V.read(root/'comprovante_atlas.json')
            r=proof.get('facility_locator_receipt') or {}
            p=V.read(root/'props_atlas_formato.json')
            if (r.get('style')!='PERIPHERAL_FINE_LEADER' or r.get('frames_checked')!=150
                    or r.get('min_gap_to_roi_px',0)<20 or summary.get('facility_locator')!=r
                    or E.sha(root/'props_atlas_formato.json')!=proof.get('props_sha256')
                    or p.get('rotulos') or p.get('camadas') or not p.get('facility_locator')):
                raise ValueError('E409-LOCATOR-RECEIPT')
            current=V.read(root/'delivery.json')
            if any(current.get(k)!=d.get(k) for k in ('necessidade_id','fatos','mostrar','origem','expected_sha256')):
                raise ValueError('E409-LOCATOR-DELIVERY')
        for name in CLEAN_FILES:shutil.copyfile(root/name,M.OUT/name)
        V.write(M.OUT/'delivery.json',d)

def restore_inputs(*, locator=False):
    """Credential-bound restoration only. The planner runs in a later step."""
    import tempfile,time
    from scripts import cofre_release_resiliente as C
    from scripts.qa_recuperar_cofre_e405 import LeituraExata
    from scripts import replay_recuperacao_e408 as R
    M.guard()
    C.confirmar_cofre(C.invoke,time.sleep)
    imut=ROOT/'stage_documental'/f'restaurado-{M.RUN}'
    original=imut/'revisao.json'
    manifest=V.read(imut/'.manifesto-ensaio.json')
    if E.sha(original)!=manifest['arquivos']['revisao.json']:
        raise ValueError('E409-REPLAY-ORIGINAL')
    recovered,_,_=R.load_archive()
    report,changed=R.import_reviews(V.read(original),recovered)
    if changed!=15:raise ValueError('E409-REPLAY-REVIEW-COUNT')
    INPUT.mkdir(parents=True,exist_ok=True)
    V.write(INPUT/'revisao.json',report)
    V.write(INPUT/'receipt.json',{'source_run':M.RUN,'recovery_run':48867792174,'publish':False,
        'original_sha256':E.sha(original),'report_sha256':E.sha(INPUT/'revisao.json'),'changed_candidates':changed})
    rel=C.exact_release(MAP_TAG,C.invoke,time.sleep)
    if not rel or rel.get('draft') is not True or rel.get('tag_name')!=MAP_TAG:
        raise ValueError('E409-REPLAY-MAP-RELEASE')
    assets=[a for a in rel.get('assets',[]) if a.get('name')=='e409-integrated-review.zip']
    if len(assets)!=1 or type(assets[0].get('size')) is not int or not 0<assets[0]['size']<=150_000_000:
        raise ValueError('E409-REPLAY-MAP-ASSET')
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'proof.zip'
        LeituraExata().asset(assets[0],p)
        restore_map_archive(p)
    clean=C.exact_release(LOCATOR_MAP_TAG if locator else CLEAN_MAP_TAG,C.invoke,time.sleep)
    if not clean:raise ValueError('E409-CLEAN-MAP-NOT-FOUND')
    restore_clean_map(LeituraExata(),clean,locator=locator)
    print('E409 restored 15 previously reviewed candidates and exact clean local map; no new acquisition',flush=True)

def apply_restored_reviews(stage):
    receipt=V.read(INPUT/'receipt.json')
    if (receipt.get('source_run')!=M.RUN or receipt.get('recovery_run')!=48867792174
            or receipt.get('publish') is not False or receipt.get('changed_candidates')!=15
            or receipt.get('original_sha256')!=E.sha(stage/'revisao.json')
            or receipt.get('report_sha256')!=E.sha(INPUT/'revisao.json')):
        raise ValueError('E409-REPLAY-RECEIPT')
    shutil.copyfile(INPUT/'revisao.json',stage/'revisao.json')
    return receipt

def compact_rejections(g):
    from collections import Counter
    from scripts.diagnostico_detalhado_e408 import brief_ids,REJECT
    needs,units,_=brief_ids()
    allowed=REJECT|{'E409-AREA-DE-EVIDENCIA-INSUFICIENTE','REPETICAO_SEMANTICA',
                     'RESERVA_SEM_REVISAO_REVALIDADA','JANELA_ACAO_COM_CORTE',
                     'JANELA_REPETIDA_OU_MESMO_FATO_SEM_ACAO_DISTINTA'}
    result={}
    for row in g.get('tentativas_registro',[]):
        i=row.get('id')
        if i not in needs:continue
        counts=Counter()
        for attempt in row.get('attempts',[]):
            for reason in attempt.get('reasons',[]):
                code=reason.get('motivo')
                counts[code if isinstance(code,str) and code in allowed else 'OTHER']+=1
        if counts:result[i]=dict(counts)
    return result

def main(*, extra=None):
    if os.getenv('GITHUB_REF')!=REF:raise ValueError('E409-LAB-REF')
    OUT.mkdir(parents=True,exist_ok=True)
    V.OUT=OUT
    env=V.offline_env()
    env.pop('CORINGA_E409_LAB_CONDICIONAL',None)
    summary={'publish':False,'authorizes_film':False,'source_run':M.RUN,'human_approval':'PENDING','status':'BLOCKED'}
    try:
        imut=ROOT/'stage_documental'/f'restaurado-{M.RUN}'
        manifest=V.read(imut/'.manifesto-ensaio.json')
        if (manifest.get('run_id'),manifest.get('commit'),manifest.get('case'))!=(M.RUN,M.COMMIT,M.CASE):raise ValueError('E409-LAB-SOURCE')
        if any(not (imut/k).is_file() or E.sha(imut/k)!=h for k,h in manifest['arquivos'].items()):raise ValueError('E409-LAB-HASH')
        stage=E.preparar_trabalho(imut)
        summary['reviews_reused']=apply_restored_reviews(stage)['changed_candidates']
        if extra is not None:summary['directed_recovery']=extra(stage)
        # A new map enters the working copy only through its exact proof.
        # Otherwise retain the old map solely for diagnostics and report it.
        map_summary=M.OUT/'map-summary.json'
        summary['map']=V.read(map_summary) if map_summary.is_file() else {'status':'NOT_EVALUATED'}
        if summary['map'].get('status')=='RENDERED_DIAGNOSTIC_ONLY':
            delivery=V.read(M.OUT/'delivery.json')
            dest=Path('stage_atlas/e409-local-map')/delivery['necessidade_id']
            dest.mkdir(parents=True,exist_ok=True)
            for name in ('mapa.mp4','comprovante_atlas.json','planejamento.json'):
                shutil.copyfile(M.OUT/name,dest/name)
            delivery.update(local_source=str(dest/'mapa.mp4'),atlas_proof=str(dest/'comprovante_atlas.json'))
            if B.validar_comprovante(delivery):raise ValueError('E409-LAB-MAP-PROOF')
            target=stage/'entregas_verificadas.json'
            ent=V.read(target);old=(ent.get('atlas') or {}).get(delivery['necessidade_id'])
            if not old or any(old.get(k)!=delivery.get(k) for k in ('necessidade_id','fatos','mostrar')):raise ValueError('E409-LAB-MAP-OBLIGATION')
            ent['atlas'][delivery['necessidade_id']]=delivery
            V.write(target,ent)
            summary['map_integrated']=True
        else:summary['map_integrated']=False
        for _,name,_ in E.ETAPAS:
            (stage/name).unlink(missing_ok=True)
        dm=stage/'voz-preservada'/'duracoes-medidas-e407.json'
        if dm.is_file():env['CORINGA_E407_DURACOES_MEDIDAS']=str(dm)
        r=subprocess.run([sys.executable,'-m','scripts.qa_documentario_integral_e254',str(stage),'--ensaio-pos-voz'],cwd=ROOT,env=env,capture_output=True,text=True,timeout=1500)
        (OUT/'planner-diagnostic.txt').write_text((r.stdout+'\n'+r.stderr)[-30000:])
        g=V.read(stage/'integral.json') if (stage/'integral.json').is_file() else {}
        V.capture(stage,'replan')
        summary['candidate_rejections']=compact_rejections(g)
        from scripts.diagnostico_detalhado_e408 import compactar
        audit=V.read(stage/'plano-adaptativo-e405.json') if (stage/'plano-adaptativo-e405.json').is_file() else {}
        gaps=V.read(stage/'lacunas-recuperacao-e405.json') if (stage/'lacunas-recuperacao-e405.json').is_file() else {}
        summary['unit_diagnostic']=compactar(audit,gaps,g,{}, {})
        print('E409 strict unit diagnostic:',json.dumps(summary['unit_diagnostic'],ensure_ascii=True),flush=True)
        summary['replan']={'exit':r.returncode,'reason':g.get('motivo'),'capacity_s':g.get('capacidade_s'),'conditional':g.get('condicional'),'measurement':g.get('medicao'),'props_generated':(stage/'props.json').is_file()}
        if r.returncode==0 and (stage/'props.json').is_file() and g.get('ensaio_pos_voz') is True and g.get('condicional') is False and g.get('medicao')=='PALAVRAS_MEDIDAS':
            summary['new_cut']=V.stills(stage,'replan',env)
            summary['status']='LAB_GEOMETRY_PASS' if summary['new_cut']['status']=='GEOMETRY_PASS' and summary['map_integrated'] else 'LAB_BLOCKED'
        else:summary['new_cut']={'status':'NOT_ELIGIBLE'}
        print('E409 rejection counts:',json.dumps(summary['candidate_rejections'],ensure_ascii=True),flush=True)
        # Exact reasons and assets stay private. No conditional passage.
    except Exception as exc:
        summary['error']=type(exc).__name__+':'+str(exc)[:160]
        raise
    finally:
        V.write(OUT/'lab-summary.json',summary)
        with zipfile.ZipFile(OUT/'e409-integrated-review.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
            for folder in (OUT,M.OUT):
                for p in folder.rglob('*'):
                    if p.is_file() and p.suffix!='.zip':z.write(p,str(folder.name)+'/'+str(p.relative_to(folder)))
        print('E409 integrated lab:',summary['status'],'map:',summary.get('map',{}).get('status'),'replan:',summary.get('replan'),flush=True)
if __name__=='__main__':
    if sys.argv[1:]==['restore-inputs']:restore_inputs()
    elif not sys.argv[1:]:main()
    else:raise SystemExit(2)
