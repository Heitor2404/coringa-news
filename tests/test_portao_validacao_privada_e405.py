import copy,json
from pathlib import Path
import pytest
from scripts.portao_validacao_privada_e405 import authorize
def hold():return json.loads(Path('docs/arquitetura/PORTAO_CONSOLIDACAO_E405.json').read_text())
def args(case='estuario'):
    b='e405-validacao-'+case.replace('_','-')
    return dict(mode='private_validation',case=case,ref='refs/heads/atlas-direcao-visual-20261118',event='workflow_dispatch',vision=b,tts='tts-'+b,acquisition=b)
@pytest.mark.parametrize('case',['estuario','hidro_reversivel','respiracao'])
def test_private_only(case):
    h=hold();q=authorize(h,**args(case))
    assert not q['publish'] and not q['production_release'] and not q['paid_api_allowed']
    assert h['production_hold'] and not h['global_certification']
@pytest.mark.parametrize('patch',[{'mode':'production'},{'case':'ondas'},{'ref':'refs/heads/main'},{'event':'push'},{'vision':'E284-visao-8'},{'tts':'tts-e289-havai'},{'acquisition':'qa-e404-46688891488-1'}])
def test_refuse_other_scope(patch):
    with pytest.raises(ValueError):authorize(hold(),**{**args(),**patch})
@pytest.mark.parametrize('key,value',[('authorized',False),('publish',True),('paid_api_allowed',True),('existing_budget_books_required',False),('production_release',True)])
def test_refuse_changed_exception(key,value):
    h=hold();h['private_validation'][key]=value
    with pytest.raises(ValueError):authorize(h,**args())
