"""Replay authenticated prior E408 reviews with zero new provider calls.
The original report remains immutable. Only the previously archived review
decisions for the same candidates are imported; the registered primary hint,
brief, source identity and original bytes remain unchanged.
"""
import hashlib,json,os,re,subprocess,sys,tempfile,time,zipfile
from collections import Counter
from pathlib import Path
from scripts import prova_visual_preservada_e408 as P
from scripts import ensaio_pos_voz_e407 as E
from scripts.diagnostico_resumido_e408 import enum,REASONS,FAILURES,number
from scripts.diagnostico_detalhado_e408 import brief_ids,REJECT,DIAG

TAG='review-e408-recuperacao-48867792174-1'
OUT=P.ROOT/'stage_documental/e408-replay'
STAGE=P.ROOT/'stage_documental/e254'
def read(p):return json.loads(p.read_text())
def write(p,d):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(d,ensure_ascii=False,indent=2))

def load_archive():
    from scripts import cofre_release_resiliente as C
    C.confirmar_cofre(C.invoke,time.sleep)
    r=C.exact_release(TAG,C.invoke,time.sleep)
    if not r or r.get('draft') is not True or r.get('tag_name')!=TAG:raise ValueError('E408-REPLAY-RELEASE')
    rows=[x for x in r.get('assets',[]) if x.get('name')=='e408-recovery-private.zip']
    if len(rows)!=1:raise ValueError('E408-REPLAY-ASSET')
    a=rows[0]
    if type(a.get('size')) is not int or not 0<a['size']<=250_000_000 or not re.fullmatch('sha256:[0-9a-f]{64}',a.get('digest') or ''):raise ValueError('E408-REPLAY-METADATA')
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'e408-recovery-private.zip'
        r=subprocess.run(['gh','release','download',TAG,'--repo',C.REPO,'--pattern','e408-recovery-private.zip','--dir',tmp],capture_output=True,timeout=180)
        if r.returncode:
            # E409: REST asset download (same digest check below) where gh's
            # tag lookup is unavailable.
            from scripts.qa_recuperar_cofre_e405 import LeituraExata
            try:LeituraExata().asset(a,p)
            except Exception as exc:raise ValueError('E408-REPLAY-DOWNLOAD') from exc
        with p.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
        if p.stat().st_size!=a['size'] or 'sha256:'+h!=a['digest']:raise ValueError('E408-REPLAY-HASH')
        with zipfile.ZipFile(p) as z:
            def load(n):
                v=[i for i in z.infolist() if i.filename==n]
                if len(v)!=1 or v[0].file_size>100_000_000:raise ValueError('E408-REPLAY-JSON')
                return json.loads(z.read(v[0]))
            summary=load('review-summary.json')
            if summary.get('source_run')!=P.RUN or summary.get('publish') is not False or summary.get('approved')!=7:raise ValueError('E408-REPLAY-SCOPE')
            return load('revisao-recuperada.json'),load('review-events.json'),summary

def identity(c):
    return (c.get('fonte'),c.get('source_id') or c.get('url'),c.get('pagina'),(c.get('aquisicao') or {}).get('sha256'),c.get('local_source'),c.get('tipo'))

def import_reviews(original,recovered):
    for k in ('case','triagem','asset_first','publish'):
        if original.get(k)!=recovered.get(k):raise ValueError('E408-REPLAY-BRIEF')
    if original.get('publish') is not False or original['case']['id']!=P.CASE:raise ValueError('E408-REPLAY-SCOPE')
    from copy import deepcopy
    out=deepcopy(original);changed=0
    allowed={'decisao','revisao','janelas','selecao_janela'}
    oldrows=out['cobertura'];newrows=recovered['cobertura']
    if len(oldrows)!=len(newrows):raise ValueError('E408-REPLAY-ROWS')
    for a,b in zip(oldrows,newrows):
        if a['necessidade_id']!=b['necessidade_id'] or a['estado']!=b['estado'] or len(a['rodadas'])!=len(b['rodadas']):raise ValueError('E408-REPLAY-ROW')
        for ar,br in zip(a['rodadas'],b['rodadas']):
            ac=ar['pesquisa']['candidatos'];bc=br['pesquisa']['candidatos']
            if len(ac)!=len(bc):raise ValueError('E408-REPLAY-CANDIDATES')
            for c,d in zip(ac,bc):
                if identity(c)!=identity(d):raise ValueError('E408-REPLAY-IDENTITY')
                if any(c.get(k)!=d.get(k) for k in allowed):
                    for k in allowed:
                        if k in d:c[k]=deepcopy(d[k])
                        else:c.pop(k,None)
                    changed+=1
    return out,changed

