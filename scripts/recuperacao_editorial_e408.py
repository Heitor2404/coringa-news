"""Bounded local-original recovery; same review, framing and planning contracts.
Only the runner's explicitly authorized private review may use accounted vision.
No origin search, acquisition, TTS, movie, delivery or public media.
"""
import copy,hashlib,json,os,subprocess,sys,zipfile
from pathlib import Path
from PIL import Image
from scripts import prova_visual_preservada_e408 as P
from scripts import ensaio_pos_voz_e407 as E
from src.v4.formatos import revisao_documental as R,direcao_eventos as DE
from src.v4.evidencia_contexto_e407 import contexto_editorial_especifico

MAX_CALLS=18
OUT=P.ROOT/'stage_documental/e408-recovery'
def read(p):return json.loads(p.read_text())
def write(p,v):
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(v,ensure_ascii=False,indent=2));os.replace(tmp,p)

def original(c,stage):
    a=c.get('aquisicao') or {}
    p=Path(c.get('local_source') or '.')
    if not p.resolve().is_relative_to(stage.resolve()) or not p.is_file() or E.sha(p)!=a.get('sha256'):
        raise ValueError('E408-ORIGINAL-NAO-AUTENTICADO')
    return p,{'expected_sha256':a['sha256'],'width':a['width'],'height':a['height'],'duration_s':a.get('duration_s')}

def candidatos(row):
    return [c for rd in row.get('rodadas',[]) for c in (rd.get('pesquisa') or {}).get('candidatos',[])]

def queue(report,plan,props):
    tri={n['id']:n for n in report['triagem']}
    core=set((report['case'].get('editorial_asset_first') or {}).get('core_units',[]))
    policy=report['case'].get('editorial_asset_first') or {}
    mapping={**policy.get('review_units',{}),**policy.get('complement_units',{}),**{x['id']:x['unit'] for x in (report.get('asset_first') or {}).get('options',[]) if isinstance(x,dict) and 'id'in x and 'unit'in x}}
    old={s['id']:s for s in props.get('shots',[])}
    from src.v4.formatos.ponte_cobertura_filme import slot_base
    plan_needs={n['id']:n for n in plan.get('necessidades_direcao',[])}
    selected={}
    for shot in plan.get('shots',[]):
        sid=shot['id'];m=plan.get('media',{}).get(shot.get('asset'),{})
        if shot.get('type') in ('photo','video'):
            base=slot_base(plan_needs.get(sid,tri.get(sid,{})),sid)
            selected[(base,m.get('expected_sha256'))]=old.get(sid,{})
    entries=[]
    for row in report['cobertura']:
        nid=row['necessidade_id'];n=tri.get(nid)
        if not n:continue
        for c in candidatos(row):
            d=c.get('decisao') or {};a=c.get('aquisicao') or {}
            if d.get('estado')!='PERTINENTE_PRIVADO' or not a.get('sha256') or c.get('tipo') not in ('foto','video'):continue
            q=selected.get((nid,a['sha256']))
            needs_context=d.get('grau_evidencia')=='contexto'
            # Review only selected geometry gaps or old contextual admissions;
            # no blind re-review of already eligible direct recordings.
            selected_geometry=q is not None and not (q.get('documentary_roi_points') or q.get('photo_crop_preview'))
            if not needs_context and not selected_geometry:continue
            priority=(mapping.get(nid) not in core,q is None,not needs_context)
            entries.append((priority,n,row,c))
    return sorted(entries,key=lambda x:x[0])

def refresh_row(row):
    """A negative fresh observation invalidates the primary hint, not all
    other previously reviewed source candidates of that same obligation."""
    pool=[c for c in candidatos(row) if (c.get('decisao') or {}).get('estado')=='PERTINENTE_PRIVADO']
    if not pool:return
    key=lambda c:[c.get('fonte'),c.get('source_id') or c.get('url')]
    if not any(key(c)==list(row.get('selecionado') or []) for c in pool):
        row['selecionado']=key(pool[0])

