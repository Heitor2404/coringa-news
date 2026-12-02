import pytest
from scripts.operacao_integral_e405 import select,quotas
from scripts.audio_integral_e405 import errors
from src.v4 import orcamento_visao as O
@pytest.mark.parametrize('case',['gelo_paisagem','kilauea','eolica','ondas'])
def test_registered_selection(case):
    r=select(case);assert r['case_id']==case and not r['publish'] and len(r['spec_sha256'])==64 and r['title']
def test_arbitrary_path_refused():
    with pytest.raises(ValueError):select('../../main')
def test_existing_quota_only(tmp_path):
    v=O.ArmazemLocal(tmp_path/'v.json');t=O.ArmazemLocal(tmp_path/'t.json')
    O.abrir('vision',limite_logico=3,limite_operacoes=4,armazem=v)
    O.abrir('tts-fixture',limite_logico=2,limite_operacoes=2,max_operacoes_por_chamada=1,armazem=t)
    def saldo(x):return O.saldo(x,armazem=v if x=='vision' else t)
    assert quotas('vision','tts-fixture',saldo=saldo)['attempt_cap']==2
    for _ in range(2):O.reservar('vision','qa',armazem=v)
    with pytest.raises(O.SaldoEsgotado):quotas('vision','tts-fixture',saldo=saldo)
    with pytest.raises(ValueError):quotas('tts-fixture','tts-fixture',saldo=saldo)
    with pytest.raises(RuntimeError):O.abrir('vision',limite_logico=3,limite_operacoes=4,max_operacoes_por_chamada=1,armazem=v)
def test_audio_thresholds():
    good={'lufs':-14,'pico':-1.2,'taxa_hz':48000,'canais':1}
    assert errors(good)==[]
    for bad in ({'lufs':-20},{'pico':-.5},{'taxa_hz':24000},{'lufs':float('nan')},{'pico':None}):assert errors({**good,**bad})

@pytest.mark.parametrize('case',['estuario','hidro_reversivel','respiracao'])
def test_private_selection_scoped(case):
    assert select(case,mode='private_validation')['case_id']==case
    with pytest.raises(ValueError):select(case)
    with pytest.raises(ValueError):select('ondas',mode='private_validation')
