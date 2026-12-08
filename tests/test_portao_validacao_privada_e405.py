import copy,json
from pathlib import Path
import pytest
from scripts.portao_validacao_privada_e405 import authorize
def hold():return json.loads(Path('docs/arquitetura/PORTAO_CONSOLIDACAO_E405.json').read_text())
def args(case='estuario'):
    b='e405-validacao-'+case.replace('_','-')
    return dict(mode='private_validation',case=case,ref='refs/heads/atlas-direcao-visual-20261118',event='workflow_dispatch',vision=b,tts='tts-'+b,acquisition=b)
@pytest.mark.parametrize('case',['estuario','hidro_reversivel','jubartes'])
def test_private_only(case):
    h=hold();q=authorize(h,**args(case))
    assert not q['publish'] and not q['production_release'] and not q['paid_api_allowed']
    assert h['production_hold'] and not h['global_certification']
@pytest.mark.parametrize('patch',[{'mode':'production'},{'case':'ondas'},{'case':'respiracao'},{'ref':'refs/heads/main'},{'event':'push'},{'vision':'E284-visao-8'},{'tts':'tts-e289-havai'},{'acquisition':'qa-e404-46688891488-1'}])
def test_refuse_other_scope(patch):
    with pytest.raises(ValueError):authorize(hold(),**{**args(),**patch})
@pytest.mark.parametrize('key,value',[('authorized',False),('publish',True),('paid_api_allowed',True),('existing_budget_books_required',False),('production_release',True)])
def test_refuse_changed_exception(key,value):
    h=hold();h['private_validation'][key]=value
    with pytest.raises(ValueError):authorize(h,**args())

def test_one_shot_request():
    from scripts.portao_validacao_privada_e405 import validate_launch,REQUEST,REQUEST_ID,REQUEST_CASES
    d={'schema':'coringa.validation.private.launch.v1','id':REQUEST_ID,'cases':list(REQUEST_CASES),'mode':'private_validation','publish':False,'production_release':False}
    ref=args()['ref']
    kw=dict(ref=ref,attempt='1',event={'ref':ref,'before':'a','after':'b','forced':False,'created':False,'deleted':False},before='a',after='b',parent='a',changed='A\t'+REQUEST)
    assert validate_launch(d,**kw)==REQUEST_ID
    assert authorize(hold(),**{**args(REQUEST_CASES[0]),'event':'push','launch':REQUEST_ID})['launch_request']==REQUEST_ID
    for patch in ({'attempt':'2'},{'changed':'M\t'+REQUEST},{'changed':'A\t'+REQUEST+'\nM\tmain.py'},{'parent':'z'}):
        with pytest.raises(ValueError):validate_launch(d,**{**kw,**patch})
    with pytest.raises(ValueError):validate_launch({**d,'publish':True},**kw)
    with pytest.raises(ValueError):authorize(hold(),**{**args(),'event':'push','launch':'arbitrary'})
    with pytest.raises(ValueError):authorize(hold(),**{**args(),'event':'push','launch':REQUEST_ID,'mode':'production'})


def test_push_pilot_cannot_launch_other_cases():
    from scripts.portao_validacao_privada_e405 import REQUEST_ID
    with pytest.raises(ValueError,match='PILOTO-ESCOPO'):
        authorize(hold(),**{**args('respiracao'),'event':'push','launch':REQUEST_ID})


def test_consolidated_one_shot_private_only():
    from scripts.portao_validacao_privada_e405 import CONSOLIDATED_BRANCH,CONSOLIDATED_REQUEST,CONSOLIDATED_ID,CASES,validate_launch
    ref='refs/heads/'+CONSOLIDATED_BRANCH
    d={'schema':'coringa.validation.private.launch.v1','id':CONSOLIDATED_ID,'cases':list(CASES),'mode':'private_validation','publish':False,'production_release':False}
    kw=dict(ref=ref,attempt='1',event={'ref':ref,'before':'a','after':'b','forced':False,'created':False,'deleted':False},before='a',after='b',parent='a',changed='A\t'+CONSOLIDATED_REQUEST)
    assert validate_launch(d,**kw)==CONSOLIDATED_ID
    for case in CASES:
        q=authorize(hold(),**{**args(case),'ref':ref,'event':'push','launch':CONSOLIDATED_ID})
        assert not q['publish'] and not q['paid_api_allowed'] and not q['production_release']
    for patch in ({'event':'workflow_dispatch'},{'mode':'production'},{'launch':'arbitrary'},{'ref':'refs/heads/main'},{'case':'ondas'}):
        with pytest.raises(ValueError):authorize(hold(),**{**args(),'ref':ref,'event':'push','launch':CONSOLIDATED_ID,**patch})
    for patch in ({'attempt':'2'},{'changed':'M\t'+CONSOLIDATED_REQUEST},{'changed':'A\t'+CONSOLIDATED_REQUEST+'\nM\tother.py'}):
        with pytest.raises(ValueError):validate_launch(d,**{**kw,**patch})
    h=hold();h['private_validation']['consolidated_validation']['paid_api_allowed']=True
    with pytest.raises(ValueError):authorize(h,**{**args(),'ref':ref,'event':'push','launch':CONSOLIDATED_ID})


