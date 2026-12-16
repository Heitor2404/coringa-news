"""E406: evidence-driven capacity (shot slots), planner-derived explanatory
complements and anchored, labelled reconstructions. Theme independent."""
from copy import deepcopy

import pytest
from PIL import Image, ImageDraw

from src.v3.pacote_biblioteca import sha
from src.v4.formatos import asset_first_e405 as A, narrativa_evidencia_e406 as NE, ponte_cobertura_filme as P

FONTE = 'https://example.org/especie'
# Six facts, two sentences each (~126 words): a 60 s film needs every
# sentence voiced with 5-10 s of picture each, i.e. more than one shot.
TEXTOS = [
    ('f1', 'O animal salta para fora da água e cai de lado sobre a superfície do mar aberto. A queda levanta uma grande coluna de espuma branca ao redor do corpo.'),
    ('f2', 'Nas áreas de alimentação o animal procura pequenos peixes perto da superfície durante o dia. Grupos inteiros de aves acompanham esses movimentos à procura de restos.'),
    ('f3', 'Alguns indivíduos soltam bolhas de ar em círculo para cercar os cardumes na água. A cortina de bolhas mantém os peixes concentrados num espaço cada vez menor.'),
    ('f4', 'Depois o animal sobe pelo centro do círculo com a boca muito aberta para engolir. Ele engole de uma só vez grandes volumes de água junto com o alimento.'),
    ('f5', 'Em seguida o animal expulsa a água pelas laterais da boca e retém o alimento. Esse processo de filtragem dura poucos segundos e se repete várias vezes seguidas.'),
    ('f6', 'Ao final da estação o grupo deixa as áreas de alimentação e segue para águas quentes. Lá nascem os filhotes que acompanham as mães durante os primeiros meses.'),
]


def _case():
    fatos = [{'id': f, 'descricao': t, 'fonte': FONTE} for f, t in TEXTOS]
    units = A.units({'fatos': fatos, 'editorial_asset_first': {'schema': A.VERSION, 'core_units': ['f1:1'], 'motion_units': [], 'subject_queries': ['animal marinho']}})
    needs, review, chapters = [], {}, []
    for f, _ in TEXTOS:
        ids = []
        for k in (1, 2):
            i = f'n{f[1:]}_{k}'
            motion = f'{f}:{k}' in ('f3:1', 'f4:1')
            needs.append({'id': i, 'necessidade': 'registro', 'fatos': [f], 'sujeito': 'animal marinho',
                          'mostrar': 'Registro: ' + units[f'{f}:{k}']['text'] + ' | Frase factual: ' + units[f'{f}:{k}']['text'] + ' | Exigir evidência direta.',
                          'evidencia_visual': 'movimento' if motion else 'estatica', 'papel_visual': 'acao' if motion else 'detalhe',
                          'exigir_evidencia_direta': True, 'pesquisa': {'consultas_en': ['marine animal']}})
            review[i] = f'{f}:{k}'; ids.append(i)
        chapters.append({'title': f, 'needs': ids})
    return {'id': 'animal', 'tema': 'Como o animal caça usando bolhas?', 'fatos': fatos, 'necessidades': needs, 'chapters': chapters,
            'editorial_asset_first': {'schema': A.VERSION, 'core_units': ['f3:1', 'f4:1'], 'motion_units': ['f3:1', 'f4:1'],
                                      'subject_queries': ['marine animal feeding'], 'review_units': review, 'taxa_fala_medida': 1.85}}


def _row(i, aprovados):
    cands = [{'fonte': 'commons', 'source_id': f'{i}-{k}', 'tipo': 'video', 'pagina': f'https://commons.example/{i}/{k}',
              'aquisicao': {'sha256': f'{i}{k}'.ljust(64, '0')[:64]},
              'decisao': {'estado': 'PERTINENTE_PRIVADO', 'necessidade_id': i, 'revisao_id': f'r-{i}-{k}'}} for k in range(aprovados)]
    return {'necessidade_id': i, 'estado': 'CANDIDATO_PRIVADO_REVISADO' if aprovados else 'LACUNA_PENDENTE',
            'selecionado': ['commons', f'{i}-0'] if aprovados else None, 'rodadas': [{'pesquisa': {'candidatos': cands}}]}


