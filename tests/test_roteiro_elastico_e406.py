"""E406 elastic script: the director enlarges, trims and orders the script from
evidence, relevance and the MEASURED narrator rate. Base: the real planning
table of the jubartes (run 48158497866). Options added for reserve needs below
are explicitly HYPOTHETICAL reviewed windows, used only to exercise the
selector; nothing here is presented as acquired media."""
import json
from copy import deepcopy
from pathlib import Path

import pytest

from src.v4.formatos import simulacao_tabela_e406 as S, roteiro_elastico_e406 as RL

T = json.loads(Path('tests/dados/tabela_planejamento_jubartes_48158497866.json').read_text())
F41 = {'dyn-exp-f4-1': {'kind': 'animation_clip', 'cap': 176 / 30, 'min': 176 / 30}}


def com_hipoteses(*reservas):
    t = deepcopy(T)
    specs = {'n7_1': ('f7:1', 'estatica', 'detalhe', 3.8), 'n8_1': ('f8:1', 'estatica', 'detalhe', 3.8),
             'n9_1': ('f9:1', 'movimento', 'acao', 3.8), 'n10_1': ('f10:1', 'movimento', 'acao', 3.8),
             'n10_2': ('f10:2', 'estatica', 'detalhe', 3.8), 'n1_3': ('f1:2', 'movimento', 'acao', 6.0)}
    for k, i in enumerate(reservas):
        unit, ev, papel, cap = specs[i]
        t['necessidades'][i] = {'unit': unit, 'kind_need': 'registro', 'evidencia': ev, 'papel': papel, 'reconstrucao': False,
                                'slot_de': None, 'estado': 'CANDIDATO_PRIVADO_REVISADO'}
        sha = f'{k + 1:x}' * 12
        t['opcoes'][i] = [{'chave': f'{i}#0', 'cap': cap, 'min': 3.0, 'kind': 'video', 'sha12': sha, 'range': [0.0, cap], 'primario': True, 'valida': True}]
    return t


def test_brief_valida_reserva_e_a_reserva_nunca_e_central():
    caso = S.caso_da_pauta('jubartes')
    assert RL.validar(caso) and RL.reserva(caso) == {'f7': 1, 'f8': 1, 'f9': 2, 'f10': 2}
    ruim = deepcopy(caso); ruim['editorial_asset_first']['core_units'].append('f9:1')
    with pytest.raises(ValueError, match='E406-RESERVA-CENTRAL'):
        RL.validar(ruim)
    sem = deepcopy(caso); sem['fatos'][1]['curadoria_documental']['estado'] = 'RASCUNHO'
    with pytest.raises(ValueError, match='E406-RESERVA-SEM-CURADORIA'):
        RL.validar(sem)


def test_reserva_com_imagem_amplia_o_roteiro_ate_a_faixa_sem_texto_novo():
    _, _, _, antes = S.simular(T, 'jubartes', nativos_extra=F41)
    assert antes['reason'] == 'FALA_VERIFICADA_CURTA_PARA_MINIMO'
    novo, _, _, a = S.simular(com_hipoteses('n9_1', 'n10_1'), 'jubartes', nativos_extra=F41)
    assert a['applied'] and a['reason'] == 'EVIDENCE_FIRST_FEASIBLE' and a['missing_core_units'] == []
    assert {'f9:1', 'f10:1'} <= set(a['unidades_reserva_selecionadas'])
    assert a['fala_estimada_s'] >= 60 and a['faixa_duracao']['estado'] in ('DENTRO', 'ABAIXO')
    pauta = {f['id']: f['descricao'] for f in S.caso_da_pauta('jubartes')['fatos']}
    for ch in novo['chapters']:
        for cl in ch['claims']:
            assert cl['text'] in pauta[cl['unit'].split(':')[0]]       # exact curated sentences only


def test_acima_da_faixa_o_diretor_corta_primeiro_a_reserva_menos_relevante():
    t = com_hipoteses('n7_1', 'n8_1', 'n9_1', 'n10_1', 'n10_2')
    _, _, _, a = S.simular(t, 'jubartes', nativos_extra=F41, politica={'faixa_duracao_preferida_s': [60, 66]})
    aj = a['ajuste_faixa']
    assert a['applied'] and aj['restricao_rigida'] is False and aj['fatos_cortados']
    # relevance 1 (f7, f8) goes before relevance 2 (f9, f10); core facts never offered
    assert aj['cortes'][0]['fato'] in ('f7', 'f8')
    assert not {c['fato'] for c in aj['cortes']} & {'f3', 'f4'}
    assert a['fala_estimada_s'] >= 60
    assert {'f6:1', 'f6:2'} <= set(a['selected_units'])     # trimming keeps the freed media (closing chapter)


def test_faixa_nao_e_trava_filme_valido_fora_dela_continua_aplicado():
    _, _, _, a = S.simular(com_hipoteses('n9_1', 'n10_1'), 'jubartes', nativos_extra=F41, politica={'faixa_duracao_preferida_s': [90, 95]})
    assert a['applied'] and a['faixa_duracao']['estado'] == 'ABAIXO'


