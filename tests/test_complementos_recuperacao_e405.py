"""§737 C1/C2/C3 — complementos tipados e dinâmicos, recusa legítima, lacuna
realimentada ao diretor e necessidades dinâmicas preservadas na retomada."""
import json

import pytest

from src.v4 import aquisicao_dirigida_e405 as AQ
from src.v4.formatos import asset_first_e405 as A
from tests.test_selecao_narrativa_e405 import _case, _report, _bridge, DESC


@pytest.mark.parametrize('need,texto,tipo', [
    ({'necessidade': 'territorio'}, 'Fica perto do mar.', 'mapa_localizacao'),
    ({'necessidade': 'registro', 'evidencia_visual': 'movimento', 'papel_visual': 'acao'}, 'As baleias sopram bolhas.', 'acao_real_indispensavel'),
    ({'necessidade': 'lacuna_explicativa', 'papel_visual': 'comparacao'}, 'Dois estuários podem ser diferentes.', 'comparacao'),
    ({'necessidade': 'lacuna_explicativa', 'papel_visual': 'mecanismo'}, 'A turbina transforma energia.', 'mecanismo_conceitual'),
    ({'necessidade': 'registro', 'papel_visual': 'detalhe'}, 'A água do mar tem 35 gramas de sal por litro.', 'dado_quantitativo'),
    ({'necessidade': 'registro', 'papel_visual': 'detalhe'}, 'O vento faz com que a água suba.', 'relacao_causal'),
])

@pytest.fixture
def mecanica_nativa(monkeypatch):
    """E426: exercita só a mecânica (contas, reuso, recusas). A política real segue em quarentena e é testada à parte."""
    from src.v4.formatos import politica_animacao as PA
    monkeypatch.setattr(PA,'native_generation_allowed',lambda:True);monkeypatch.setattr(PA,'quarantined',lambda *a,**k:False)

def test_tipo_de_lacuna(need, texto, tipo):
    assert A.tipo_lacuna(need, texto) == tipo


def _caso_mecanismo():
    c = _case('A turbina transforma energia da água em rotação. Ela aciona o gerador.')
    c['editorial_asset_first']['core_units'] = ['f:1']
    return c


def test_encaminhamento_dinamico_ao_compilador_existente_e_recusa_de_acao_real():
    c = _caso_mecanismo()
    tri = []
    A.necessidades_dinamicas(c, tri)
    n1 = next(n for n in tri if n['proposta_dinamica']['unidade'] == 'f:1')
    exp, tipo = A.necessidade_explicativa(c, tri, n1)
    assert tipo == 'mecanismo_conceitual' and exp['necessidade'] == 'lacuna_explicativa'
    assert c['editorial_asset_first']['complement_units'][exp['id']] == 'f:1'
    assert exp['proposta_dinamica']['credito_cobertura'] is False and exp['lacuna']
    assert A.necessidade_explicativa(c, tri, n1) == (None, 'COMPLEMENTO_JA_REGISTRADO')
    # the existing compiler accepts it as an obligation (scope bound to the same fact)
    from scripts import complemento_autonomo_e405 as CA
    rows = [{'necessidade_id': n['id'], 'estado': 'LACUNA_PENDENTE'} for n in tri]
    obr = CA.obligations({'publish': False, 'case': c, 'triagem': tri, 'cobertura': rows}, {})
    assert [o[0]['id'] for o in obr] == [exp['id']]
    # a real animal action is never turned into an illustration
    acao = _case(DESC)
    acao['editorial_asset_first']['motion_units'] = ['f:2']
    t2 = []
    A.necessidades_dinamicas(acao, t2)
    n2 = next(n for n in t2 if n['proposta_dinamica']['unidade'] == 'f:2')
    assert A.necessidade_explicativa(acao, t2, n2) == (None, 'ACAO_REAL_INDISPENSAVEL')


def test_diretor_encaminha_necessidade_dinamica_esgotada_e_nao_busca_filmagem_para_ela():
    c = _caso_mecanismo()
    tri = []
    A.necessidades_dinamicas(c, tri)
    buscas = []
    amb = AQ.Ambiente(local=lambda n: [], inspecionar=lambda x, n: {}, planejar=lambda s: ({}, {}), pode_continuar=lambda: True,
                      buscar=lambda n, **k: (buscas.append(n['id']), ([], []))[1],
                      complemento=lambda n: A.necessidade_explicativa(c, tri, n))
    d = AQ.DiretorAquisicao(c, tri, amb)
    rel = d.executar()
    exp = [n for n in tri if n['necessidade'] == 'lacuna_explicativa']
    assert len(exp) == 2 and all(d.S[n['id']]['complemento'] for n in exp)
    assert not any(b.startswith('dyn-exp-') for b in buscas)
    snap = {r['necessidade_id']: r for r in rel['cobertura']}
    assert all(snap[n['id']]['diretor_e405']['proxima_acao'] == 'PRODUZIR_COMPLEMENTO_NATIVO' for n in exp)
    assert all(snap[n['id']]['estado'] == 'LACUNA_PENDENTE' for n in exp), 'potencial nativo nunca é crédito'


