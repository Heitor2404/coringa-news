"""Separate owner-authorized private validation, never production certification."""
import json,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BRANCH='atlas-direcao-visual-20261118'
SPEC='benchmarks/e405/validacao_integral_nova.json'
CASES=('estuario','hidro_reversivel','respiracao')
def authorize(hold,*,mode,case,ref,event,vision,tts,acquisition):
    if ref!='refs/heads/'+BRANCH or event!='workflow_dispatch':raise ValueError('E405-VALIDACAO-REF-EVENTO')
    if mode=='production':
        if hold.get('production_hold') is not False or hold.get('global_certification') is not True:raise ValueError('E405-PRODUCAO-BLOQUEADA')
        if case in CASES:raise ValueError('E405-PAUTA-VALIDACAO-EXCLUSIVA')
        return {'mode':mode,'publish':False}
    if mode!='private_validation':raise ValueError('E405-VALIDACAO-MODO')
    if hold.get('schema')!='coringa.consolidation.hold.v1' or hold.get('production_hold') is not True or hold.get('publication_allowed') is not False or hold.get('global_certification') is not False:raise ValueError('E405-VALIDACAO-HOLD')
    v=hold.get('private_validation') or {}
    if (v.get('schema')!='coringa.validation.private.exception.v1' or v.get('authorized') is not True or not v.get('authorization_record') or v.get('branch')!=BRANCH or v.get('spec')!=SPEC or v.get('manual_dispatch_only') is not True or v.get('production_release') is not False or v.get('publish') is not False or v.get('paid_api_allowed') is not False or v.get('existing_budget_books_required') is not True):raise ValueError('E405-VALIDACAO-SEM-AUTORIZACAO')
    books=v.get('cases') or {}
    if set(books)!=set(CASES) or case not in CASES:raise ValueError('E405-VALIDACAO-PAUTA')
    for k in CASES:
        base='e405-validacao-'+k.replace('_','-')
        if books[k]!={'vision':base,'tts':'tts-'+base,'acquisition':base}:raise ValueError('E405-VALIDACAO-LIVROS-CONTRATO')
    if books[case]!={'vision':vision,'tts':tts,'acquisition':acquisition}:raise ValueError('E405-VALIDACAO-LIVROS-ESCOPO')
    return {'mode':mode,'case':case,'spec':SPEC,'publish':False,'production_release':False,'paid_api_allowed':False,'books':books[case]}
def current(env=None):
    e=os.environ if env is None else env
    hold=json.loads((ROOT/'docs/arquitetura/PORTAO_CONSOLIDACAO_E405.json').read_text())
    return authorize(hold,mode=e.get('E405_OPERATION_MODE'),case=e.get('E405_CASE_REQUEST'),ref=e.get('GITHUB_REF'),event=e.get('GITHUB_EVENT_NAME'),vision=e.get('CORINGA_AUTORIZACAO_VISAO'),tts=e.get('CORINGA_TTS_AUTORIZACAO'),acquisition=e.get('CORINGA_ACQUISITION_SCOPE'))
if __name__=='__main__':print(json.dumps(current(),ensure_ascii=False))
