"""P11 — otimização global na seleção de mídia (caso mínimo obrigatório)."""
from pathlib import Path

from src.v3.pacote_biblioteca import sha
from src.v4.formatos import ponte_cobertura_filme as P


def _foto(nome, need):
    src = Path('stage_documental') / nome
    src.parent.mkdir(exist_ok=True)
    if not src.exists():
        src.write_bytes(('fixture ' + nome).encode())
    return {'fonte': 'commons', 'source_id': nome, 'tipo': 'foto', 'pagina': f'https://commons.wikimedia.org/wiki/File:{nome}',
            'credito': 'Author', 'licenca': 'CC0', 'local_source': str(src), 'aquisicao': {'sha256': sha(src), 'width': 800, 'height': 1000},
            'decisao': {'estado': 'PERTINENTE_PRIVADO', 'necessidade_id': need, 'revisao_id': 'r-' + need + nome, 'publicar': False, 'direitos_aprovados': False}}


def _need(i):
    return {'id': i, 'necessidade': 'registro', 'mostrar': 'objeto ' + i, 'fatos': ['f' + i], 'exigir_evidencia_direta': True, 'evidencia_visual': 'estatica'}


def test_caso_minimo_a_usa_v2_e_b_usa_v1(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(P, 'revalidar_reserva', lambda n, c: True)
    a1, a2, b1 = _foto('v1.jpg', 'A'), _foto('v2.jpg', 'A'), _foto('v1.jpg', 'B')
    report = {'publish': False, 'triagem': [_need('A'), _need('B')], 'cobertura': [
        {'necessidade_id': 'A', 'estado': 'CANDIDATO_PRIVADO_REVISADO', 'selecionado': ['commons', 'v1.jpg'], 'rodadas': [{'pesquisa': {'candidatos': [a2, a1]}}]},
        {'necessidade_id': 'B', 'estado': 'CANDIDATO_PRIVADO_REVISADO', 'selecionado': ['commons', 'v1.jpg'], 'rodadas': [{'pesquisa': {'candidatos': [b1]}}]}]}
    chosen, gate = P.preparar_cobertura(report, {'chapters': [{'needs': ['A', 'B']}]}, minimo_s=1.4)
    assert chosen['A']['candidate']['source_id'] == 'v2.jpg'
    assert chosen['B']['candidate']['source_id'] == 'v1.jpg'
    assert gate['pronto_para_tts'] and gate['planejamento_global']['cobertas_no_plano'] == 2


def test_sem_competicao_preserva_o_primario(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    calls = []
    monkeypatch.setattr(P, 'revalidar_reserva', lambda n, c: calls.append(c['source_id']) or True)
    a1, a2, b3 = _foto('v1.jpg', 'A'), _foto('v2.jpg', 'A'), _foto('v3.jpg', 'B')
    report = {'publish': False, 'triagem': [_need('A'), _need('B')], 'cobertura': [
        {'necessidade_id': 'A', 'estado': 'CANDIDATO_PRIVADO_REVISADO', 'selecionado': ['commons', 'v1.jpg'], 'rodadas': [{'pesquisa': {'candidatos': [a2, a1]}}]},
        {'necessidade_id': 'B', 'estado': 'CANDIDATO_PRIVADO_REVISADO', 'selecionado': ['commons', 'v3.jpg'], 'rodadas': [{'pesquisa': {'candidatos': [b3]}}]}]}
    chosen, _ = P.preparar_cobertura(report, {'chapters': [{'needs': ['A', 'B']}]}, minimo_s=1.4)
    assert chosen['A']['candidate']['source_id'] == 'v1.jpg' and chosen['B']['candidate']['source_id'] == 'v3.jpg'
    assert calls == []  # nenhuma revalidação de reserva sem necessidade


def _v(sha_, b, e, page=None, facts=('f',), action=None):
    return {'kind': 'video', 'page': page or 'p-' + sha_, 'sha': sha_, 'range': (b, e, list(facts), action or {'acao': str(b)})}


def test_janelas_disjuntas_do_mesmo_video_podem_coexistir():
    el = {'A': [(0, _v('s', 0, 3.8, facts=('a',)), 3.8)], 'B': [(0, _v('s', 10, 13.8, facts=('b',)), 3.8)]}
    pick, audit = P.planejar_global(['A', 'B'], el)
    assert pick == {'A': 0, 'B': 0} and audit['exato']


def test_janelas_sobrepostas_conflitam_e_planejador_maximiza_cobertura():
    el = {'A': [(0, _v('s', 0, 3.8), 3.8), (1, _v('t', 0, 3.8), 3.8)],
          'B': [(0, _v('s', 2, 5.8, facts=('g',)), 3.8)]}
    pick, _ = P.planejar_global(['A', 'B'], el)
    assert pick == {'A': 1, 'B': 0}


def test_orcamento_de_nos_devolve_plano_valido():
    el = {f'n{k}': [(j, _v(f's{j}', 0, 3.8, page=f'p{j}'), 3.8) for j in range(6)] for k in range(12)}
    pick, audit = P.planejar_global(list(el), el, max_nos=200)
    used = [el[i][pick[i]][1]['sha'] for i in pick]
    assert len(used) == len(set(used)) and not audit['exato'] and len(pick) >= 6
