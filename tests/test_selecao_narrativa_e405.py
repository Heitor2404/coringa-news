"""P02/P14 — seletor narrativo por dependência semântica; metadados como prioridade."""
import pytest

from src.v4.formatos import asset_first_e405 as A


def _case(desc, deps=None):
    p = {'schema': A.VERSION, 'core_units': ['f:2'], 'motion_units': [], 'subject_queries': ['whale feeding']}
    if deps is not None:
        p['unit_dependencies'] = deps
    return {'id': 'x', 'tema': 'Tema', 'fatos': [{'id': 'f', 'descricao': desc, 'fonte': 'https://example.org/s'}],
            'necessidades': [], 'chapters': [], 'editorial_asset_first': p}


def _report(c, covered_units):
    u = A.units(c)
    tri, rows, opts = [], [], []
    for k in covered_units:
        i = 'af-' + k.replace(':', '-')
        page = f'https://example.org/{i}'
        tri.append({'id': i, 'necessidade': 'registro', 'fatos': ['f'], 'mostrar': 'x | Frase factual: ' + u[k]['text'], 'sujeito': 'Baleia',
                    'evidencia_visual': 'movimento', 'papel_visual': 'acao', 'exigir_evidencia_direta': True})
        rows.append({'necessidade_id': i, 'estado': 'CANDIDATO_PRIVADO_REVISADO', 'selecionado': ['commons_video', i],
                     'rodadas': [{'pesquisa': {'candidatos': [{'fonte': 'commons_video', 'source_id': i, 'pagina': page}]}}]})
        opts.append({'id': i, 'unit': k, 'page': page})
    return {'publish': False, 'case': c, 'triagem': tri, 'cobertura': rows, 'asset_first': {'schema': A.VERSION, 'publish': False, 'options': opts}}


def _bridge(r, c):
    chosen = {n['id']: {'kind': 'video', 'cap': 3.8, 'min': 1.4} for n in r['triagem']}
    return chosen, {'pronto_para_tts': True, 'capacidade_s': 3.8 * len(chosen), 'diagnostico_direcao': {}}


DESC = 'Pesquisadores descreveram o comportamento em 1929. As baleias sopram bolhas em espiral. Elas fecham o cardume por baixo.'


def test_frase_anterior_sem_cobertura_nao_bloqueia_frases_independentes():
    """Reproduz o bloqueio: f:1 sem mídia impedia f:2 e f:3 (break no prefixo)."""
    c = _case(DESC)
    _, new, _, gate, audit = A.choose(_report(c, ['f:2', 'f:3']), c, _bridge, minimum=2)
    assert audit['applied'] and audit['selected_units'] == ['f:2', 'f:3']
    assert new['chapters'][0]['speech'] == 'As baleias sopram bolhas em espiral. Elas fecham o cardume por baixo.'
    assert audit['skipped_units'] == [{'unit': 'f:1', 'reason': 'SEM_EVIDENCIA_REVISADA'}]


def test_frase_dependente_nao_entra_sem_o_antecedente():
    """'Elas ...' não pode ficar órfã: sem f:2, f:3 é recusada (pronome sem referente)."""
    c = _case(DESC)
    c['editorial_asset_first']['core_units'] = ['f:3']
    _, _, _, gate, audit = A.choose(_report(c, ['f:3']), c, _bridge, minimum=2)
    assert not audit['applied']
    assert {'unit': 'f:3', 'reason': 'DEPENDENCIA_SEMANTICA_AUSENTE', 'depends_on': ['f:2']} in audit['skipped_units']


def test_dependencia_explicita_do_brief_prevalece():
    c = _case(DESC, deps={'f:2': ['f:1']})
    _, _, _, _, audit = A.choose(_report(c, ['f:2', 'f:3']), c, _bridge, minimum=2)
    assert not audit['applied'] and audit['skipped_units'][1]['depends_on'] == ['f:1']


def test_dependencia_explicita_invalida_e_recusada():
    c = _case(DESC, deps={'f:1': ['f:3']})
    with pytest.raises(ValueError, match='DEPENDENCIAS'):
        A.dependencias(c)


@pytest.mark.parametrize('frase,depende', [
    ('Isso cria uma armadilha.', True), ('Por isso o cardume sobe.', True), ('Depois elas emergem.', True),
    ('Ainda hoje o porto opera.', True), ('As jubartes migram 8 mil km.', False), ('Em 1929, cientistas notaram.', False),
])
def test_heuristica_de_anafora(frase, depende):
    c = _case('Primeira frase. ' + frase)
    assert (A.dependencias(c)['f:2'] == ['f:1']) is depende


@pytest.mark.parametrize('cand,esperado', [
    ({'tipo': 'video', 'pagina': 'https://e/1', 'titulo': 'Whale feeding bubble net'}, 'MATCH'),
    ({'tipo': 'video', 'pagina': 'https://e/2', 'titulo': 'VID_20190312.mp4'}, 'SPARSE'),
    ({'tipo': 'video', 'pagina': 'https://e/3', 'titulo': 'Clip 12', 'descricao': ''}, 'SPARSE'),
    ({'tipo': 'video', 'pagina': 'https://e/4', 'titulo': 'Notre Dame Football highlights'}, 'MISMATCH'),
    ({'tipo': 'video', 'pagina': 'https://e/5', 'titulo': 'Notre Dame Football', 'consulta_origem': 'incategory:"Videos of Megaptera novaeangliae"'}, 'CATEGORY'),
])
def test_metadado_insuficiente_nao_e_veto(cand, esperado):
    c = _case(DESC)
    assert A.metadata_decision(c, [], cand) == esperado


def test_video_com_metadado_esparso_chega_ao_observador_depois_dos_compativeis(monkeypatch):
    from src.v4.formatos import diretor_visual_e202 as D
    monkeypatch.setattr(D, 'triagem_documental', lambda needs, *a, **k: needs)
    c = _case(DESC)
    n = {'id': 'old', 'necessidade': 'registro', 'fatos': ['f'], 'sujeito': 'Baleia', 'mostrar': 'baleias soprando bolhas', 'evidencia_visual': 'movimento', 'papel_visual': 'acao', 'pesquisa': {'consultas_en': ['whale feeding']}}
    c['editorial_asset_first']['review_units'] = {'old': 'f:2'}
    good = {'tipo': 'video', 'pagina': 'https://e/good', 'titulo': 'Whale feeding', 'fonte': 'commons_video', 'source_id': 1}
    sparse = {'tipo': 'video', 'pagina': 'https://e/sparse', 'titulo': 'VID_0001', 'fonte': 'commons_video', 'source_id': 2}
    bad = {'tipo': 'video', 'pagina': 'https://e/bad', 'titulo': 'Notre Dame Football highlights', 'fonte': 'commons_video', 'source_id': 3}
    observed = []
    r = A.run(c, [n], local=lambda n: [sparse, bad, good], search=lambda n: [], reference=lambda n: [], propose=lambda *a: {'options': []},
              observe=lambda cand, prompt: (observed.append(cand['pagina']), {'needs': []})[1], inspect=lambda *a: {'estado': 'INSUFICIENTE'},
              prepare=lambda *a: ({}, {}), can_continue=lambda: True, register_order=lambda *a: None)
    assert observed == ['https://e/good', 'https://e/sparse']
    assert r['asset_first']['metadata_rejected_assets'] == 1
