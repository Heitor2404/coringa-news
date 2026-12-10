"""Separate owner-authorized private validation, never production certification."""
import json,os,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BRANCH='atlas-direcao-visual-20261118'
SPEC='benchmarks/e405/validacao_integral_nova.json'
CASES=('estuario','hidro_reversivel','jubartes')
FROZEN_CASES=('respiracao',)
REQUEST='docs/arquitetura/execucoes/E405_RETOMADA_ESTUARIO_20261202.json'
REQUEST_ID='e405-retomada-estuario-20261202'
REQUEST_CASES=('estuario',)
CONSOLIDATED_BRANCH='claude-consolidacao-estrutural-e405-20261203'
CONSOLIDATED_REQUEST='docs/arquitetura/execucoes/E405_VALIDACAO_CONSOLIDADA_20261204_FIXTURE_AUTONOMA.json'
CONSOLIDATED_ID='e405-validacao-consolidada-20261204-fixture-autonoma'

FINAL_BRANCH="claude-fechamento-macrobloco1-20261204"
FINAL_REQUEST="docs/arquitetura/execucoes/E405_HOMOLOGACAO_FECHAMENTO_20261204.json"
FINAL_ID="e405-homologacao-fechamento-20261204"
FINAL_AUTHORIZATION="2026-12-04 owner: prossiga então (após proposta de homologação real privada dos três casos conhecidos, branch nova, custo zero, Telegram e sem publicação)"

PILOT_REQUEST="docs/arquitetura/execucoes/E405_RETOMADA_JUBARTES_20261204.json"
PILOT_ID="e405-retomada-jubartes-20261204"
PILOT_AUTHORIZATION="2026-12-04 owner: prossiga (após recuperação aprovada e proposta de regularizar registros e retomar somente jubartes)"
PILOT_CASES=('jubartes',)
LATEST_REQUEST="docs/arquitetura/execucoes/E405_RETOMADA_JUBARTES_RECENTE_20261204.json"
LATEST_ID="e405-retomada-jubartes-recente-20261204"
LATEST_AUTHORIZATION="2026-12-04 owner: Prossiga (após proposta de retomada efetiva das jubartes com progresso mais recente, após duas validações aprovadas)"

SCIENTIFIC_REQUEST="docs/arquitetura/execucoes/E405_RETOMADA_JUBARTES_CIENTIFICA_20261207.json"
SCIENTIFIC_ID="e405-retomada-jubartes-cientifica-20261207"
SCIENTIFIC_AUTHORIZATION="2026-12-07 owner: Prossiga (após aquisição científica e reutilização aprovadas; continuar somente jubartes, com progresso preservado, validação privada e custo zero)"

PROMISE_REQUEST="docs/arquitetura/execucoes/E405_RETOMADA_JUBARTES_PROMESSA_20261208.json"
PROMISE_ID="e405-retomada-jubartes-promessa-20261208"
PROMISE_AUTHORIZATION="2026-12-08 owner: Prossiga (apos 221 testes aprovados, retomar somente jubartes com foco na promessa central, acervo preservado, validacao privada, nenhuma API paga)"

WINDOW_REQUEST="docs/arquitetura/execucoes/E405_RETOMADA_JUBARTES_JANELAS_20261208.json"
WINDOW_ID="e405-retomada-jubartes-janelas-20261208"
WINDOW_AUTHORIZATION="2026-12-08 owner: Prossiga (apos 224 testes aprovados; prova de cobertura privada das jubartes, sem voz, render, publicacao ou API paga)"

# E406: one generic, declarative launch contract for the isolated structural
# branch. A request names its cases, the exact vault progress to resume and the
# already acquired originals to seed; no per-launch code is written any more.
STRUCT_BRANCH='claude-motor-assetfirst-20261208'
STRUCT_AUTHORIZATION=('2026-12-08 owner: resolução estrutural conjunta dos cinco problemas do motor (asset-first, eficiência, multifontes, '
    'complementação visual, metodologia) e validação final com os três documentários de homologação; validação privada, '
    'sem API paga, sem publicação, sem alterar main; não solicitar autorização por etapa')
