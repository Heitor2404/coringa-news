"""E406: the sanitized planning table reproduces the bridge's own options."""
from copy import deepcopy

from src.v4.formatos import ponte_cobertura_filme as P
from tests.test_narrativa_evidencia_e406 import _cand


def test_tabela_expoe_opcoes_revalidacao_e_conflitos_sem_urls(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    stage = tmp_path / 'stage_documental'; stage.mkdir()
    monkeypatch.setattr(P, 'revalidar_reserva', lambda n, c: n['id'] == 'A')
    a0, a1 = _cand(stage, 'A', 0, (200, 30, 30)), _cand(stage, 'A', 1, (20, 160, 40))
    need = {'id': 'A', 'necessidade': 'registro', 'mostrar': 'animal A', 'fatos': ['fA'], 'exigir_evidencia_direta': True, 'evidencia_visual': 'estatica'}
    slot = {**need, 'id': 'A_s1', 'slot_de': 'A', 'opcional': True}
    row = {'necessidade_id': 'A', 'estado': 'CANDIDATO_PRIVADO_REVISADO', 'selecionado': ['commons', 'A-0'], 'rodadas': [{'pesquisa': {'candidatos': [a0, a1]}}]}
    report = {'publish': False, 'triagem': [need, slot], 'cobertura': [row, {**deepcopy(row), 'necessidade_id': 'A_s1'}]}
    aud = {}
    P.preparar_cobertura(report, {'chapters': [{'needs': ['A', 'A_s1']}]}, minimo_s=0, auditoria=aud)
    assert set(aud['opcoes']) == {'A', 'A_s1'} and aud['base'] == {'A': 'A', 'A_s1': 'A'}
    assert [o['primario'] for o in aud['opcoes']['A_s1']] == [False, False]
    # the same photo for base and slot is an exclusivity conflict
    assert ['A#0', 'A_s1#0'] in aud['conflitos'] and ['A#1', 'A_s1#1'] in aud['conflitos']
    assert 'http' not in str(aud)