def restore_reviews():
    if os.environ.get('GITHUB_REF')!=P.REF:raise ValueError('E408-REPLAY-REF')
    recovered,events,summary=load_archive()
    P.restore()
    stage=E.preparar_trabalho(P.ROOT/'stage_documental'/f'restaurado-{P.RUN}')
    original=read(stage/'revisao.json')
    report,changed=import_reviews(original,recovered)
    needs,units,m=brief_ids()
    allowed_results=frozenset(('PERTINENTE_PRIVADO','INSUFICIENTE','FAILED'))
    rows=[]
    for x in events:
        if x.get('need') in needs:
            d=x.get('new') or {}
            rows.append({'need':x['need'],'result':enum(x.get('result'),allowed_results),'grade':enum(d.get('grau_evidencia'),frozenset(('contexto','direta'))),'geometry':bool(d.get('enquadramento_contextual_normalizado') or d.get('evidencia_direta_normalizada'))})
    write(stage/'revisao.json',report)
    write(OUT/'import-receipt.json',{'source_run':P.RUN,'recovery_run':48867792174,'publish':False,'report_sha256':E.sha(stage/'revisao.json'),'changed_candidates':changed,'events':rows})
    print('E408 imported reviews: '+json.dumps({'changed_candidates':changed,'events':rows},ensure_ascii=True),flush=True)

def replan():
    if os.environ.get('GITHUB_REF')!=P.REF:raise ValueError('E408-REPLAY-REF')
    receipt=read(OUT/'import-receipt.json')
    if receipt.get('report_sha256')!=E.sha(STAGE/'revisao.json'):raise ValueError('E408-REPLAY-REPORT')
    for _,name,_ in E.ETAPAS:(STAGE/name).unlink(missing_ok=True)
    env=P.offline_env()
    dm=STAGE/'voz-preservada/duracoes-medidas-e407.json'
    if dm.is_file():env['CORINGA_E407_DURACOES_MEDIDAS']=str(dm)
    r=subprocess.run([sys.executable,'-m','scripts.qa_documentario_integral_e254',str(STAGE),'--ensaio-pos-voz'],cwd=P.ROOT,env=env,capture_output=True,text=True,timeout=900)
    (OUT/'planner-diagnostic.txt').write_text((r.stdout+'\n'+r.stderr)[-24000:])
    if not (STAGE/'integral.json').is_file():raise ValueError('E408-REPLAY-NO-RESULT')
    g=read(STAGE/'integral.json')
    P.OUT=OUT;P.capture(STAGE,'new-plan')
    a=read(STAGE/'plano-adaptativo-e405.json') if (STAGE/'plano-adaptativo-e405.json').is_file() else {}
    needs,units,m=brief_ids()
    result={'publish':False,'exit':r.returncode,'capacity_s':number(g.get('capacidade_s')),'reason':enum(g.get('motivo'),REASONS),'missing_core_units':[x for x in a.get('missing_core_units',[]) if x in units],'props_generated':(STAGE/'props.json').is_file(),'measured_words':g.get('medicao')=='PALAVRAS_MEDIDAS','conditional':g.get('condicional') is True}
    counts={}
    for row in g.get('tentativas_registro',[]):
        i=row.get('id')
        if i not in needs:continue
        codes=Counter()
        for attempt in row.get('attempts',[]):
            for v in attempt.get('reasons',[]):
                codes[enum(v.get('motivo'),REJECT|frozenset(('RESERVA_SEM_REVISAO_REVALIDADA','REPETICAO_SEMANTICA','JANELA_ACAO_COM_CORTE','JANELA_REPETIDA_OU_MESMO_FATO_SEM_ACAO_DISTINTA')))]+=1
        counts[i]={'selected':sum(x.get('status')=='SELECTED' for x in row.get('attempts',[])),'rejections':dict(codes)}
    result['candidate_diagnostics']=counts
    if r.returncode==0 and result['props_generated'] and result['measured_words'] and g.get('ensaio_pos_voz') is True and g.get('condicional') is False:
        v=P.stills(STAGE,'new-plan',env);result['geometry']={'status':v['status'],'ok':v.get('geometry_ok'),'frames':v.get('frames'),'blocked':sum(bool(x.get('failures')) for x in v.get('scenes',[]))}
    write(OUT/'replay-result.json',result)
    print('E408 replay result: '+json.dumps(result,ensure_ascii=True),flush=True)

def archive():
    if not OUT.is_dir():return
    dest=OUT/'e408-replay-private.zip'
    with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for p in OUT.rglob('*'):
            if p.is_file() and p!=dest:z.write(p,p.relative_to(OUT))
if __name__=='__main__':{'restore':restore_reviews,'replan':replan,'archive':archive}[sys.argv[1]]()
