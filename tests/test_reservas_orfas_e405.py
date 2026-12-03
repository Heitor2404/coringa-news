"""R08 — reservas órfãs: só fecha quando a execução dona está comprovadamente encerrada."""
import threading

import pytest

from src.v4 import orcamento_visao as O


def _livro(tmp_path):
    arm = O.ArmazemLocal(tmp_path / 'l.json')
    O.abrir('e405-x', limite_logico=0, limite_operacoes=0, max_operacoes_por_chamada=3, armazem=arm)
    arm.aplicar(lambda lv: ({**lv, 'politica': 'CONTABILIZACAO_SEM_COTA'}, None))
    return arm


def _ev(arm):
    return arm.aplicar(lambda lv: (None, lv['eventos']))


def test_execucao_ativa_ha_muito_tempo_nao_e_reconciliada(tmp_path):
    arm = _livro(tmp_path)
    O.reservar('e405-x', 'geral', execucao='111-1', armazem=arm)
    r = O.reconciliar_orfas('e405-x', execucao_atual='222-1', status=lambda e: 'ATIVA', armazem=arm, agora=10**10)
    assert r['reservas_orfas_reconciliadas'] == [] and r['reservas_preservadas'][0]['estado_execucao'] == 'ATIVA'


@pytest.mark.parametrize('estado', ['CANCELADA', 'CONCLUIDA'])
def test_execucao_encerrada_e_reconciliada_no_pior_caso(tmp_path, estado):
    arm = _livro(tmp_path)
    t = O.reservar('e405-x', 'geral', execucao='111-1', armazem=arm)
    with pytest.raises(O.SaldoEsgotado, match='RESERVA-NAO-LIQUIDADA'):
        O.reservar('e405-x', 'geral', execucao='222-1', armazem=arm)
    r = O.reconciliar_orfas('e405-x', execucao_atual='222-1', status=lambda e: estado, armazem=arm)
    assert r['reservas_orfas_reconciliadas'] == [t['id']] and r['operacoes_consumidas'] == 3
    e = _ev(arm)[0]
    assert e['orfa'] is True and e['ok'] is None and e['estado_execucao_dona'] == estado and e['execucao'] == '111-1'
    O.reservar('e405-x', 'geral', execucao='222-1', armazem=arm)


def test_status_indisponivel_nao_presume_cancelamento(tmp_path, monkeypatch):
    arm = _livro(tmp_path)
    O.reservar('e405-x', 'geral', execucao='111-1', armazem=arm)
    import subprocess
    monkeypatch.setattr(subprocess, 'run', lambda *a, **k: (_ for _ in ()).throw(OSError('sem rede')))
    r = O.reconciliar_orfas('e405-x', execucao_atual='222-1', armazem=arm)  # status real (gh) indisponível
    assert r['reservas_orfas_reconciliadas'] == [] and r['reservas_preservadas'][0]['estado_execucao'] == 'DESCONHECIDA'


def test_mesmo_run_com_attempt_diferente(tmp_path):
    arm = _livro(tmp_path)
    t1 = O.reservar('e405-x', 'geral', execucao='111-1', armazem=arm)
    O.liquidar('e405-x', t1['id'], operacoes=1, armazem=arm)
    t = O.reservar('e405-x', 'geral', execucao='111-1', armazem=arm)
    seen = []
    r = O.reconciliar_orfas('e405-x', execucao_atual='111-2', status=lambda e: seen.append(e) or 'CANCELADA', armazem=arm)
    assert seen == ['111-1'] and r['reservas_orfas_reconciliadas'] == [t['id']]  # attempt 1 encerrado, attempt 2 é outro dono
    t3 = O.reservar('e405-x', 'geral', execucao='111-2', armazem=arm)
    r = O.reconciliar_orfas('e405-x', execucao_atual='111-2', status=lambda e: pytest.fail('própria execução'), armazem=arm)
    assert r['reservas_orfas_reconciliadas'] == []


def test_dois_reconciliadores_concorrentes_nao_duplicam_contabilidade(tmp_path):
    arm = _livro(tmp_path)
    O.reservar('e405-x', 'geral', execucao='111-1', armazem=arm)
    out = []
    ts = [threading.Thread(target=lambda n=n: out.append(O.reconciliar_orfas('e405-x', execucao_atual=f'30{n}-1', status=lambda e: 'CONCLUIDA', armazem=arm))) for n in range(2)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert sum(len(r['reservas_orfas_reconciliadas']) for r in out) == 1
    assert O.saldo('e405-x', armazem=arm)['operacoes_consumidas'] == 3


def test_status_github_interpreta_api(monkeypatch):
    import json, subprocess
    class R:
        def __init__(s, j): s.returncode, s.stdout = 0, json.dumps(j)
    calls = []
    def fake(args, **k):
        calls.append(args[2]); return R({'status': 'completed', 'conclusion': 'cancelled'})
    monkeypatch.setattr(subprocess, 'run', fake)
    assert O.status_execucao_github('123-2') == 'CANCELADA' and calls[-1].endswith('/runs/123/attempts/2')
    monkeypatch.setattr(subprocess, 'run', lambda a, **k: R({'status': 'in_progress'}))
    assert O.status_execucao_github('123-2') == 'ATIVA'
    assert O.status_execucao_github('local') == 'DESCONHECIDA'


def test_operacao_canonica_reconcilia_antes_de_conferir_livros():
    src = open('scripts/operacao_integral_e405.py', encoding='utf8').read()
    assert src.index('O.reconciliar_orfas') < src.index('q=quotas(')