STRUCT_SCHEMA='coringa.validation.private.launch.v2'
# E407: commercial pautas are registered as DATA (gate record + books), never
# as code per theme; the homologation trio above stays frozen for old branches.
COMMERCIAL_AUTHORIZATION=('2026-12-09 owner: Prossiga imediatamente com a implementação e produção da primeira pauta comercial '
    '(Por que muitos aviões evitam cruzar o Tibete?); sem serviços pagos, sem publicação nas redes, render integral privado pelo fluxo canônico')
def commercial_cases(hold=None):
    if hold is None:
        f=ROOT/'docs/arquitetura/PORTAO_CONSOLIDACAO_E405.json'
        if not f.is_file():return ()
        hold=json.loads(f.read_text())
    c=((hold.get('private_validation') or {}).get('structural_validation') or {}).get('commercial_cases') or {}
    if not isinstance(c,dict) or c.get('authorization_record')!=COMMERCIAL_AUTHORIZATION:return ()
    ids=c.get('cases') or []
    if not isinstance(ids,list) or any(not isinstance(x,str) or not re.fullmatch('[a-z][a-z0-9_]{2,40}',x) or x in CASES for x in ids):raise ValueError('E407-PAUTAS-REGISTRO')
    return tuple(ids)
def struct_cases(hold=None):return (*CASES,*commercial_cases(hold))
STRUCT_DIR='docs/arquitetura/execucoes/'

def struct_path(request_id):
    if not isinstance(request_id,str) or not re.fullmatch(r'e406-[a-z0-9-]{4,80}',request_id):raise ValueError('E406-PEDIDO-ID')
    return STRUCT_DIR+request_id.upper().replace('-','_')+'.json'

def validar_pedido_v2(doc):
    """Declarative launch: only registered cases, exact vault identities."""
    base={'schema','id','cases','mode','publish','production_release','progresso','originais'}
    # E407: an acquisition-only measurement (no voice, render or delivery).
    if isinstance(doc,dict) and 'somente_aquisicao' in doc:
        if doc['somente_aquisicao'] is not True:raise ValueError('E407-PEDIDO-SOMENTE-AQUISICAO')
        base=base|{'somente_aquisicao'}
    # E407: hold the verified film in the vault for visual review before any delivery.
    if isinstance(doc,dict) and 'reter_entrega' in doc:
        if doc['reter_entrega'] is not True:raise ValueError('E407-PEDIDO-RETER-ENTREGA')
        base=base|{'reter_entrega'}
    # E407: measure the PRESERVED narration with the pinned Whisper and run the
    # post-voice rehearsal in the runner; optional targeted review of stored
    # originals. Only inside an acquisition-only request (no voice/render/delivery).
    if isinstance(doc,dict) and 'medicao_pos_voz' in doc:
        if doc['medicao_pos_voz'] is not True or doc.get('somente_aquisicao') is not True:raise ValueError('E407-PEDIDO-MEDICAO-POS-VOZ')
        base=base|{'medicao_pos_voz'}
    # E407: forbid any new narration in this run (the preserved one must be reused or the run stops).
    if isinstance(doc,dict) and 'sem_nova_voz' in doc:
        if doc['sem_nova_voz'] is not True:raise ValueError('E407-PEDIDO-SEM-NOVA-VOZ')
        base=base|{'sem_nova_voz'}
    # E407: measured words/durations of a preserved narration kept in another run's objects.
    if isinstance(doc,dict) and 'medicoes' in doc:
        base=base|{'medicoes'}
    if not isinstance(doc,dict) or set(doc)!=base or doc['schema']!=STRUCT_SCHEMA or doc['mode']!='private_validation' or doc['publish'] is not False or doc['production_release'] is not False:
        raise ValueError('E406-PEDIDO-ESCOPO')
    struct_path(doc['id'])
    cases=doc['cases']
    if not isinstance(cases,list) or not cases or len(set(cases))!=len(cases) or not set(cases)<=set(struct_cases()):raise ValueError('E406-PEDIDO-CASOS')
    prog,orig=doc['progresso'],doc['originais']
    if not isinstance(prog,dict) or not isinstance(orig,dict) or not set(prog)<=set(cases) or not set(orig)<=set(prog):raise ValueError('E406-PEDIDO-FONTES')
    for case,x in prog.items():
        # release_id 0: produced by the previous run, resolved by its exact tag.
        if set(x)!={'run_id','commit','release_id'} or type(x['run_id']) is not int or type(x['release_id']) is not int or x['release_id']<0 or not re.fullmatch('[0-9a-f]{12}',str(x['commit'])):
            raise ValueError('E406-PEDIDO-PROGRESSO')
    for case,x in (doc.get('medicoes') or {}).items():
        if case not in prog or set(x)!={'run_id','commit'} or type(x['run_id']) is not int or not re.fullmatch('[0-9a-f]{12}',str(x['commit'])):
            raise ValueError('E407-PEDIDO-MEDICOES')
    for case,rows in orig.items():
        if not isinstance(rows,list) or not rows:raise ValueError('E406-PEDIDO-ORIGINAIS')
        for x in rows:
            if (set(x)!={'release_id','tag','video_asset_id','video_sha256','receipt_asset_id','receipt_sha256','provider'} or x['provider']!='figshare'
                or any(type(x[k]) is not int for k in ('release_id','video_asset_id','receipt_asset_id'))
                or not all(re.fullmatch('[0-9a-f]{64}',str(x[k])) for k in ('video_sha256','receipt_sha256')) or not re.fullmatch(r'review-[a-z0-9-]{4,100}',str(x['tag']))):
                raise ValueError('E406-PEDIDO-ORIGINAL')
    return doc