def test_final_one_shot_private_only():
    from scripts.portao_validacao_privada_e405 import FINAL_BRANCH,FINAL_REQUEST,FINAL_ID,CASES,validate_launch
    ref='refs/heads/'+FINAL_BRANCH
    d={'schema':'coringa.validation.private.launch.v1','id':FINAL_ID,'cases':list(CASES),'mode':'private_validation','publish':False,'production_release':False}
    kw=dict(ref=ref,attempt='1',event={'ref':ref,'before':'a','after':'b','forced':False,'created':False,'deleted':False},before='a',after='b',parent='a',changed='A\t'+FINAL_REQUEST)
    assert validate_launch(d,**kw)==FINAL_ID
    for case in CASES:
        q=authorize(hold(),**{**args(case),'ref':ref,'event':'push','launch':FINAL_ID})
        assert not q['publish'] and not q['paid_api_allowed'] and not q['production_release']
    for patch in ({'event':'workflow_dispatch'},{'mode':'production'},{'launch':'arbitrary'},{'case':'ondas'},{'vision':'wrong'}):
        with pytest.raises(ValueError):authorize(hold(),**{**args(),'ref':ref,'event':'push','launch':FINAL_ID,**patch})
    for patch in ({'attempt':'2'},{'changed':'M\t'+FINAL_REQUEST},{'changed':'A\t'+FINAL_REQUEST+'\nM\tother.py'}):
        with pytest.raises(ValueError):validate_launch(d,**{**kw,**patch})
    h=hold();h['private_validation']['final_validation']['paid_api_allowed']=True
    with pytest.raises(ValueError):authorize(h,**{**args(),'ref':ref,'event':'push','launch':FINAL_ID})


def test_pilot_retomada_jubartes_um_unico_pedido():
    from scripts.portao_validacao_privada_e405 import FINAL_BRANCH,PILOT_REQUEST,PILOT_ID,PILOT_CASES,validate_launch
    ref='refs/heads/'+FINAL_BRANCH
    d={'schema':'coringa.validation.private.launch.v1','id':PILOT_ID,'cases':list(PILOT_CASES),'mode':'private_validation','publish':False,'production_release':False}
    kw=dict(ref=ref,attempt='1',event={'ref':ref,'before':'a','after':'b','forced':False,'created':False,'deleted':False},before='a',after='b',parent='a',changed='A\t'+PILOT_REQUEST)
    assert validate_launch(d,**kw)==PILOT_ID
    assert authorize(hold(),**{**args('jubartes'),'ref':ref,'event':'push','launch':PILOT_ID})['case']=='jubartes'
    for case in ('estuario','hidro_reversivel'):
        with pytest.raises(ValueError):authorize(hold(),**{**args(case),'ref':ref,'event':'push','launch':PILOT_ID})
    for patch in ({'attempt':'2'},{'changed':'M\t'+PILOT_REQUEST}):
        with pytest.raises(ValueError):validate_launch(d,**{**kw,**patch})


def test_latest_pilot_retomada_jubartes_um_unico_pedido():
    from scripts.portao_validacao_privada_e405 import FINAL_BRANCH,LATEST_REQUEST,LATEST_ID,validate_launch
    from scripts.retomar_aquisicao_preservada_e405 import source_for_launch
    ref='refs/heads/'+FINAL_BRANCH
    d={'schema':'coringa.validation.private.launch.v1','id':LATEST_ID,'cases':['jubartes'],'mode':'private_validation','publish':False,'production_release':False}
    kw=dict(ref=ref,attempt='1',event={'ref':ref,'before':'a','after':'b','forced':False,'created':False,'deleted':False},before='a',after='b',parent='a',changed='A\t'+LATEST_REQUEST)
    assert validate_launch(d,**kw)==LATEST_ID
    assert source_for_launch(LATEST_ID)==(47424519815,'5c79aed3c693',469718786)
    a={**args('jubartes'),'ref':ref,'event':'push','launch':LATEST_ID}
    q=authorize(hold(),**a)
    assert q['case']=='jubartes' and not q['publish'] and not q['paid_api_allowed'] and not q['production_release']
    for case in ('estuario','hidro_reversivel'):
        with pytest.raises(ValueError):authorize(hold(),**{**a, 'case':case})
    for patch in ({'attempt':'2'},{'changed':'M\t'+LATEST_REQUEST},{'changed':'A\t'+LATEST_REQUEST+'\nM\tother.py'}):
        with pytest.raises(ValueError):validate_launch(d,**{**kw,**patch})
    h=hold();h['private_validation']['latest_pilot_validation']['paid_api_allowed']=True
    with pytest.raises(ValueError):authorize(h,**a)


