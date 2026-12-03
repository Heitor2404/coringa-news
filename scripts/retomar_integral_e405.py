"""Resume exact reviewed originals and ATLAS from a completed private run.
No origin request, no new semantic decision and no transfer between briefs.
"""
import json,re,subprocess,sys,time,shutil
from pathlib import Path
from scripts import cofre_release_resiliente as C,recuperar_checkpoints_documentais as R
from scripts.validar_arquivo_documental import validar
from src.v3 import pacote_biblioteca as PB
from src.v4.formatos import ponte_cobertura_filme as P,ponte_mapa_atlas as M,asset_first_e405 as AF
SOURCE_RUN=47012025120
SOURCE_CASE='estuario'
def write(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def download(tag,asset,dest):
    name=asset['name'];digest=asset.get('digest','')
    if not re.fullmatch(r'(?:revisao\.json|manifesto-revisoes\.jsonl|cm-[a-f0-9]{12}\.zip|mapa\.mp4|comprovante_atlas\.json|planejamento\.json)',name) or not re.fullmatch(r'sha256:[a-f0-9]{64}',digest):raise ValueError('E405-RESUME-ASSET')
    dest.mkdir(parents=True,exist_ok=True)
    subprocess.run(['gh','release','download',tag,'--repo',C.REPO,'--pattern',name,'--dir',str(dest)],check=True,timeout=180)
    p=dest/name
    if not p.is_file() or p.is_symlink() or p.stat().st_size!=asset['size'] or PB.sha(p)!=digest[7:]:raise ValueError('E405-RESUME-BYTES')
    return p
def assets(tag):
    rel=C.exact_release(tag,C.invoke,time.sleep)
    if not rel or rel.get('draft') is not True or rel.get('tag_name')!=tag:raise ValueError('E405-RESUME-RELEASE')
    rows=rel['assets'];out={r['name']:r for r in rows}
    if len(rows)!=len(out):raise ValueError('E405-RESUME-DUPLICATE')
    return out
def restore_candidate(n,c,src):
    from scripts.qa_documentario_geografia_e219 import frame
    a=c.get('aquisicao') or {};d=c.get('decisao') or {}
    if d.get('estado')!='PERTINENTE_PRIVADO' or not src.is_file() or src.is_symlink() or src.stat().st_size!=a.get('bytes') or PB.sha(src)!=a.get('sha256'):return False
    c['local_source']=str(src)
    if not P.revalidar_reserva(n,c):return False
    if c.get('tipo')=='video':
        pk=next((x['pacote'] for x in c.get('janelas',[]) if (x.get('pacote') or {}).get('revisao_id')==d['revisao_id']),None)
        if not pk:return False
        import hashlib
        for sample in pk['amostras']:
            im=frame(src,sample['fonte_s'],width=sample['px'][0])
            if list(im.size)!=sample['px'] or hashlib.sha256(im.tobytes()).hexdigest()!=sample['pixels_sha256']:return False
    return True
def verify_scope(report,case):
    if report.get('publish') is not False or report.get('case')!=case or case['id']!=SOURCE_CASE or not report.get('asset_first'):raise ValueError('E405-RESUME-SCOPE')
    AF.binding(case,report)
def restore(spec,case_id,root):
    if case_id!=SOURCE_CASE:raise ValueError('E405-RESUME-CASE')
    meta=R.api('')
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('E405-RESUME-COFRE')
    case=next(c for c in json.loads(Path(spec).read_text())['cases'] if c['id']==case_id)
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    stage=root/'retomada';tag=f'review-e254-coverage-{case_id}-{SOURCE_RUN}-1'
    a=assets(tag)
    rp=download(tag,a['revisao.json'],stage);report=json.loads(rp.read_text());verify_scope(report,case)
    manifest=download(tag,a['manifesto-revisoes.jsonl'],stage)
    byneed={n['id']:n for n in report['triagem']}
    restored={};attempts=[];ok=0
    for row in report['cobertura']:
        if row.get('estado')!='CANDIDATO_PRIVADO_REVISADO':continue
        n=byneed[row['necessidade_id']];selected=row['selecionado'];accepted=False
        for rr in row['rodadas']:
            for c in rr['pesquisa']['candidatos']:
                if [c.get('fonte'),c.get('source_id') or c.get('url')]!=list(selected) or (c.get('decisao') or {}).get('estado')!='PERTINENTE_PRIVADO':continue
                digest=(c.get('aquisicao') or {}).get('sha256','')
                if not re.fullmatch('[a-f0-9]{64}',digest):continue
                name='cm-'+digest[:12]+'.zip'
                try:
                    if digest not in restored:
                        zp=download(tag,a[name],stage/'packages')
                        validar([manifest,zp])
                        folder=PB.extrair_checkpoint(zp,stage/'originals'/digest,expected_sha256=a[name]['digest'][7:])
                        idx=json.loads((folder/'index.json').read_text());item=idx['arquivos'][0]
                        if item['sha256']!=digest:raise ValueError('E405-RESUME-DIGEST')
                        restored[digest]=folder/item['arquivo']
                    if not restore_candidate(n,c,restored[digest]):raise ValueError('E405-RESUME-REVIEW')
                    accepted=True;ok+=1
                except Exception as exc:
                    attempts.append({'need':n['id'],'sha256':digest,'reason':type(exc).__name__+': '+str(exc)[:120]})
        if not accepted:
            row['estado']='LACUNA_PENDENTE';row.pop('selecionado',None)
    # Preserve source provenance, no negative review is promoted.
    verify_scope(report,case)
    write(root/'revisao.json',report)
    result={'publish':False,'source_run':SOURCE_RUN,'source_tag':tag,'source_report_sha256':PB.sha(rp),'reviewed_rows_restored':ok,'unique_originals':len(restored),'rejected':attempts,'origin_requests':0}
    write(root/'retomada-integral.json',result)
    if not ok:raise ValueError('E405-RESUME-NO-REVIEWED-BYTES')
    return result
def restore_map(n,m,root,operation):
    if operation['case_id']!=SOURCE_CASE:raise ValueError('E405-RESUME-MAP-CASE')
    tag=f"review-e254-atlas-{SOURCE_CASE}-{n['id'].replace('_','-')}-{SOURCE_RUN}-1";a=assets(tag)
    dest=Path('stage_atlas/e405-integral')/SOURCE_CASE/n['id']
    clip=download(tag,a['mapa.mp4'],dest);proof=download(tag,a['comprovante_atlas.json'],dest)
    planning=download(tag,a['planejamento.json'],dest)
    q=json.loads(proof.read_text());plan=json.loads(planning.read_text())
    if plan.get('review')!=m or plan.get('publish') is not False or q.get('editorial_title_baked') is not False or q.get('duracao_s')!=m['duration_s']:raise ValueError('E405-RESUME-MAP-SCOPE')
    delivery={'necessidade_id':n['id'],'fatos':n['fatos'],'mostrar':n['mostrar'],'origem':'CURADORIA_GEOGRAFICA_VERIFICADA','local_source':str(clip),'atlas_proof':str(proof),'expected_sha256':PB.sha(clip)}
    if M.validar_comprovante(delivery):raise ValueError('E405-RESUME-MAP-PROOF')
    return delivery
if __name__=='__main__':print(json.dumps(restore(*sys.argv[1:])),flush=True)