def test_proposta_repetida_nao_gasta_render_nem_revisao(tmp_path, monkeypatch,mecanica_nativa):
    from scripts import complemento_autonomo_e405 as CA
    c = _caso_mecanismo()
    tri = []
    A.necessidades_dinamicas(c, tri)
    exp, _ = A.necessidade_explicativa(c, tri, tri[0])
    rows = [{'necessidade_id': n['id'], 'estado': 'LACUNA_PENDENTE'} for n in tri]
    report = {'publish': False, 'case': c, 'triagem': tri, 'cobertura': rows}
    monkeypatch.setenv('CORINGA_E405_CANONICAL', '1'); monkeypatch.setenv('CORINGA_SEM_COTA_DOCUMENTAL', '1')
    monkeypatch.setenv('CAIXA_TETO_USD', '0'); monkeypatch.setenv('GITHUB_RUN_ID', '1')
    monkeypatch.setattr(CA, 'POLICY', tmp_path / 'policy.json'); (tmp_path / 'policy.json').write_text(json.dumps({'external_candidates': {}}))
    scene = {'id': exp['id'], 'modalidade': 'cena_declarativa', 'beats': [{'acoes': [{'verbo': 'fluxo'}], 'fatos': ['f']}]}
    answers = [{'scene': scene, 'reason': 'justificativa conceitual concreta suficiente aqui'}] * 2
    chamadas, renders = [], []
    monkeypatch.setattr(CA, 'compile_proposal', lambda case, n, p: ({'shots': [{'scene_graph': {}}]}, ['ALERTA']))
    def ask(prompt, images):
        chamadas.append(prompt)
        return answers[len(chamadas) - 1]
    res, audit = CA.produce(report, {}, tmp_path, ask=ask, renderer=lambda *a: renders.append(1))
    assert res == {} and renders == []
    cats = [a['categoria'] for a in audit if a['id'] == exp['id']]
    assert cats == ['GEOMETRIA_DO_COMPILADOR', 'PROPOSTA_REPETIDA']
    assert 'GEOMETRIA_DO_COMPILADOR' in chamadas[1]
    blocked = json.loads((tmp_path / 'complementos-autonomos' / exp['id'] / 'blocked.json').read_text())
    assert blocked['coverage_credit'] is False and blocked['tipo_lacuna'] == 'mecanismo_conceitual' and len(blocked['tentativas']) == 2


def test_lacuna_do_planejamento_volta_ao_diretor_com_tempo_e_acao():
    c = _case(DESC)
    c['editorial_asset_first']['core_units'] = ['f:1']
    rep = _report(c, ['f:2', 'f:3'])
    _, _, _, gate, audit = A.choose(rep, c, _bridge, minimum=60)
    rec = A.decisao_recuperacao(audit, c, rep['triagem'], gate, minimum=60)
    assert rec['publicar'] is False and rec['credito_cobertura'] is False
    assert rec['tempo_faltante_s'] > 0 and rec['itens'][0]['unidade'] == 'f:1'
    assert rec['itens'][0]['acao'] == 'BUSCAR_COM_NECESSIDADE_DINAMICA'
    # the next director session starts from it
    tri = []
    A.necessidades_dinamicas(c, tri)
    rec['necessidades_prioritarias'] = [n['id'] for n in tri if n['proposta_dinamica']['unidade'] == 'f:1']
    amb = AQ.Ambiente(local=lambda n: [], inspecionar=lambda x, n: {}, planejar=lambda s: ({}, {}), pode_continuar=lambda: True)
    d = AQ.DiretorAquisicao(c, tri, amb)
    assert d.semear_lacunas(rec) == rec['necessidades_prioritarias']
    d.avaliar()
    assert d.proximo() == rec['necessidades_prioritarias'][0]
    with pytest.raises(ValueError):
        d.semear_lacunas({**rec, 'credito_cobertura': True})


def test_lacunas_registradas_nao_desaparecem_do_corte_reduzido():
    c=_case(DESC)
    c['editorial_asset_first']['core_units']=['f:1','f:2']
    c['editorial_asset_first']['review_units']={'n1':'f:1'}
    rep=_report(c,['f:2'])
    n={'id':'n1','necessidade':'registro','fatos':['f'],'mostrar':A.units(c)['f:1']['text'],
       'evidencia_visual':'movimento','papel_visual':'acao','exigir_evidencia_direta':True}
    rep['triagem'].append(n)
    rep['cobertura'].append({'necessidade_id':'n1','estado':'LACUNA_PENDENTE'})
    cut,cut_case,_,gate,audit=A.choose(rep,c,_bridge,minimum=60)
    assert not gate['pronto_para_tts'] and 'n1' not in {x['id'] for x in cut['triagem']}
    assert audit['diagnostico_unidades']['f:1']=='SEM_EVIDENCIA_REVISADA'
    rec=A.decisao_recuperacao(audit,c,rep['triagem'],gate)
    assert rec['necessidades_prioritarias']==['n1']
    assert rec['itens'][0]['acao']=='BUSCAR_OU_COMPLEMENTO'
    assert rec['credito_cobertura'] is False