def test_scientific_resume_one_shot_private_only():
    from scripts.portao_validacao_privada_e405 import FINAL_BRANCH,SCIENTIFIC_REQUEST,SCIENTIFIC_ID,validate_launch
    from scripts.retomar_aquisicao_preservada_e405 import source_for_launch
    ref='refs/heads/'+FINAL_BRANCH
    d={'schema':'coringa.validation.private.launch.v1','id':SCIENTIFIC_ID,'cases':['jubartes'],'mode':'private_validation','publish':False,'production_release':False}
    kw=dict(ref=ref,attempt='1',event={'ref':ref,'before':'a','after':'b','forced':False,'created':False,'deleted':False},before='a',after='b',parent='a',changed='A\t'+SCIENTIFIC_REQUEST)
    assert validate_launch(d,**kw)==SCIENTIFIC_ID
    assert source_for_launch(SCIENTIFIC_ID)==(47460819647,'97ad4112d731',469919528)
    a={**args('jubartes'),'ref':ref,'event':'push','launch':SCIENTIFIC_ID}
    q=authorize(hold(),**a)
    assert not q['publish'] and not q['paid_api_allowed'] and not q['production_release']
    for case in ('estuario','hidro_reversivel'):
        with pytest.raises(ValueError):authorize(hold(),**{**a,'case':case})
    with pytest.raises(ValueError):validate_launch(d,**{**kw,'attempt':'2'})
    h=hold();h['private_validation']['scientific_resume_validation']['paid_api_allowed']=True
    with pytest.raises(ValueError):authorize(h,**a)


def test_promise_resume_one_shot_private_only():
    from scripts.portao_validacao_privada_e405 import FINAL_BRANCH,PROMISE_REQUEST,PROMISE_ID,validate_launch
    from scripts.retomar_aquisicao_preservada_e405 import source_for_launch
    ref='refs/heads/'+FINAL_BRANCH
    d={'schema':'coringa.validation.private.launch.v1','id':PROMISE_ID,'cases':['jubartes'],'mode':'private_validation','publish':False,'production_release':False}
    kw=dict(ref=ref,attempt='1',event={'ref':ref,'before':'a','after':'b','forced':False,'created':False,'deleted':False},before='a',after='b',parent='a',changed='A\t'+PROMISE_REQUEST)
    assert validate_launch(d,**kw)==PROMISE_ID
    assert source_for_launch(PROMISE_ID)==(47930527034,'0f61f1e1d3e4',472959262)
    a={**args('jubartes'),'ref':ref,'event':'push','launch':PROMISE_ID}
    q=authorize(hold(),**a)
    assert not q['publish'] and not q['paid_api_allowed'] and not q['production_release']
    for case in ('estuario','hidro_reversivel'):
        with pytest.raises(ValueError):authorize(hold(),**{**a,'case':case})
    with pytest.raises(ValueError):validate_launch(d,**{**kw,'attempt':'2'})
    h=hold();h['private_validation']['promise_resume_validation']['paid_api_allowed']=True
    with pytest.raises(ValueError):authorize(h,**a)


def test_window_resume_acquisition_only():
    from scripts.portao_validacao_privada_e405 import FINAL_BRANCH,WINDOW_REQUEST,WINDOW_ID,validate_launch
    from scripts.retomar_aquisicao_preservada_e405 import source_for_launch
    ref='refs/heads/'+FINAL_BRANCH
    d={'schema':'coringa.validation.private.launch.v1','id':WINDOW_ID,'cases':['jubartes'],'mode':'private_validation','publish':False,'production_release':False}
    kw=dict(ref=ref,attempt='1',event={'ref':ref,'before':'a','after':'b','forced':False,'created':False,'deleted':False},before='a',after='b',parent='a',changed='A\t'+WINDOW_REQUEST)
    assert validate_launch(d,**kw)==WINDOW_ID
    assert source_for_launch(WINDOW_ID)==(47976298466,'254fc86315ed',473184806)
    a={**args('jubartes'),'ref':ref,'event':'push','launch':WINDOW_ID}
    q=authorize(hold(),**a)
    assert q['acquisition_only'] and not q['publish'] and not q['paid_api_allowed']
    with pytest.raises(ValueError):authorize(hold(),**{**a,'case':'estuario'})
    h=hold();h['private_validation']['window_resume_validation']['acquisition_only']=False
    with pytest.raises(ValueError):authorize(h,**a)