def _report(case, aprovados):
    c = deepcopy(case)
    rows = [_row(n['id'], aprovados.get(n['id'], 0)) for n in c['necessidades']]
    r = {'publish': False, 'case': c, 'triagem': deepcopy(c['necessidades']), 'cobertura': rows}
    r['asset_first'] = A.director_portfolio(c, r['triagem'], rows)
    return r


def _bridge(natives=(), kind_of=lambda i: 'video'):
    """Bridge double: every reviewed slot/need gets one 3.8 s window, a native
    clip only when its proof exists. The real bridge is exercised below."""
    def bridge(rep, case):
        rows = {x['necessidade_id']: x for x in rep['cobertura']}
        tri = {n['id']: n for n in rep['triagem']}
        out = {}
        for ch in case['chapters']:
            for i in ch['needs']:
                n = tri[i]
                if n['necessidade'] == 'lacuna_explicativa':
                    if i in natives:
                        out[i] = {'kind': 'animation_clip', 'cap': 6.0, 'min': 6.0}
                    continue
                base = n.get('slot_de') or i
                k = int(i.rsplit('_s', 1)[1]) if n.get('slot_de') else 0
                cands = rows[i]['rodadas'][0]['pesquisa']['candidatos']
                if rows[i]['estado'] == 'CANDIDATO_PRIVADO_REVISADO' and k < len(cands) and cands[k]['decisao']['necessidade_id'] == base:
                    out[i] = {'kind': kind_of(base), 'cap': 3.8, 'min': 1.4}
        return out, {'pronto_para_tts': True, 'capacidade_s': sum(x['cap'] for x in out.values()), 'diagnostico_direcao': {}}
    return bridge


def test_um_plano_por_necessidade_nao_alcanca_60s_e_slots_por_evidencia_alcancam():
    case = _case()
    r = _report(case, {n['id']: 3 for n in case['necessidades']})
    rigido = deepcopy(case); rigido['editorial_asset_first']['slots_por_evidencia'] = False
    rr = deepcopy(r); rr['case'] = rigido
    *_, gate0, audit0 = A.choose(rr, rigido, _bridge(), allow_alternative=False)
    assert not gate0['pronto_para_tts'] and audit0['reason'] == 'INSUFFICIENT_MATCHED_FACTS_OR_TEMPORAL_CAPACITY'
    _, novo, chosen, gate, audit = A.choose(r, case, _bridge(), allow_alternative=False)
    assert audit['applied'] and gate['pronto_para_tts'] and audit['title_preserved']
    assert audit['slots_e406']['slots_total'] == 24 and audit['feasible_capacity_s'] >= 60
    # Several shots per sentence, every slot bound to its own base need.
    assert any(len(cl['needs']) > 1 for ch in novo['chapters'] for cl in ch['claims'])
    assert all((novo_n.get('slot_de') or novo_n['id']) in {n['id'] for n in case['necessidades']} for novo_n in novo['necessidades'])
    # Speech is still exactly the source sentences: nothing invented.
    assert all(cl['text'] in dict(TEXTOS)[cl['unit'].split(':')[0]] for ch in novo['chapters'] for cl in ch['claims'])


def test_slots_sao_idempotentes_e_nao_criam_capacidade_sem_aprovacao():
    case = _case()
    r = _report(case, {'n1_1': 3, 'n1_2': 1})
    r1, c1, a1 = NE.expandir_slots(r, case)
    assert a1['slots'] == {'n1_1': ['n1_1_s1', 'n1_1_s2']}
    r2, c2, a2 = NE.expandir_slots(r1, c1)
    assert a2['slots'] == {} and len(r2['triagem']) == len(r1['triagem'])


def _sem_registro_da_subida(case):
    ap = {n['id']: 3 for n in case['necessidades']}
    ap['n4_1'] = 0          # core action without usable real record
    return _report(case, ap)