def test_reserva_nao_interrompe_transicao_falada():
    """f1:2 ('Mas ... durante a busca por alimento') leads to f2: the reserve
    fact placed after f1 is not voiced between them."""
    _, _, _, a = S.simular(com_hipoteses('n1_3', 'n7_1', 'n9_1', 'n10_1'), 'jubartes', nativos_extra=F41)
    if 'f1:2' in a['selected_units']:
        assert 'f7:1' not in a['selected_units']
        assert any(x['unit'] == 'f7:1' and x['reason'] == 'RESERVA_INTERROMPERIA_TRANSICAO' for x in a['skipped_units'])


def test_reserva_entra_quando_a_transicao_nao_e_falada():
    _, _, _, a = S.simular(com_hipoteses('n7_1', 'n9_1', 'n10_1'), 'jubartes', nativos_extra=F41)
    assert 'f1:2' not in a['selected_units'] and 'f7:1' in a['selected_units']


def test_retomada_aceita_brief_ampliado_somente_na_reserva():
    caso = S.caso_da_pauta('jubartes')
    antigo = RL.sem_reserva(caso)
    assert [f['id'] for f in antigo['fatos']] == ['f1', 'f2', 'f3', 'f4', 'f5', 'f6']
    assert RL.sem_reserva(antigo) == RL.sem_reserva(caso)
    alterado = deepcopy(caso); alterado['fatos'][0]['descricao'] += ' Texto novo.'
    assert RL.sem_reserva(alterado) != RL.sem_reserva(caso)


def test_retomada_le_brief_anterior_no_commit_e_confere_sha(monkeypatch):
    import base64
    import hashlib
    from scripts import retomar_lancamento_e406 as RT
    spec = json.loads(Path('benchmarks/e405/validacao_integral_nova.json').read_text())
    antigo = deepcopy(spec)
    for c in antigo['cases']:
        if c['id'] == 'jubartes':
            c.clear(); c.update(RL.sem_reserva(next(x for x in spec['cases'] if x['id'] == 'jubartes')))
    raw = json.dumps(antigo).encode()

    class Cli:
        def get(self, path):
            assert 'ref=abc123' in path
            return {'content': base64.b64encode(raw).decode()}
    op = {'spec': 'benchmarks/e405/validacao_integral_nova.json', 'case_id': 'jubartes'}
    prior = {'spec_sha256': hashlib.sha256(raw).hexdigest()}
    assert RT.brief_compativel(Cli(), 'abc123', prior, op) == 'AMPLIADO_SOMENTE_NA_RESERVA'
    assert RT.brief_compativel(Cli(), 'abc123', prior, {**op, 'case_id': 'estuario'}) == 'CASO_IDENTICO_OUTROS_CASOS_ALTERADOS'
    with pytest.raises(ValueError, match='E406-RETOMADA-BRIEF-ANTERIOR'):
        RT.brief_compativel(Cli(), 'abc123', {'spec_sha256': '0' * 64}, op)
    mexido = deepcopy(spec)
    next(c for c in mexido['cases'] if c['id'] == 'jubartes')['fatos'][0]['descricao'] = 'Outro texto.'
    raw2 = json.dumps(mexido).encode()

    class Cli2:
        def get(self, path):
            return {'content': base64.b64encode(raw2).decode()}
    # E407: a rewritten base fact keeps the journal of every other need
    r = RT.brief_compativel(Cli2(), 'abc123', {'spec_sha256': hashlib.sha256(raw2).hexdigest()}, op)
    f0 = next(c for c in mexido['cases'] if c['id'] == 'jubartes')['fatos'][0]['id']
    novo = next(c for c in spec['cases'] if c['id'] == 'jubartes')
    assert r['estado'] == 'NECESSIDADES_ALTERADAS' and set(r['necessidades']) == {n['id'] for n in novo['necessidades'] if f0 in n['fatos']}
    pol = deepcopy(spec)
    next(c for c in pol['cases'] if c['id'] == 'jubartes')['editorial_asset_first']['core_units'].append('zz:9')
    raw3 = json.dumps(pol).encode()

    class Cli3:
        def get(self, path):
            return {'content': base64.b64encode(raw3).decode()}
    with pytest.raises(ValueError, match='E406-RETOMADA-BRIEF'):
        RT.brief_compativel(Cli3(), 'abc123', {'spec_sha256': hashlib.sha256(raw3).hexdigest()}, op)