def _launch_from_change(changed):
    m=re.fullmatch('A\t('+re.escape(STRUCT_DIR)+r'E406_[A-Z0-9_]{4,80}\.json)',changed or '')
    if m:
        doc=json.loads((ROOT/m.group(1)).read_text())
        if struct_path(doc.get('id'))!=m.group(1):raise ValueError('E406-PEDIDO-NOME')
        return doc['id']
    if changed=='A\t'+WINDOW_REQUEST:return WINDOW_ID
    if changed=='A\t'+PROMISE_REQUEST:return PROMISE_ID
    if changed=='A\t'+SCIENTIFIC_REQUEST:return SCIENTIFIC_ID
    if changed=='A\t'+LATEST_REQUEST:return LATEST_ID
    if changed=='A\t'+PILOT_REQUEST:return PILOT_ID
    return None

def launch_contract(ref,launch=None):
    if ref=='refs/heads/'+STRUCT_BRANCH:
        path=struct_path(launch)
        doc=validar_pedido_v2(json.loads((ROOT/path).read_text()))
        if doc['id']!=launch:raise ValueError('E406-PEDIDO-NOME')
        return path,launch,tuple(doc['cases'])
    if ref=='refs/heads/'+BRANCH:return REQUEST,REQUEST_ID,REQUEST_CASES
    if ref=='refs/heads/'+CONSOLIDATED_BRANCH:return CONSOLIDATED_REQUEST,CONSOLIDATED_ID,CASES
    if ref=='refs/heads/'+FINAL_BRANCH:
        if launch==WINDOW_ID:return WINDOW_REQUEST,WINDOW_ID,PILOT_CASES
        if launch==PROMISE_ID:return PROMISE_REQUEST,PROMISE_ID,PILOT_CASES
        if launch==SCIENTIFIC_ID:return SCIENTIFIC_REQUEST,SCIENTIFIC_ID,PILOT_CASES
        if launch==LATEST_ID:return LATEST_REQUEST,LATEST_ID,PILOT_CASES
        if launch==PILOT_ID:return PILOT_REQUEST,PILOT_ID,PILOT_CASES
        return FINAL_REQUEST,FINAL_ID,CASES
    raise ValueError('E405-VALIDACAO-REF-EVENTO')
