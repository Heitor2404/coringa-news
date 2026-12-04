"""§737 B3 — prova de autonomia: pauta inédita, sem mapa manual de frases/ângulos,
evidências diversas e uma fonte documental que falha. O MESMO caminho (diretor
único -> necessidades dinâmicas -> observação -> verificação factual -> seletor
narrativo) propõe, verifica, seleciona e reconstrói a narrativa; quando é
impossível, emite diagnóstico preciso. Nenhum condicional por tema no motor.

Fronteiras simuladas: busca, inspeção visual (mundo sintético determinístico),
HTTP de documentos. Nenhuma rede, nenhuma IA, nenhum documento real.
"""
import copy
import hashlib

from src.v4 import aquisicao_dirigida_e405 as AQ
from src.v4 import verificacao_factual_e405 as VF
from src.v4 import contratos_editoriais_e405 as CE
from src.v4.formatos import asset_first_e405 as A

D1 = 'https://geo.example.gov/mud-volcanoes'
D2 = 'https://sci.example.edu/mud-eruptions'
D3 = 'https://maps.example.org/caspian'
DOCS = {
    D1: b'<p>Mud volcanoes erupt mixtures of mud, water and gas from deep sediments. Most of them are small cones.</p>',
    D2: b'<p>Methane gas pushes the mud to the surface and bubbles burst at the crater.</p>',
    D3: b'<p>Many mud volcanoes are found near the Caspian Sea.</p>',
}
F1 = 'Vulcões de lama expelem uma mistura de lama, água e gás. A maioria forma pequenos cones de lama.'
F2 = 'O gás metano empurra a lama para a superfície. Bolhas de gás estouram na cratera de lama.'
F3 = 'Muitos vulcões de lama ficam perto do mar Cáspio.'


def _caso():
    def cur(texto, fontes):
        return {'texto_revisado': texto, 'estado': 'REVISADA', 'fontes': fontes}
    fatos = [
        {'id': 'f1', 'descricao': F1, 'fonte': D1, 'curadoria_documental': cur(F1, [{'url': D1, 'ancoras': ['mixtures of mud, water and gas', 'Most of them are small cones']}])},
        # f2: two sources, one per sentence; D2 will be unavailable
        {'id': 'f2', 'descricao': F2, 'fonte': D2, 'curadoria_documental': cur(F2, [
            {'url': D2, 'ancoras': ['Methane gas pushes the mud'], 'frases': [1]},
            {'url': D1, 'ancoras': ['erupt mixtures of mud'], 'frases': [2]}])},
        {'id': 'f3', 'descricao': F3, 'fonte': D3, 'curadoria_documental': cur(F3, [{'url': D3, 'ancoras': ['near the Caspian Sea']}])},
    ]
    caso = {'id': 'inedita', 'tema': 'Por que a lama ferve?', 'fatos': fatos, 'necessidades': [], 'chapters': [],
            'editorial_asset_first': {'schema': A.VERSION, 'core_units': ['f1:1'], 'motion_units': ['f1:1', 'f2:2'],
                                      'subject_queries': ['mud volcano eruption'], 'review_units': {}, 'complement_units': {}}}
    for f in fatos:
        caso['chapters'].append({'title': f['id'], 'speech': f['descricao'], 'needs': []})
    return caso


# Synthetic world: what each media item really shows (hidden from the motor).
MUNDO = {
    ('commons', 'v-erupcao'): ('video', [F1.split('. ')[0] + '.', F2.split('. ')[1]], 'Vídeo mostra cone de lama expelindo mistura de lama, água e gás; bolhas de gás estouram na cratera de lama.'),
    ('commons', 'f-cone'): ('foto', ['A maioria forma pequenos cones de lama.'], 'Foto mostra pequenos cones de lama secos no campo.'),
    ('nasa', 'f-mapa'): ('foto', [F3], 'Imagem de satélite com vulcões de lama perto do mar Cáspio.'),
    ('archive_video', 'v-ruido'): ('video', None, 'Vídeo de trânsito urbano sem relação.'),
}