def review_candidate(n,c,stage,ask):
    p,m=original(c,stage);old=copy.deepcopy(c['decisao'])
    if c['tipo']=='foto':
        with Image.open(p) as image:
            im=image.convert('RGB');im.thumbnail((1280,1280))
        q=R.revisar_foto(m,im,n,ask);d=R.decidir(n,c,q,tipo='foto')
        c['revisao']=q;c['decisao']=d
        return d
    from scripts.qa_documentario_geografia_e219 import frame
    rid=old['revisao_id']
    row=next((x for x in c.get('janelas',[]) if (x.get('pacote') or {}).get('revisao_id')==rid),None)
    if row is None:raise ValueError('E408-JANELA-SEM-RECIBO')
    pk=copy.deepcopy(row['pacote'])
    if pk.get('sha256_origem')!=m['expected_sha256'] or pk.get('necessidade')!=n['mostrar'] or pk.get('fato_id')!=n['fatos'][0] or pk.get('publicar') is not False:
        raise ValueError('E408-JANELA-VINCULO')
    frames=[]
    for a in pk['amostras']:
        im=frame(p,a['fonte_s'],width=a['px'][0])
        if list(im.size)!=a['px'] or hashlib.sha256(im.tobytes()).hexdigest()!=a['pixels_sha256']:raise ValueError('E408-JANELA-PIXELS')
        frames.append(im)
    q=DE.revisar_janela_visao(pk,frames,ask,permitir_chamada=True,evidencia_visual=n['evidencia_visual'],exigir_evidencia_direta=n.get('exigir_evidencia_direta',False))
    q.update(sha256_origem=m['expected_sha256'],necessidade_id=n['id'])
    d=R.decidir(n,c,q,tipo='video')
    pk['revisao_assistida']=q;row.update(pacote=pk,decisao=d)
    c['decisao']=d
    if d['estado']=='PERTINENTE_PRIVADO':
        sel=DE.candidato_revisado(pk,m,fato_id=n['fatos'][0])
        if sel['estado']!='CANDIDATO_PERTINENTE':raise ValueError('E408-JANELA-NAO-ELEGIVEL')
        c['selecao_janela']=sel
    return d

def revisar():
    if os.environ.get('GITHUB_REF')!=P.REF:raise ValueError('E408-RECOVERY-REF')
    if os.environ.get('CORINGA_AUTORIZACAO_VISAO')!='e405-validacao-tibete-avioes':raise ValueError('E408-RECOVERY-BOOK')
    from scripts.qa_pixels_finais_e405 import accounted_ask
    from src import caixa
    from src.v4 import orcamento_visao as OV
    balance=OV.saldo(os.environ['CORINGA_AUTORIZACAO_VISAO'])
    if caixa.faturamento('gemini')!='cota' or balance.get('politica')!='CONTABILIZACAO_SEM_COTA' or balance.get('reservas_nao_liquidadas'):
        raise ValueError('E408-RECOVERY-RESOURCE')
    imut=P.ROOT/'stage_documental'/f'restaurado-{P.RUN}'
    manifest=read(imut/'.manifesto-ensaio.json')
    if (manifest.get('run_id'),manifest.get('commit'),manifest.get('case'))!=(P.RUN,P.COMMIT,P.CASE) or any(not (imut/k).is_file() or E.sha(imut/k)!=v for k,v in manifest['arquivos'].items()):
        raise ValueError('E408-RECOVERY-SOURCE')
    stage=E.preparar_trabalho(imut)
    report=read(stage/'revisao.json');plan=read(stage/'plano.json');props=read(stage/'props.json')
    if report.get('publish') is not False or report['case']['id']!=P.CASE:raise ValueError('E408-RECOVERY-SCOPE')
    todo=queue(report,plan,props);events=[];calls=0;seen=set();provider_failure=False
    def ask(prompt,images):
        nonlocal calls,provider_failure
        if calls>=MAX_CALLS:raise RuntimeError('E408-RECOVERY-LIMIT')
        calls+=1
        try:return accounted_ask(prompt,images)
        except Exception:
            provider_failure=True;raise
    try:
        for _,n,row,c in todo:
            if calls>=MAX_CALLS or provider_failure:break
            key=(n['id'],(c.get('aquisicao') or {}).get('sha256'),(c.get('decisao') or {}).get('revisao_id'))
            if key in seen:continue
            seen.add(key);before=copy.deepcopy(c)
            try:
                d=review_candidate(n,c,stage,ask)
                refresh_row(row)
                events.append({'need':n['id'],'result':d['estado'],'reason':d.get('motivo'),'old':before.get('decisao'),'new':d})
            except Exception as exc:
                c.clear();c.update(before)
                events.append({'need':n['id'],'result':'FAILED','reason':type(exc).__name__})
            # Persist each reviewed candidate to the local report before continuing.
            # Historical source remains immutable; new report is archived below.
            write(stage/'revisao.json',report)
            write(OUT/'review-events.json',events)
    finally:
        write(OUT/'revisao-recuperada.json',report)
        write(OUT/'review-summary.json',{'publish':False,'source_run':P.RUN,'queued':len(todo),'calls':calls,
            'approved':sum(x['result']=='PERTINENTE_PRIVADO' for x in events),'rejected':sum(x['result']=='INSUFICIENTE' for x in events),
            'failed':sum(x['result']=='FAILED' for x in events),'provider_stopped':provider_failure})
        print('E408 recovery counts: '+json.dumps(read(OUT/'review-summary.json')),flush=True)