def test_reconstrucao_explicativa_derivada_ancorada_e_rotulada():
    case = _case()
    r = _sem_registro_da_subida(case)
    *_, gate, audit = A.choose(r, case, _bridge(), allow_alternative=False)
    assert audit['reason'] == 'CENTRAL_PROMISE_NOT_DEMONSTRATED' and 'f4:1' in audit['missing_core_units']
    art = NE.derivar_complementos(r, case, _bridge())
    ids = [x['necessidade']['id'] for x in art['necessidades']]
    assert 'dyn-exp-f4-1' in ids and art['publicar'] is False and art['credito_cobertura'] is False
    n = next(x['necessidade'] for x in art['necessidades'] if x['unidade'] == 'f4:1')
    assert n['reconstrucao_explicativa'] and n['tipo_lacuna'] == 'mecanismo_comportamento'
    assert n['mostrar'].startswith('Explicar em esquema conceitual identificado (não é filmagem')
    merged = NE.aplicar_derivados(r, art)
    _, novo, chosen, gate, audit = A.choose(merged, merged['case'], _bridge(natives={'dyn-exp-f4-1'}), allow_alternative=False)
    assert audit['applied'], audit['reason']
    assert audit['reconstrucoes_explicativas'] == ['dyn-exp-f4-1'] and audit['fracao_reconstrucao'] <= A.MAX_FRACAO_RECONSTRUCAO
    # The schematic sits next to real footage of the same subject (anchor).
    assert any(chosen[i]['kind'] == 'video' for ch in novo['chapters'] for cl in ch['claims'] if cl['unit'].startswith(('f3', 'f4')) for i in cl['needs'])


def test_reconstrucao_sem_filmagem_real_vizinha_nao_demonstra_promessa():
    case = _case()
    ap = {n['id']: 3 for n in case['necessidades']}
    for i in ('n4_1', 'n4_2', 'n3_1', 'n3_2'):
        ap[i] = 0
    r = _report(case, ap)
    art = NE.derivar_complementos(r, case, _bridge())
    merged = NE.aplicar_derivados(r, art)
    natives = {x['necessidade']['id'] for x in art['necessidades']}
    *_, gate, audit = A.choose(merged, merged['case'], _bridge(natives=natives), allow_alternative=False)
    assert not audit['applied'] and audit['reason'] == 'CENTRAL_PROMISE_NOT_DEMONSTRATED'


def test_complemento_derivado_adulterado_e_recusado():
    case = _case()
    r = _sem_registro_da_subida(case)
    art = NE.derivar_complementos(r, case, _bridge())
    art['necessidades'][0]['necessidade']['mostrar'] = 'Filmagem real da subida'
    with pytest.raises(ValueError, match='E406-DERIVADO-DIVERGENTE'):
        NE.aplicar_derivados(r, art)
    art2 = NE.derivar_complementos(r, case, _bridge()); art2['credito_cobertura'] = True
    with pytest.raises(ValueError, match='E406-DERIVADOS-INVALIDOS'):
        NE.aplicar_derivados(r, art2)


def test_politica_da_pauta_pode_proibir_reconstrucao():
    case = _case(); case['editorial_asset_first']['reconstrucao_explicativa'] = False
    r = _sem_registro_da_subida(case)
    art = NE.derivar_complementos(r, case, _bridge())
    assert all(x['unidade'] != 'f4:1' for x in art['necessidades'])
    assert any(d['unidade'] == 'f4:1' and d['resultado'] == 'ACAO_REAL_INDISPENSAVEL' for d in art['decisoes'])


# ───────────── real bridge: a slot keeps its base review identity ─────────────
def _foto(stage, nome, cor):
    p = stage / nome
    im = Image.new('RGB', (900, 1200), cor)
    d = ImageDraw.Draw(im)
    for k in range(12):
        d.rectangle([k * 70, (k * 97) % 1100, k * 70 + 60, (k * 97) % 1100 + 90], fill=((cor[0] + 90 * k) % 255, (cor[1] + 40 * k) % 255, (cor[2] + 150 * k) % 255))
    im.save(p, quality=92)
    return p


def _cand(stage, need, k, cor, dono=None):
    p = _foto(stage, f'{need}-{k}.jpg', cor)
    return {'fonte': 'commons', 'source_id': f'{need}-{k}', 'tipo': 'foto', 'pagina': f'https://commons.wikimedia.org/wiki/File:{need}-{k}.jpg',
            'credito': 'Autor', 'licenca': 'CC BY 4.0', 'local_source': str(p.relative_to(stage.parent)),
            'aquisicao': {'sha256': sha(p), 'width': 900, 'height': 1200},
            'decisao': {'estado': 'PERTINENTE_PRIVADO', 'necessidade_id': dono or need, 'revisao_id': f'r-{need}-{k}', 'publicar': False, 'direitos_aprovados': False}}