def _sha(k):
    return hashlib.sha256(repr(k).encode()).hexdigest()


def _cand(k):
    tipo, _, _ = MUNDO[k]
    return {'fonte': k[0], 'source_id': k[1], 'tipo': tipo, 'titulo': 'mud volcano', 'descricao': 'mud volcano eruption', 'pagina': f'https://e/{k[1]}'}


def _inspecionar(c, n):
    k = (c['fonte'], c['source_id'])
    tipo, mostra, inspecao = MUNDO[k]
    c['aquisicao'] = {'sha256': _sha(k)}
    c['revisao'] = {'resposta': {'inspecao': inspecao}}
    if n.get('evidencia_visual') == 'movimento':
        c['selecao_janela'] = {'duracao_s': 6.0}
    alvo = n['mostrar'].split(' | Frase factual: ')[-1].split(' | ')[0]
    if mostra and alvo in mostra:
        return {'estado': 'PERTINENTE_PRIVADO', 'necessidade_id': n['id'], 'revisao_id': 'r-' + n['id'] + k[1], 'publicar': False, 'direitos_aprovados': False}
    return {'estado': 'INSUFICIENTE', 'motivo': 'SEM_PERTINENCIA'}


def _ponte(rep, case):
    """Stub of the canonical bridge at its boundary: credits only REVIEWED rows."""
    tri = {n['id']: n for n in rep['triagem']}
    out, usados = {}, set()
    unit = (case.get('editorial_asset_first') or {}).get('review_units', {})
    for r in rep['cobertura']:
        if r.get('estado') != 'CANDIDATO_PRIVADO_REVISADO':
            continue
        sel = r.get('selecionado') or []
        c = next(x for rr in r['rodadas'] for x in rr['pesquisa']['candidatos'] if [x.get('fonte'), x.get('source_id')] == list(sel))
        video = c['tipo'] == 'video'
        chave = (c['fonte'], c['source_id'], unit.get(r['necessidade_id']))
        if chave in usados:      # same bytes for the same sentence: conflict, like the real planner
            continue
        usados.add(chave)
        out[r['necessidade_id']] = {'kind': 'video' if video else 'photo', 'cap': 6.0 if video else 3.8, 'min': 1.4,
                                    'candidate': c, 'need': tri[r['necessidade_id']]}
    return out, {'pronto_para_tts': True, 'capacidade_s': round(sum(x['cap'] for x in out.values()), 3), 'diagnostico_direcao': {}}


def _rodar(tmp_path, *, fora=(), mundo_vazio=False):
    caso = _caso()
    tri = caso['necessidades']
    A.necessidades_dinamicas(caso, tri)
    busca = [] if mundo_vazio else [_cand(k) for k in MUNDO]

    def buscar(n, somente_video=False):
        return [c for c in copy.deepcopy(busca) if not somente_video or c['tipo'] == 'video'], [{'fonte': 'commons', 'consulta': 'q', 'estado': 'OK'}]
    amb = AQ.Ambiente(local=lambda n: [], inspecionar=_inspecionar, planejar=lambda snap: _ponte({**snap, 'case': caso}, caso),
                      pode_continuar=lambda: True, buscar=buscar,
                      narrativa=lambda snap: A.lacunas_narrativas(caso, tri, snap['cobertura'], _ponte, minimum=10),
                      observar=lambda n, c, cob: A.propostas_por_observacao(caso, tri, n, c, cobertas=cob))
    d = AQ.DiretorAquisicao(caso, tri, amb)
    rel = d.executar()

    def obter(url):
        if url in fora:
            raise OSError('HTTP 503')
        return DOCS[url], 'text/html', {'status': 200}
    acervo = VF.AcervoDocumental(tmp_path, obter=obter)
    verif = VF.resumo(VF.pesquisar([{'id': f['id'], 'texto': f['descricao'], 'fonte': f['fonte'], 'curadoria_documental': f['curadoria_documental']}
                                    for f in caso['fatos']], acervo))
    rep = {'case': caso, 'triagem': tri, 'cobertura': rel['cobertura'], 'publish': False,
           'asset_first': A.director_portfolio(caso, tri, rel['cobertura'])}
    rep2, caso2, diag = VF.restringir_relatorio(rep, verif)
    resultado = A.choose(rep2, caso2, _ponte, minimum=10)
    return caso, rel, verif, diag, resultado


