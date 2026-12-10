import json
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

@pytest.mark.parametrize('case',['estuario','hidro_reversivel','jubartes'])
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


def test_livros_comerciais_abertos_uma_vez_sem_cota(monkeypatch):
    from scripts import operacao_integral_e405 as OP
    import scripts.portao_validacao_privada_e405 as P
    monkeypatch.setattr(P,'commercial_cases',lambda hold=None:('tibete_avioes',))
    docs={}
    class Arm:
        def __init__(s,k):s.k=k
        def aplicar(s,fn):
            novo,res=fn(docs.get(s.k))
            if novo is not None:docs[s.k]=novo
            return res
    class St:
        created=[]
        def __init__(s,scope,token):s.scope=scope
        def read(s):
            if s.scope in docs:return docs[s.scope],'h'
            raise RuntimeError('COFRE_HTTP_404 GET /contents/x')
        def create(s,state):docs[s.scope]=state;St.created.append(s.scope)
    books={'vision':'e405-validacao-tibete-avioes','tts':'tts-e405-validacao-tibete-avioes','acquisition':'e405-validacao-tibete-avioes-acq'}
    assert OP.abrir_livros_comerciais('tibete_avioes',books,'t',armazem=Arm,store=St)
    assert docs['tts-e405-validacao-tibete-avioes']['limite_logico']==2 and all(d.get('politica')=='CONTABILIZACAO_SEM_COTA' for d in docs.values())
    antes=json.dumps(docs,sort_keys=True)
    OP.abrir_livros_comerciais('tibete_avioes',books,'t',armazem=Arm,store=St)
    assert json.dumps(docs,sort_keys=True)==antes and St.created==['e405-validacao-tibete-avioes-acq']
    assert not OP.abrir_livros_comerciais('hidro_reversivel',books,'t',armazem=Arm,store=St)
