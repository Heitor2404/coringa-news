"""P09/P15 — falhas de provedores classificadas; falha técnica ≠ rejeição editorial."""
import pytest

from src.v4 import provedores_e405 as PV
from src.v4.formatos import asset_first_e405 as A


@pytest.mark.parametrize('msg,cat', [
    ('429 RESOURCE_EXHAUSTED quotaId GenerateRequestsPerMinutePerProject', PV.LIMITE_TEMPORARIO),
    ('Gemini indisponível: 429 You exceeded your current quota, retry in 12s', PV.LIMITE_TEMPORARIO),
    ('429 RESOURCE_EXHAUSTED quotaId GenerateRequestsPerDayPerProject limit: 0', PV.LIMITE_DIARIO),
    ('503 UNAVAILABLE The model is overloaded', PV.SOBRECARGA),
    ('504 DEADLINE_EXCEEDED', PV.REDE),
    ('HTTPSConnectionPool: Max retries exceeded', PV.REDE),
    ('400 API key not valid. Please pass a valid API key.', PV.CREDENCIAL),
    ('404 models/gemini-x is not found for API version v1beta', PV.MODELO_INDISPONIVEL),
    ('E405-AF-JSON', PV.FORMATO),
    ('E405-PROVEDOR-NAO-GRATUITO', PV.BLOQUEIO_POLITICA),
    ('algo inesperado', PV.INTERNA),
])
def test_classificacao(msg, cat):
    assert PV.classificar(RuntimeError(msg)) == cat


def test_tipo_de_excecao_de_rede_sem_mensagem():
    class ReadTimeout(Exception):
        pass
    assert PV.classificar(ReadTimeout('')) == PV.REDE and PV.transitoria(ReadTimeout(''))


def test_rota_nao_para_por_429_por_minuto_mas_para_por_dia_e_politica():
    r = PV.Rota()
    r.falhou(RuntimeError('429 quota PerMinute'))
    assert r.ativa  # antes: qualquer "429" interrompia o provedor na execução inteira
    r.sucesso()
    r.falhou(RuntimeError('429 RESOURCE_EXHAUSTED PerDay limit: 0'))
    assert not r.ativa and r.parada == PV.LIMITE_DIARIO
    r2 = PV.Rota()
    r2.falhou(RuntimeError('E405-PROVEDOR-NAO-GRATUITO'))
    assert r2.parada == PV.BLOQUEIO_POLITICA


def test_rota_mantem_guarda_contra_laco():
    r = PV.Rota(max_consecutivas=3)
    for _ in range(3):
        r.falhou(RuntimeError('503 UNAVAILABLE'))
    assert not r.ativa and r.parada.startswith('FALHAS_CONSECUTIVAS')


def test_espera_limitada_e_respeita_sugestao():
    assert PV.espera_s(5, PV.SOBRECARGA) == 60.0
    assert PV.espera_s(0, PV.LIMITE_TEMPORARIO, 12.0) == 13.0
    assert PV.espera_s(0, PV.FORMATO) == 0.0
    assert PV.espera_sugerida(RuntimeError('retry in 7.5s')) == 7.5


def _case():
    return {'id': 'x', 'tema': 'Ação documentada', 'fatos': [{'id': 'f', 'descricao': 'O animal emerge para respirar.', 'fonte': 'https://example.org/source'}],
            'necessidades': [{'id': 'old', 'fatos': ['f']}], 'chapters': [{'title': 'Ação', 'needs': ['old']}],
            'editorial_asset_first': {'schema': A.VERSION, 'core_units': ['f:1'], 'motion_units': ['f:1'], 'subject_queries': ['animal surfacing']}}


def _run(monkeypatch, decisions):
    from src.v4.formatos import diretor_visual_e202 as D
    monkeypatch.setattr(D, 'triagem_documental', lambda needs, *a, **k: needs)
    c = _case()
    n = {'id': 'old', 'necessidade': 'registro', 'fatos': ['f'], 'pesquisa': {}}
    v = {'tipo': 'video', 'pagina': 'https://example.org/v', 'fonte': 'commons_video', 'source_id': 'x'}
    i = next(iter(A.inventory([v])))
    option = {'asset': i, 'unit': 'f:1', 'subject': 'Animal', 'show': 'Mostrar animal emergindo para respirar', 'evidence': 'movimento', 'role': 'acao'}
    calls = []

    def inspect(cand, need):
        d = decisions[min(len(calls), len(decisions) - 1)]
        calls.append(need['id'])
        if isinstance(d, Exception):
            raise d
        return dict(d)
    r = A.run(c, [n], local=lambda n: [v], search=lambda n: [v], reference=lambda n: [], propose=lambda *a: {'options': [option]},
              inspect=inspect, prepare=lambda *a: ({}, {}), can_continue=lambda: True, register_order=lambda *a: None)
    return r, calls


def test_falha_transitoria_e_retentada_e_nao_vira_lacuna_definitiva(monkeypatch):
    ok = {'estado': 'INSUFICIENTE', 'motivo': 'SEM_JANELA'}
    r, calls = _run(monkeypatch, [{'estado': 'FALHA_VISAO', 'motivo': 'ServerError:503 UNAVAILABLE', 'categoria_falha': 'SOBRECARGA', 'falha_tecnica': True}, ok])
    assert len(calls) == 2
    ev = [e['wave'] for e in r['asset_first']['events']]
    assert 'TRANSIENT_FAILURE_RETRY_QUEUED' in ev and 'TRANSIENT_FAILURE_RETRY' in ev
    # Só a decisão real (editorial) ficou registrada; a falha técnica não.
    assert r['cobertura'][-1]['rodadas'][0]['cobertura']['trilha'][-1]['decisao']['motivo'] == 'SEM_JANELA'


def test_excecao_de_rede_tambem_e_transitoria(monkeypatch):
    class ReadTimeout(Exception):
        pass
    r, calls = _run(monkeypatch, [ReadTimeout('read timed out'), {'estado': 'INSUFICIENTE'}])
    assert len(calls) == 2


def test_falha_transitoria_persistente_e_limitada_e_marcada_como_tecnica(monkeypatch):
    fail = {'estado': 'FALHA_AQUISICAO', 'motivo': 'Connection reset by peer', 'categoria_falha': 'REDE', 'falha_tecnica': True}
    r, calls = _run(monkeypatch, [fail])
    assert len(calls) == 1 + A.MAX_RETENTATIVAS_TRANSITORIAS
    d = r['cobertura'][-1]['rodadas'][0]['cobertura']['trilha'][-1]['decisao']
    assert d['motivo_final'] == 'FALHA_TECNICA_PERSISTENTE' and d['rejeicao_editorial'] is False


def test_falha_definitiva_de_aquisicao_nao_e_retentada(monkeypatch):
    r, calls = _run(monkeypatch, [{'estado': 'FALHA_AQUISICAO', 'motivo': 'E247-LICENCA-INCOMPATIVEL'}])
    assert len(calls) == 1
