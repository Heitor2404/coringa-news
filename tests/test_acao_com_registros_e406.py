"""E406 (hidro 48287799764): an action sentence keeps requiring a dynamic shot
that shows the action, but reviewed static records of THAT sentence may
accompany it; a static record alone never evidences an action. Additional
approved windows of real footage filling a complement need become shot slots.
Theme independent."""
from copy import deepcopy

from src.v4.formatos import asset_first_e405 as A, narrativa_evidencia_e406 as NE
from tests.test_narrativa_evidencia_e406 import _bridge, _case, _report


def _opts(**kinds):
    return {i: {'kind': k, 'cap': 3.8, 'min': 3.467 if k == 'video' else 1.4,
                'need': {'evidencia_visual': 'movimento' if k == 'video' else 'estatica'}} for i, k in kinds.items()}


def test_frase_de_acao_exige_um_plano_dinamico_e_aceita_registro_estatico_junto():
    ch = _opts(v='video', p='photo', q='photo')
    # 13 words need >= 4.33 s: one 3.8 s clip alone cannot voice it.
    assert A.combinations(['v'], ch, 13, acao=True) is None
    sel = A.combinations(['p', 'v'], ch, 13, acao=True)
    assert sel is not None and 'v' in sel[3]
    # Static records alone never evidence the action.
    assert A.combinations(['p', 'q'], ch, 13, acao=True) is None
    # Without ``acao`` the optimum is unchanged by the new state flag.
    assert A.combinations(['p', 'q'], ch, 13) is not None
    assert A.combinations(['p', 'v', 'q'], ch, 20)[:3] == A.combinations(['p', 'v', 'q'], ch, 20, acao=False)[:3]


def _com_registro_estatico_da_acao(case):
    """f3:1 is an action sentence with ONE reviewed action clip (n3_1) plus a
    static record of the same sentence (n3_9), as a brief may declare."""
    c = deepcopy(case)
    base = next(n for n in c['necessidades'] if n['id'] == 'n3_1')
    est = {**deepcopy(base), 'id': 'n3_9', 'evidencia_visual': 'estatica', 'papel_visual': 'estrutura'}
    c['necessidades'].append(est)
    c['editorial_asset_first']['review_units']['n3_9'] = 'f3:1'
    next(ch for ch in c['chapters'] if ch['title'] == 'f3')['needs'].append('n3_9')
    return c


def test_registro_estatico_da_frase_de_acao_fica_vinculado_a_ela():
    case = _com_registro_estatico_da_acao(_case())
    assert A.registered_scope(case, case['necessidades'])['n3_9'] == 'f3:1'


def test_frase_de_acao_com_um_unico_clipe_curto_entra_com_o_registro_estatico():
    case = _com_registro_estatico_da_acao(_case())
    kinds = lambda i: 'photo' if i == 'n3_9' else 'video'
    ap = {n['id']: 3 for n in case['necessidades']}
    ap['n3_1'] = 1   # one approved window of the action only
    _, novo, chosen, gate, audit = A.choose(_report(case, ap), case, _bridge(kind_of=kinds), allow_alternative=False)
    claim = next(cl for ch in novo['chapters'] for cl in ch['claims'] if cl['unit'] == 'f3:1')
    assert 'n3_1' in claim['needs'] and 'n3_9' in claim['needs']
    # Without the action clip the static record cannot carry the action.
    ap['n3_1'] = 0
    *_, audit2 = A.choose(_report(case, ap), case, _bridge(kind_of=kinds), allow_alternative=False)
    assert 'f3:1' in audit2['missing_core_units'] or 'f3:1' not in (audit2.get('selected_units') or [])


def test_janelas_aprovadas_de_filmagem_real_de_complemento_viram_slots():
    case = _case()
    r = _report(case, {})
    r['triagem'].append({'id': 'x3', 'necessidade': 'lacuna_explicativa', 'fatos': ['f3'], 'mostrar': 'Demonstrar a ação',
                         'evidencia_visual': 'movimento', 'papel_visual': 'mecanismo', 'exigir_evidencia_direta': True})
    case['editorial_asset_first']['complement_units'] = {'x3': 'f3:1'}
    r['case'] = case
    cands = [{'fonte': 'commons', 'source_id': f'x3-{k}', 'tipo': 'video', 'aquisicao': {'sha256': 'ab' * 32},
              'decisao': {'estado': 'PERTINENTE_PRIVADO', 'necessidade_id': 'x3', 'revisao_id': f'r-x3-{k}'}} for k in range(3)]
    r['cobertura'].append({'necessidade_id': 'x3', 'estado': 'CANDIDATO_PRIVADO_REVISADO', 'rodadas': [{'pesquisa': {'candidatos': cands}}]})
    r['asset_first']['options'].append({'id': 'x3', 'unit': 'f3:1', 'page': None})
    r2, c2, aud = NE.expandir_slots(r, case)
    assert aud['slots'] == {'x3': ['x3_s1', 'x3_s2']}
    assert c2['editorial_asset_first']['complement_units']['x3_s1'] == 'f3:1'
    assert 'x3_s1' not in c2['editorial_asset_first']['review_units']