def authorize(hold,*,mode,case,ref,event,vision,tts,acquisition,launch=None):
    path,request_id,request_cases=launch_contract(ref,launch)
    consolidated=ref=='refs/heads/'+CONSOLIDATED_BRANCH
    final=ref=='refs/heads/'+FINAL_BRANCH
    structural=ref=='refs/heads/'+STRUCT_BRANCH
    if structural and (event!='push' or mode!='private_validation' or launch!=request_id):raise ValueError('E405-VALIDACAO-REF-EVENTO')
    if ((consolidated or final) and (event!='push' or mode!='private_validation')) or (event!='workflow_dispatch' and not (event=='push' and mode=='private_validation' and launch==request_id)):raise ValueError('E405-VALIDACAO-REF-EVENTO')
    if mode=='production':
        if hold.get('production_hold') is not False or hold.get('global_certification') is not True:raise ValueError('E405-PRODUCAO-BLOQUEADA')
        if case in (*CASES,*FROZEN_CASES):raise ValueError('E405-PAUTA-VALIDACAO-EXCLUSIVA')
        return {'mode':mode,'publish':False}
    if mode!='private_validation':raise ValueError('E405-VALIDACAO-MODO')
    if hold.get('schema')!='coringa.consolidation.hold.v1' or hold.get('production_hold') is not True or hold.get('publication_allowed') is not False or hold.get('global_certification') is not False:raise ValueError('E405-VALIDACAO-HOLD')
    v=hold.get('private_validation') or {}
    if (v.get('schema')!='coringa.validation.private.exception.v1' or v.get('authorized') is not True or not v.get('authorization_record') or v.get('branch')!=BRANCH or v.get('spec')!=SPEC or v.get('manual_dispatch_only') is not True or v.get('production_release') is not False or v.get('publish') is not False or v.get('paid_api_allowed') is not False or v.get('existing_budget_books_required') is not True):raise ValueError('E405-VALIDACAO-SEM-AUTORIZACAO')
    if consolidated:
        if v.get('consolidated_validation')!={'branch':CONSOLIDATED_BRANCH,'authorization_record':'2026-12-04 owner: Faça isso AGORA!!!','request':{'id':CONSOLIDATED_ID,'path':CONSOLIDATED_REQUEST,'initial_attempt_only':True},'cases':list(CASES),'publish':False,'production_release':False,'paid_api_allowed':False}:raise ValueError('E405-VALIDACAO-SEM-AUTORIZACAO')
    if final:
        if v.get('final_validation')!={'branch':FINAL_BRANCH,'authorization_record':FINAL_AUTHORIZATION,'request':{'id':FINAL_ID,'path':FINAL_REQUEST,'initial_attempt_only':True},'cases':list(CASES),'publish':False,'production_release':False,'paid_api_allowed':False}:raise ValueError('E405-VALIDACAO-SEM-AUTORIZACAO')
    if structural:
        sv={k:x for k,x in (v.get('structural_validation') or {}).items() if k!='commercial_cases'}
        if sv!={'branch':STRUCT_BRANCH,'authorization_record':STRUCT_AUTHORIZATION,'request_schema':STRUCT_SCHEMA,'request_dir':STRUCT_DIR,'initial_attempt_only':True,'cases':list(CASES),'publish':False,'production_release':False,'paid_api_allowed':False}:raise ValueError('E405-VALIDACAO-SEM-AUTORIZACAO')
    if final and launch==PILOT_ID:
        if v.get('pilot_validation')!={'branch':FINAL_BRANCH,'authorization_record':PILOT_AUTHORIZATION,'request':{'id':PILOT_ID,'path':PILOT_REQUEST,'initial_attempt_only':True},'cases':list(PILOT_CASES),'publish':False,'production_release':False,'paid_api_allowed':False}:raise ValueError('E405-VALIDACAO-SEM-AUTORIZACAO')
    if final and launch==WINDOW_ID:
        if v.get('window_resume_validation')!={'branch':FINAL_BRANCH,'authorization_record':WINDOW_AUTHORIZATION,'request':{'id':WINDOW_ID,'path':WINDOW_REQUEST,'initial_attempt_only':True},'cases':list(PILOT_CASES),'publish':False,'production_release':False,'paid_api_allowed':False,'acquisition_only':True}:raise ValueError('E405-VALIDACAO-SEM-AUTORIZACAO')
    if final and launch==PROMISE_ID:
        if v.get('promise_resume_validation')!={'branch':FINAL_BRANCH,'authorization_record':PROMISE_AUTHORIZATION,'request':{'id':PROMISE_ID,'path':PROMISE_REQUEST,'initial_attempt_only':True},'cases':list(PILOT_CASES),'publish':False,'production_release':False,'paid_api_allowed':False}:raise ValueError('E405-VALIDACAO-SEM-AUTORIZACAO')
    if final and launch==SCIENTIFIC_ID:
        if v.get('scientific_resume_validation')!={'branch':FINAL_BRANCH,'authorization_record':SCIENTIFIC_AUTHORIZATION,'request':{'id':SCIENTIFIC_ID,'path':SCIENTIFIC_REQUEST,'initial_attempt_only':True},'cases':list(PILOT_CASES),'publish':False,'production_release':False,'paid_api_allowed':False}:raise ValueError('E405-VALIDACAO-SEM-AUTORIZACAO')
    if final and launch==LATEST_ID:
        if v.get('latest_pilot_validation')!={'branch':FINAL_BRANCH,'authorization_record':LATEST_AUTHORIZATION,'request':{'id':LATEST_ID,'path':LATEST_REQUEST,'initial_attempt_only':True},'cases':list(PILOT_CASES),'publish':False,'production_release':False,'paid_api_allowed':False}:raise ValueError('E405-VALIDACAO-SEM-AUTORIZACAO')
    if event=='push' and case not in request_cases:raise ValueError('E405-VALIDACAO-PILOTO-ESCOPO')
    if event=='push' and not (consolidated or final or structural) and v.get('single_launch_request')!={'id':request_id,'path':path,'initial_attempt_only':True}:raise ValueError('E405-VALIDACAO-PEDIDO')
    books=v.get('cases') or {}
    registered=struct_cases(hold) if structural else CASES
    if set(books)!=set(struct_cases(hold)) or case not in registered:raise ValueError('E405-VALIDACAO-PAUTA')
    for k in books:
        base='e405-validacao-'+k.replace('_','-')
        if books[k]!={'vision':base,'tts':'tts-'+base,'acquisition':base}:raise ValueError('E405-VALIDACAO-LIVROS-CONTRATO')
    if books[case]!={'vision':vision,'tts':tts,'acquisition':acquisition}:raise ValueError('E405-VALIDACAO-LIVROS-ESCOPO')
    only=launch==WINDOW_ID;hold=False
    if structural:
        _doc=json.loads((ROOT/path).read_text())
        only=_doc.get('somente_aquisicao') is True
        hold=_doc.get('reter_entrega') is True
        medir=_doc.get('medicao_pos_voz') is True
        sem_voz=_doc.get('sem_nova_voz') is True
    else:
        medir=sem_voz=False
    return {'no_new_voice':sem_voz,'measure_preserved_voice':medir,'mode':mode,'case':case,'spec':SPEC,'publish':False,'production_release':False,'paid_api_allowed':False,'books':books[case],'launch_request':launch,'acquisition_only':only,'hold_delivery':hold,'politica_recursos':v.get('politica_recursos','COTA_LEGADA')}