def test_ponte_real_slot_usa_janela_aprovada_distinta_e_nunca_revisao_de_outra_necessidade(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    stage = tmp_path / 'stage_documental'; stage.mkdir()
    monkeypatch.setattr(P, 'revalidar_reserva', lambda n, c: n['id'] == 'A')
    a0, a1 = _cand(stage, 'A', 0, (200, 30, 30)), _cand(stage, 'A', 1, (20, 160, 40))
    alheio = _cand(stage, 'A', 2, (30, 30, 200), dono='B')
    need = {'id': 'A', 'necessidade': 'registro', 'mostrar': 'animal A', 'fatos': ['fA'], 'exigir_evidencia_direta': True, 'evidencia_visual': 'estatica'}
    slot = {**need, 'id': 'A_s1', 'slot_de': 'A', 'opcional': True}
    slot2 = {**need, 'id': 'A_s2', 'slot_de': 'A', 'opcional': True}
    row = {'necessidade_id': 'A', 'estado': 'CANDIDATO_PRIVADO_REVISADO', 'selecionado': ['commons', 'A-0'], 'rodadas': [{'pesquisa': {'candidatos': [a0, a1, alheio]}}]}
    report = {'publish': False, 'triagem': [need, slot, slot2],
              'cobertura': [row, {**deepcopy(row), 'necessidade_id': 'A_s1'}, {**deepcopy(row), 'necessidade_id': 'A_s2'}]}
    chosen, gate = P.preparar_cobertura(report, {'chapters': [{'needs': ['A', 'A_s1', 'A_s2']}]}, minimo_s=1.4)
    usados = {chosen[i]['candidate']['source_id'] for i in chosen}
    assert set(chosen) == {'A', 'A_s1'} and usados == {'A-0', 'A-1'}
    # The third approved image belongs to another need's review: never used.
    assert gate['pronto_para_tts'] and any(x['id'] == 'A_s2' for x in gate['lacunas_opcionais'])
    with pytest.raises(ValueError, match='E406-SLOT-BASE'):
        P.slot_base({'id': 'X', 'slot_de': 'X'})


def test_realimentacao_do_diretor_ve_complementos_derivados_sem_inventar(tmp_path):
    import json
    case = _case()
    r = _sem_registro_da_subida(case)
    art = NE.derivar_complementos(r, case, _bridge())
    (tmp_path / 'complementos-derivados-e406.json').write_text(json.dumps(art))
    out = NE.lacunas_narrativas_com_complementos(r['case'], r['triagem'], r['cobertura'], tmp_path)
    # fixture candidates have no bytes: the real bridge credits nothing
    assert out['aplicado'] is False and 'erro' not in out
    tampered = dict(art); tampered['necessidades'] = [dict(art['necessidades'][0], unidade='f1:1')]
    (tmp_path / 'complementos-derivados-e406.json').write_text(json.dumps(tampered))
    assert NE.lacunas_narrativas_com_complementos(r['case'], r['triagem'], r['cobertura'], tmp_path)['aplicado'] is False


def test_migracao_checkpoint_consultas_vazias_sem_modificar_evidencia():
    r=_sem_registro_da_subida(_case())
    current=NE.derivar_complementos(r,r['case'],_bridge())
    old=deepcopy(current)
    for item in old['necessidades']:
        item['necessidade']['pesquisa']={k:[] for k in ('consultas_en','consultas','consultas_precisas')}
    frozen=deepcopy(old)
    with pytest.raises(ValueError,match='E406-DERIVADO-DIVERGENTE'):
        NE.aplicar_derivados(r,old)
    new,changed=NE.migrar_consultas_derivadas_legadas(r,old)
    assert changed and new==current and old==frozen
    assert NE.aplicar_derivados(r,new)==NE.aplicar_derivados(r,current)
    old['necessidades'][0]['necessidade']['mostrar']='Filmagem real inventada'
    with pytest.raises(ValueError,match='E406-DERIVADO-DIVERGENTE'):
        NE.migrar_consultas_derivadas_legadas(r,old)

def test_migracao_nao_altera_consulta_nao_vazia_nem_escopo():
    r=_sem_registro_da_subida(_case())
    art=NE.derivar_complementos(r,r['case'],_bridge())
    assert NE.migrar_consultas_derivadas_legadas(r,art)==(art,[])
    art['necessidades'][0]['necessidade']['pesquisa']['consultas_en']=['unrelated search']
    with pytest.raises(ValueError,match='E406-DERIVADO-DIVERGENTE'):
        NE.migrar_consultas_derivadas_legadas(r,art)
