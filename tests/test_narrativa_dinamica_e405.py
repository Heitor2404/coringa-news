"""§737 A1/B1 — pauta fixa x aberta, comparação de ângulos, realimentação
narrativa ao diretor único e salvaguardas das propostas por observação."""
from src.v4 import aquisicao_dirigida_e405 as AQ
from src.v4.formatos import asset_first_e405 as A
from tests.test_selecao_narrativa_e405 import _case, _report, _bridge, DESC


def _angulos(c, titulos):
    c['editorial_asset_first']['authorized_angles'] = [{'title': t, 'core_units': cu, 'allowed_units': al} for t, cu, al in titulos]
    return c


def test_pauta_fixa_inviavel_bloqueia_sem_trocar_de_angulo():
    c = _angulos(_case(DESC), [('Outro ângulo', ['f:3'], ['f:2', 'f:3'])])
    c['editorial_asset_first']['pauta'] = 'fixa'
    c['editorial_asset_first']['core_units'] = ['f:1']
    _, new, _, gate, audit = A.choose(_report(c, ['f:2', 'f:3']), c, _bridge, minimum=2)
    assert not audit['applied'] and audit['bloqueio'] == 'PAUTA_FIXA_INVIAVEL' and audit['pauta'] == 'FIXA'
    assert 'selected_title' not in audit and not gate['pronto_para_tts']
    assert audit['diagnostico_unidades'] == {'f:1': 'SEM_NECESSIDADE_VINCULADA'}


def test_pauta_aberta_compara_angulos_por_evidencia_nao_por_ordem():
    c = _angulos(_case(DESC), [('Curto', ['f:2'], ['f:2']), ('Completo', ['f:2'], ['f:2', 'f:3'])])
    c['editorial_asset_first']['core_units'] = ['f:1']
    _, new, _, gate, audit = A.choose(_report(c, ['f:2', 'f:3']), c, _bridge, minimum=2)
    assert audit['applied'] and audit['selected_title'] == 'Completo'
    assert audit['angle_comparison'] == 'EVIDENCIA_DINAMICA_CAPACIDADE_AMPLITUDE'
    assert [d['title'] for d in audit['alternative_evaluations']] == ['Curto', 'Completo']


def test_lacunas_narrativas_apontam_gancho_filmado_e_diretor_prioriza():
    c = _case(DESC)
    rep = _report(c, ['f:2', 'f:3'])

    def ponte_fotos(r, cc):
        return {n['id']: {'kind': 'photo', 'cap': 3.8, 'min': 1.4} for n in r['triagem']}, {'pronto_para_tts': True, 'capacidade_s': 7.6, 'diagnostico_direcao': {}}
    # register the af- needs as director needs so the dry run sees them
    tri = rep['triagem']
    c['editorial_asset_first']['review_units'] = {n['id']: k for n, k in zip(tri, ['f:2', 'f:3'])}
    for n in tri:
        n['id'] = 'r' + n['id']
    c['editorial_asset_first']['review_units'] = {('r' + k): v for k, v in c['editorial_asset_first']['review_units'].items()}
    rows = [{**r, 'necessidade_id': 'r' + r['necessidade_id']} for r in rep['cobertura']]
    lac = A.lacunas_narrativas(c, tri, rows, ponte_fotos, minimum=2)
    assert lac['precisa_gancho_filmado'] and 'f:2' in lac['unidades_faltantes']
    assert lac['necessidades_prioritarias']
    # the director puts the narrative's blocking need first
    calls = []
    amb = AQ.Ambiente(local=lambda n: [], inspecionar=lambda c_, n: {}, planejar=lambda s: ({}, {}), pode_continuar=lambda: True,
                      narrativa=lambda snap: (calls.append(1), {'necessidades_prioritarias': [tri[1]['id']], 'capacidade_viavel_s': 3})[1])
    case = {'chapters': [{'speech': 'a b c', 'needs': [n['id'] for n in tri]}]}
    d = AQ.DiretorAquisicao(case, tri, amb)
    d.avaliar()
    assert calls and d.proximo() == tri[1]['id']
    assert any(x['acao'] == 'REALIMENTACAO_NARRATIVA' for x in d.log)


def test_propostas_por_observacao_salvaguardas():
    c = _case(DESC)
    need = {'id': 'n0', 'necessidade': 'registro', 'fatos': ['f'], 'mostrar': 'x', 'evidencia_visual': 'movimento'}
    c['editorial_asset_first']['review_units'] = {'n0': 'f:2'}
    c['editorial_asset_first']['motion_units'] = ['f:3']
    tri = [need]
    texto = {'resposta': {'inspecao': 'Baleias fecham o cardume por baixo com bolhas em espiral; pesquisadores descreveram comportamento.'}}
    sem_sha = {'tipo': 'video', 'revisao': texto}
    assert A.propostas_por_observacao(c, tri, need, sem_sha) == []
    foto = {'tipo': 'foto', 'revisao': texto, 'aquisicao': {'sha256': 'b' * 64}}
    novas = A.propostas_por_observacao(c, tri, need, foto)
    assert all(n['proposta_dinamica']['unidade'] != 'f:3' for n in novas), 'foto não demonstra ação'
    assert all(n['proposta_dinamica']['unidade'] != 'f:2' for n in novas), 'mesma unidade da necessidade de origem'
    video = {'tipo': 'video', 'revisao': texto, 'aquisicao': {'sha256': 'c' * 64}}
    novas = A.propostas_por_observacao(c, tri, need, video)
    ids = [n['id'] for n in novas]
    assert 'dyn-f-3-' + 'c' * 12 in ids
    n3 = next(n for n in novas if n['proposta_dinamica']['unidade'] == 'f:3')
    assert n3['candidato_restrito'] and n3['proposta_dinamica']['hipotese'] and n3['proposta_dinamica']['credito_cobertura'] is False
    assert n3['exigir_evidencia_direta'] is True and n3['evidencia_visual'] == 'movimento'
    assert A.propostas_por_observacao(c, tri, need, video) == [], 'IDs estáveis: sem duplicar proposta'
    assert A.registered_scope(c, tri)[n3['id']] == 'f:3'


def test_necessidade_dinamica_restrita_so_inspeciona_os_bytes_observados():
    case = {'chapters': [{'speech': 'x', 'needs': []}], 'editorial_asset_first': {'review_units': {}}}
    buscas = []
    amb = AQ.Ambiente(local=lambda n: [], inspecionar=lambda c, n: {'estado': 'INSUFICIENTE', 'motivo': 'SEM_PERTINENCIA'},
                      planejar=lambda s: ({}, {}), pode_continuar=lambda: True, buscar=lambda n, **k: (buscas.append(n['id']), ([], []))[1])
    d = AQ.DiretorAquisicao(case, [], amb)
    n = {'id': 'dyn-f-3-abc', 'necessidade': 'registro', 'fatos': ['f'], 'mostrar': 'm', 'evidencia_visual': 'movimento', 'candidato_restrito': True,
         'proposta_dinamica': {'origem': 'OBSERVACAO_DE_MIDIA_REVISADA'}}
    c = {'fonte': 'commons', 'source_id': 'v1', 'tipo': 'video', 'titulo': 'unrelated title', 'aquisicao': {'sha256': 'a' * 64}}
    assert d.adicionar(n, candidatos=[c]) and not d.adicionar(n)
    assert d.passo(n['id']) == 'REJEITADA' and d.passo(n['id']) == 'ESGOTADA'
    assert buscas == [] and d.cont['necessidades_dinamicas'] == 1