def validate_launch(document,*,ref,attempt,event,before,after,parent,changed):
    launch=_launch_from_change(changed)
    path,request_id,request_cases=launch_contract(ref,launch)
    if attempt!='1' or event.get('forced') or event.get('created') or event.get('deleted') or event.get('ref')!=ref or event.get('before')!=before or event.get('after')!=after or before!=parent or changed!='A\t'+path:
        raise ValueError('E405-VALIDACAO-PUSH-NAO-UNITARIO')
    if ref=='refs/heads/'+STRUCT_BRANCH:
        if validar_pedido_v2(document)['id']!=request_id or tuple(document['cases'])!=tuple(request_cases):raise ValueError('E405-VALIDACAO-PEDIDO-DIVERGENTE')
        return request_id
    expected={'schema':'coringa.validation.private.launch.v1','id':request_id,'cases':list(request_cases),'mode':'private_validation','publish':False,'production_release':False}
    if document!=expected:raise ValueError('E405-VALIDACAO-PEDIDO-DIVERGENTE')
    return request_id

def launch_proof(e):
    if e.get('GITHUB_EVENT_NAME')!='push':return None
    if e.get('GITHUB_WORKFLOW')!='E254 - documentario integral privado':raise ValueError('E405-AQUISICAO-WORKFLOW')
    def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True).strip()
    event=json.loads(Path(e['GITHUB_EVENT_PATH']).read_text())
    after=git('rev-parse','HEAD');parent=git('rev-parse','HEAD^')
    if after!=e.get('GITHUB_SHA'):raise ValueError('E405-VALIDACAO-CHECKOUT')
    changed=git('diff','--name-status',parent,after)
    path,_,_=launch_contract(e.get('GITHUB_REF'),_launch_from_change(changed))
    return validate_launch(json.loads((ROOT/path).read_text()),ref=e.get('GITHUB_REF'),attempt=e.get('GITHUB_RUN_ATTEMPT'),event=event,before=event.get('before'),after=after,parent=parent,changed=git('diff','--name-status',parent,after))