def test_pauta_inedita_proposta_verificacao_selecao_e_reconstrucao(tmp_path):
    caso, rel, verif, diag, (_, novo, escolhidas, gate, audit) = _rodar(tmp_path, fora={D2})
    # dynamic needs were created for EVERY sentence (no manual map existed)
    dyn = rel['necessidades_dinamicas']
    assert {f'dyn-f1-1', 'dyn-f1-2', 'dyn-f2-1', 'dyn-f2-2', 'dyn-f3-1'} <= set(dyn)
    # observation of the eruption video proposed the bubbles sentence for the SAME bytes
    obs = [n for n in caso['necessidades'] if (n.get('proposta_dinamica') or {}).get('origem') == 'OBSERVACAO_DE_MIDIA_REVISADA']
    assert any(n['proposta_dinamica']['unidade'] == 'f2:2' and n['proposta_dinamica']['sha256'] == _sha(('commons', 'v-erupcao')) for n in obs)
    assert all(n['proposta_dinamica']['credito_cobertura'] is False for n in obs)
    # the narrative feedback reached the director before the session ended
    assert any(x['acao'] == 'REALIMENTACAO_NARRATIVA' for x in rel['decisoes'])
    # failing source: f2 partially verified, only its second sentence usable
    estados = {a['id']: a['estado_verificacao'] for a in verif['afirmacoes']}
    assert estados == {'f1': CE.VERIFICADA, 'f2': 'VERIFICADA_PARCIALMENTE_POR_FRASE', 'f3': CE.VERIFICADA}
    # one selection, rebuilt narrative with a filmed opening and source order kept
    assert audit['applied'], audit
    unidades = [cl['unit'] for ch in novo['chapters'] for cl in ch['claims']]
    assert unidades[0] == 'f1:1' and 'f2:1' not in unidades and 'f2:2' in unidades and 'f3:1' in unidades
    assert VF.fala_verificada(novo, {'triagem': caso['necessidades']}, verif) == []
    ids = [i for ch in novo['chapters'] for i in ch['needs']]
    assert len(ids) == len(set(ids)), 'mídia repetida'
    shas = [escolhidas[i]['candidate']['aquisicao']['sha256'] for i in ids]
    assert len(shas) - len(set(shas)) <= 1   # the SAME video may serve two sentences only via distinct reviewed needs
    assert gate['pronto_para_tts'] and gate['capacidade_s'] >= 10


def test_pauta_inedita_impossivel_gera_diagnostico_preciso(tmp_path):
    _, rel, _, _, (_, _, _, gate, audit) = _rodar(tmp_path, mundo_vazio=True)
    assert not audit['applied'] and not gate['pronto_para_tts']
    assert audit['missing_core_units'] == ['f1:1']
    assert audit['diagnostico_unidades'] == {'f1:1': 'SEM_EVIDENCIA_REVISADA'} or audit['reason'] == 'NO_REVIEWED_EVIDENCE'
    assert rel['parada'] is None and rel['telemetria']['motivo_parada']


def test_motor_sem_condicionais_por_tema():
    import inspect
    import re
    from src.v4 import aquisicao_dirigida_e405, verificacao_factual_e405
    from src.v4.formatos import asset_first_e405
    for mod in (aquisicao_dirigida_e405, verificacao_factual_e405, asset_first_e405):
        src = inspect.getsource(mod)
        assert not re.search(r"['\"](estuario|hidro_reversivel|jubartes)['\"]", src), mod.__name__
