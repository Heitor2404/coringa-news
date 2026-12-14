"""E409 — anaphora across facts and verified antecedents for native scenes."""
import subprocess
from src.v4.formatos import asset_first_e405 as AF
from scripts import cofre_release_resiliente as C


def _case(*descrs):
    return {'fatos': [{'id': f'f{i}', 'descricao': d, 'fonte': 'https://a.b/c'} for i, d in enumerate(descrs, 1)],
            'editorial_asset_first': {'schema': AF.VERSION, 'core_units': ['f1:1'], 'motion_units': [], 'subject_queries': ['x y']}}


def test_fato_que_abre_com_conectivo_depende_da_ultima_frase_do_fato_anterior():
    c = _case('Em cruzeiro, o relevo não impede a passagem. Nessas condições, voa-se alto.',
              'Mas tudo muda se a cabine perder pressão.',
              'Aí, a tripulação precisa descer rápido.',
              'E aí está o problema.',
              'O planalto é alto.')
    d = AF.dependencias(c)
    assert d['f1:2'] == ['f1:1'] and d['f3:1'] == ['f2:1'] and d['f4:1'] == ['f3:1']
    # Narrative sequencers/contrast do not chain facts; only deictic openers do.
    assert d['f2:1'] == [] and d['f5:1'] == [] and d['f1:1'] == []
    seq = _case('A baleia mergulha.', 'Depois o animal sobe.', 'Em seguida expulsa a água.', 'Isso garante o alimento.')
    ds = AF.dependencias(seq)
    assert ds['f2:1'] == [] and ds['f3:1'] == [] and ds['f4:1'] == ['f3:1']


def test_ai_somente_como_conectivo():
    c = _case('Ali perto há um lago.', 'Aíla é um nome.')
    assert AF.dependencias(c)['f2:1'] == []


def test_dependencias_explicitas_do_brief_continuam_prevalecendo():
    c = _case('A.', 'Isso B.', 'C acima disso.')
    c['editorial_asset_first']['unit_dependencies'] = {'f3:1': ['f1:1']}
    d = AF.dependencias(c)
    assert d['f3:1'] == ['f1:1'] and d['f2:1'] == ['f1:1']


def test_release_exata_recorre_ao_rest_quando_graphql_indisponivel():
    view = subprocess.CompletedProcess([], 1, '', 'non-200 OK status code: 403 Forbidden body: "GitHub GraphQL is not available from Claude Code sessions"')
    calls = []

    def run(args):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, '[]', '')
    assert C.exact_release('review-x', run, lambda s: None, view=view, pages=1) is None
    assert calls and calls[0][0] == 'api'


def test_pedido_nativo_leva_antecedentes_verificados():
    from scripts import complemento_autonomo_e405 as CA
    n = {'id': 'n6_3', 'mostrar': 'Comparar altitudes', 'fatos': ['f6'], 'necessidade': 'lacuna_explicativa', 'papel_visual': 'comparacao'}
    u = {'fact': 'f6', 'text': 'Em boa parte do planalto, o chão está acima disso.', 'source': 'https://a.b/c',
         'antecedentes': [{'unidade': 'f5:1', 'frase': 'Aí, a tripulação precisa descer para perto de três mil metros.', 'fonte': 'https://a.b/d'}]}
    p = CA.request(n, u)
    assert 'ANTECEDENTES VERIFICADOS' in p and 'três mil metros' in p
    assert 'ANTECEDENTES VERIFICADOS' not in CA.request(n, {k: v for k, v in u.items() if k != 'antecedentes'})
