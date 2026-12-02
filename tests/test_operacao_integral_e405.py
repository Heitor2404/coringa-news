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


def test_matrix_evidence_names_are_scoped_to_case():
    from pathlib import Path
    workflow=Path('.github/workflows/qa-documentario-integral-e254.yml').read_text()
    for prefix in ('review-e254-coverage-', 'review-e254-', 'e254-'):
        assert '"'+prefix+'${E405_CASE_SLUG}-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"' in workflow
        assert '"'+prefix+'${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"' not in workflow
    assert 'export CORINGA_ACQUISITION_ATTEMPT="e254-${E405_CASE_SLUG}-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"' in workflow
    assert "os.environ['E405_CASE']+']: BLOQUEADO" in workflow


def test_all_case_slugs_pass_real_ledger_and_archive_contracts():
    import re
    from scripts.operacao_integral_e405 import case_slug,CASES,PRIVATE_CASES
    from src.v4.reserva_aquisicao import ident
    slugs=[case_slug(c) for c in (*CASES,*PRIVATE_CASES)]
    assert len(set(slugs))==len(slugs)
    for slug in slugs:
        assert ident('e254-'+slug+'-46813493897-1')
        assert re.fullmatch(r'review-[a-z0-9-]+','review-e254-atlas-'+slug+'-n1-2-46813493897-1')
    assert case_slug('hidro_reversivel')=='hidro-reversivel'
    with pytest.raises(ValueError):case_slug('wrong_case')