def _diretor(narr, *, local_reserva=True, buscas=None):
    from src.v4 import aquisicao_dirigida_e405 as AQ

    def n(i, f):
        return {'id': i, 'fatos': [f], 'mostrar': 'humpback whale', 'sujeito': 'humpback whale',
                'necessidade': 'registro', 'evidencia_visual': 'estatica', 'pesquisa': {'consultas_en': ['humpback whale']}}
    tri = [n('base', 'f1'), n('res', 'f7')]
    case = {'chapters': [{'speech': 'Uma baleia.', 'needs': ['base', 'res']}],
            'editorial_asset_first': {'core_units': ['f1:1'], 'review_units': {'base': 'f1:1', 'res': 'f7:1'},
                                      'fatos_reserva': {'f7': {'relevancia': 1}}}}
    buscas = [] if buscas is None else buscas

    def local(need):
        if need['id'] == 'res' and local_reserva:
            return [{'fonte': 'biblioteca_v3', 'source_id': 'acervo-1', 'tipo': 'foto', 'titulo': 'humpback whale', 'descricao': 'humpback whale'}]
        return []

    def buscar(need, **kw):
        buscas.append(need['id']); return [], []
    inspecoes = []

    def inspecionar(c, need):
        inspecoes.append((need['id'], c['fonte']))
        return {'estado': 'INSUFICIENTE', 'motivo': 'SEM_PERTINENCIA', 'necessidade_id': need['id']}
    amb = AQ.Ambiente(local=local, inspecionar=inspecionar, planejar=lambda rep: ({}, {}), pode_continuar=lambda: True,
                      narrativa=lambda rep: dict(narr), buscar=buscar)
    return AQ.DiretorAquisicao(case, tri, amb), buscas, inspecoes


def test_reserva_so_vai_a_rede_depois_das_necessidades_base():
    d, _, _ = _diretor({'aplicado': False, 'necessidades_prioritarias': ['base', 'res']}, local_reserva=False)
    d.avaliar()
    d.S['res']['rotas'] = [r for r in d.S['res']['rotas'] if r != 'local']   # acervo already reviewed
    assert d._reserva('res') and not d._reserva('base')
    assert d.proximo() == 'base'


def test_abaixo_da_faixa_so_revisa_acervo_e_nao_abre_busca_de_rede():
    narr = {'aplicado': True, 'faixa_duracao': {'estado': 'ABAIXO'}, 'necessidades_prioritarias': ['res'], 'fala_estimada_s': 61}
    d, buscas, inspecoes = _diretor(narr)
    d.executar()
    assert buscas == [] and inspecoes == [('res', 'biblioteca_v3')]
    assert d.cont.get('margem_acervo', 0) >= 1 and d.parada == 'PLANO_EDITORIAL_VIAVEL'


def test_dentro_da_faixa_encerra_sem_revisar_mais_nada():
    narr = {'aplicado': True, 'faixa_duracao': {'estado': 'DENTRO'}, 'necessidades_prioritarias': ['res']}
    d, buscas, inspecoes = _diretor(narr)
    d.executar()
    assert buscas == [] and inspecoes == [] and d.parada == 'PLANO_EDITORIAL_VIAVEL'


def test_realocacao_tambem_vale_abaixo_da_faixa_e_preserva_o_capitulo_final():
    """With two reserve sentences evidenced, the global planner (narrative
    blind) gave the calves' shared original to a support-capable sentence; the
    director frees it, and the closing chapter returns inside the band."""
    _, _, _, a = S.simular(com_hipoteses('n9_1', 'n10_1'), 'jubartes', nativos_extra=F41)
    assert {'f6:1', 'f6:2'} <= set(a['selected_units'])
    assert a['fala_estimada_s'] >= 60 and a['realocacao_evidencia']['liberadas']


def test_frase_de_reserva_maior_que_um_plano_exige_duas_necessidades():
    """48205543476: reserve sentences of 13-16 words had ONE reviewed 3.8 s shot
    each and could never be voiced (CAPACIDADE_TEMPORAL_INCOMPATIVEL)."""
    caso = S.caso_da_pauta('jubartes')
    longo = deepcopy(caso)
    f = next(x for x in longo['fatos'] if x['id'] == 'f9')
    f['descricao'] = f['curadoria_documental']['texto_revisado'] = 'Algumas jubartes completam uma viagem de cerca de 4.800 quilômetros em apenas 28 dias.'
    with pytest.raises(ValueError, match='E406-RESERVA-FRASE-MAIOR-QUE-UM-PLANO:f9:1'):
        RL.validar(longo)
    longo['editorial_asset_first']['review_units']['n9_3'] = 'f9:1'   # a second registered shot
    assert RL.validar(longo)


def test_retomada_aceita_novos_assuntos_de_busca():
    import json, copy
    from pathlib import Path
    from src.v4.formatos import roteiro_elastico_e406 as RL
    c = next(x for x in json.loads(Path('benchmarks/e405/validacao_integral_nova.json').read_text())['cases'] if x['id'] == 'hidro_reversivel')
    n = copy.deepcopy(c); n['editorial_asset_first']['subject_queries'] = ['pumped storage']
    assert RL.sem_reserva(c) == RL.sem_reserva(n)
    n['necessidades'][0]['mostrar'] += ' x'
    assert RL.sem_reserva(c) != RL.sem_reserva(n)