def replan():
    if os.environ.get('GITHUB_REF')!=P.REF:raise ValueError('E408-RECOVERY-REF')
    stage=P.ROOT/'stage_documental/e254'
    if not (OUT/'revisao-recuperada.json').is_file():raise ValueError('E408-RECOVERY-REPORT')
    if E.sha(stage/'revisao.json')!=E.sha(OUT/'revisao-recuperada.json'):raise ValueError('E408-RECOVERY-REPORT-HASH')
    # Never inherit a prior eligibility verdict or stale props.
    for _,name,_ in E.ETAPAS:
        if name!='integral.json':(stage/name).unlink(missing_ok=True)
    env=P.offline_env()
    dm=stage/'voz-preservada/duracoes-medidas-e407.json'
    if dm.is_file():env['CORINGA_E407_DURACOES_MEDIDAS']=str(dm)
    r=subprocess.run([sys.executable,'-m','scripts.qa_documentario_integral_e254',str(stage),'--ensaio-pos-voz'],cwd=P.ROOT,env=env,capture_output=True,text=True,timeout=900)
    (OUT/'planner-diagnostic.txt').write_text((r.stdout+'\n'+r.stderr)[-24000:])
    g=read(stage/'integral.json')
    P.OUT=OUT
    P.capture(stage,'new-plan')
    result={'publish':False,'new_voice':False,'exit':r.returncode,'capacity_s':g.get('capacidade_s'),'props_generated':(stage/'props.json').is_file(),
            'measured_words':g.get('medicao')=='PALAVRAS_MEDIDAS','conditional':g.get('condicional')}
    if r.returncode==0 and result['props_generated'] and result['measured_words'] and g.get('ensaio_pos_voz') is True and g.get('condicional') is False:
        result['geometry']=P.stills(stage,'new-plan',env)
    write(OUT/'recovery-proof.json',result)
    from scripts.diagnostico_resumido_e408 import enum,REASONS,FAILURES
    from collections import Counter
    v=result.get('geometry') or {};rows=v.get('scenes',[])
    compact={'capacity_s':result['capacity_s'] if type(result['capacity_s']) in (int,float) else None,'reason':enum(g.get('motivo'),REASONS),
             'measured_words':result['measured_words'],'props_generated':result['props_generated'],'geometry_ok':v.get('geometry_ok'),'frames':v.get('frames'),
             'blocked_scenes':sum(bool(x.get('failures')) for x in rows),'failures':dict(Counter(enum(f,FAILURES) for x in rows for f in set(x.get('failures',[]))))}
    print('E408 recovery proof: '+json.dumps(compact),flush=True)

def archive():
    if not OUT.is_dir():return
    dest=OUT/'e408-recovery-private.zip'
    with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for p in OUT.rglob('*'):
            if p.is_file() and p!=dest:z.write(p,p.relative_to(OUT))

def authorize():
    if os.environ.get('GITHUB_REF')!=P.REF or os.environ.get('GITHUB_RUN_ATTEMPT')!='1' or os.environ.get('GITHUB_EVENT_NAME')!='push':raise ValueError('E408-RECOVERY-LAUNCH')
    changed=subprocess.check_output(['git','diff','--name-status','HEAD^','HEAD'],cwd=P.ROOT,text=True).strip()
    request='docs/arquitetura/execucoes/E408_RECUPERACAO_20261211_1.json'
    if changed!='A\\t'+request:raise ValueError('E408-RECOVERY-CHANGE')
    expected={'schema':'coringa.e408.recovery.private.v1','case':P.CASE,'source_run':P.RUN,'source_commit':P.COMMIT,
              'new_voice':False,'acquisition':False,'render_movie':False,'publish':False,'max_vision_calls':MAX_CALLS}
    if read(P.ROOT/request)!=expected:raise ValueError('E408-RECOVERY-REQUEST')

if __name__=='__main__':
    actions={'authorize':authorize,'review':revisar,'replan':replan,'archive':archive}
    actions[sys.argv[1]]()
