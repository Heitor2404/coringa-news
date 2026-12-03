"""R08 — reservas órfãs após cancelamento não travam o livro e não somem da contabilidade."""
import time

import pytest

from src.v4 import orcamento_visao as O


def _livro(tmp_path):
    arm = O.ArmazemLocal(tmp_path / 'l.json')
    O.abrir('e405-x', limite_logico=0, limite_operacoes=0, max_operacoes_por_chamada=3, armazem=arm)
    arm.aplicar(lambda lv: ({**lv, 'politica': 'CONTABILIZACAO_SEM_COTA'}, None))
    return arm


def test_reserva_de_run_cancelado_trava_e_e_reconciliada_no_pior_caso(tmp_path):
    arm = _livro(tmp_path)
    t = O.reservar('e405-x', 'geral', execucao='111', armazem=arm)  # runner cancelado antes de liquidar
    with pytest.raises(O.SaldoEsgotado, match='RESERVA-NAO-LIQUIDADA'):
        O.reservar('e405-x', 'geral', execucao='222', armazem=arm)
    antes = O.saldo('e405-x', armazem=arm)['operacoes_consumidas']
    r = O.reconciliar_orfas('e405-x', execucao_atual='222', agora=time.time() + 3600, armazem=arm)
    assert r['reservas_orfas_reconciliadas'] == [t['id']] and r['reservas_nao_liquidadas'] == 0
    assert r['operacoes_consumidas'] == antes == 3  # nada apagado, pior caso preservado
    ev = arm.aplicar(lambda lv: (None, lv['eventos'][0]))
    assert ev['orfa'] is True and ev['ok'] is None and ev['execucao'] == '111'
    O.reservar('e405-x', 'geral', execucao='222', armazem=arm)


def test_reserva_recente_ou_da_propria_execucao_nao_e_tocada(tmp_path):
    arm = _livro(tmp_path)
    O.reservar('e405-x', 'geral', execucao='111', armazem=arm)
    r = O.reconciliar_orfas('e405-x', execucao_atual='222', armazem=arm)  # idade < 15 min
    assert r['reservas_orfas_reconciliadas'] == [] and r['reservas_nao_liquidadas'] == 1
    r = O.reconciliar_orfas('e405-x', execucao_atual='111', agora=time.time() + 3600, armazem=arm)
    assert r['reservas_orfas_reconciliadas'] == []


def test_operacao_canonica_reconcilia_antes_de_conferir_livros():
    src = open('scripts/operacao_integral_e405.py', encoding='utf8').read()
    assert src.index('O.reconciliar_orfas') < src.index('q=quotas(')