def current(env=None):
    e=os.environ if env is None else env
    hold=json.loads((ROOT/'docs/arquitetura/PORTAO_CONSOLIDACAO_E405.json').read_text())
    return authorize(hold,mode=e.get('E405_OPERATION_MODE'),case=e.get('E405_CASE_REQUEST'),ref=e.get('GITHUB_REF'),event=e.get('GITHUB_EVENT_NAME'),vision=e.get('CORINGA_AUTORIZACAO_VISAO'),tts=e.get('CORINGA_TTS_AUTORIZACAO'),acquisition=e.get('CORINGA_ACQUISITION_SCOPE'),launch=launch_proof(e))

def matrix(env=None):
    e=dict(os.environ if env is None else env)
    if e.get('GITHUB_EVENT_NAME')=='push':
        launch=launch_proof(e)
        rows=[]
        _,_,request_cases=launch_contract(e.get('GITHUB_REF'),launch)
        for case in request_cases:
            base='e405-validacao-'+case.replace('_','-')
            rows.append({'case_id':case,'operation_mode':'private_validation','vision_authorization':base,'tts_authorization':'tts-'+base,'acquisition_scope':base})
    else:
        rows=[{'case_id':e.get('E405_CASE_REQUEST'),'operation_mode':e.get('E405_OPERATION_MODE'),'vision_authorization':e.get('CORINGA_AUTORIZACAO_VISAO'),'tts_authorization':e.get('CORINGA_TTS_AUTORIZACAO'),'acquisition_scope':e.get('CORINGA_ACQUISITION_SCOPE')}]
    for r in rows:
        current({**e,'E405_CASE_REQUEST':r['case_id'],'E405_OPERATION_MODE':r['operation_mode'],'CORINGA_AUTORIZACAO_VISAO':r['vision_authorization'],'CORINGA_TTS_AUTORIZACAO':r['tts_authorization'],'CORINGA_ACQUISITION_SCOPE':r['acquisition_scope']})
    return {'include':rows}

if __name__=='__main__':
    if sys.argv[1:]==['matrix']:
        with open(os.environ['GITHUB_OUTPUT'],'a',encoding='utf8') as f:f.write('matrix='+json.dumps(matrix(),separators=(',',':'))+'\n')
    elif not sys.argv[1:]:print(json.dumps(current(),ensure_ascii=False))
    else:raise ValueError('E405-VALIDACAO-COMANDO')
