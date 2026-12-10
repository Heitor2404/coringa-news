"""E407 — auditoria incremental pós-voz (A/B/C/E): conflito temporal cumulativo,
recuperação conjunta antes de nova voz, autorização da voz e reuso das palavras medidas."""
import ast
import json
from pathlib import Path

import pytest

from src.v4.formatos import replanejamento_temporal_e405 as RT
from src.v4.formatos import ponte_cobertura_filme as P

ROOT = Path(__file__).resolve().parents[1]


def _ch(title, *needs, unit=None):
    return {'title': title, 'needs': list(needs), 'claims': [{'unit': unit or title + ':1', 'needs': list(needs), 'text': title}]}


# ---------------------------------------------------------------- A
def test_contraexemplo_da_auditoria_conflito_cumulativo_sem_deficit_local_grande():
    """3 capítulos de 120 quadros, mínimos 42, capacidades 90/90/240: nenhum
    déficit local passa de 36 quadros, mas o prefixo [0,1] é inviável."""
    lim, ends = [(42, 90), (42, 90), (42, 240)], [120, 240, 360]
    assert RT.ajustar(lim, ends, 36) is None
    assert all((e - s) - hi <= 36 for (lo, hi), s, e in zip(lim, [0, 120, 240], ends))  # diagnóstico antigo: vazio
    assert RT.conflitos_cumulativos(lim, ends, [36] * 3) == [{'tipo': 'FALA_LONGA', 'fronteira': 1, 'capitulos': [0, 1], 'quadros': 24}]
    case = {'chapters': [_ch('A', 'a'), _ch('B', 'b'), _ch('C', 'c')]}
    chosen = {'a': {'min': 1.4, 'cap': 3.0}, 'b': {'min': 1.4, 'cap': 3.0}, 'c': {'min': 1.4, 'cap': 8.0}}
    novo, rep = RT.fronteiras_capitulos(case, chosen, ends)
    assert novo is None and rep['capitulos_a_corrigir'] == ['A', 'B'] and rep['indices_a_corrigir'] == [0, 1]


def test_excesso_cumulativo_e_ultimo_capitulo_fixo():
    """Fala curta demais para os mínimos de três capítulos juntos (último fixo)."""
    lim, ends = [(100, 200), (100, 200), (100, 200)], [100, 200, 270]
    assert RT.ajustar(lim, ends, 36) is None
    assert RT.conflitos_cumulativos(lim, ends, [36] * 3) == [{'tipo': 'FALA_CURTA', 'fronteira': 2, 'capitulos': [0, 1, 2], 'quadros': 30}]


def test_todos_os_conflitos_independentes_numa_so_passada():
    lim = [(42, 90), (42, 90), (42, 400), (42, 80), (42, 80), (42, 400)]
    ends = [120, 240, 360, 480, 600, 720]
    conf = RT.conflitos_cumulativos(lim, ends, [36] * 6)
    assert [c['capitulos'] for c in conf] == [[0, 1], [3, 4]]


def test_numeros_reais_da_producao_8_nomeiam_os_capitulos_em_conflito():
    """Run 48544407970: relatório real dizia capitulos_a_corrigir=[]."""
    lim = [(208, 228), (207, 279), (208, 228), (104, 114), (156, 228), (188, 342), (104, 114), (114, 114), (208, 228), (192, 264), (208, 228)]
    ends = [229, 498, 727, 825, 1011, 1253, 1398, 1515, 1688, 1877, 2078]
    assert RT.ajustar(lim, ends, 36) is None
    assert RT.conflitos_cumulativos(lim, ends, [36] * 11) == [{'tipo': 'FALA_CURTA', 'fronteira': 10, 'capitulos': [8, 9, 10], 'quadros': 9}]


# ---------------------------------------------------------------- B
def _caso_reducao():
    case = {'chapters': [_ch('A', 'a1', 'a2', unit='f1:1'), _ch('B', 'b1', unit='f2:1')], 'editorial_asset_first': {'core_units': []}}
    chosen = {i: {'min': 1.4, 'cap': 3.8, 'kind': 'photo'} for i in ('a1', 'a2', 'b1')}
    return case, chosen, [40, 140]


def test_reducao_de_planos_e_tentada_quando_a_fronteira_de_capitulo_falha():
    case, chosen, ends = _caso_reducao()
    assert RT.fronteiras_capitulos(case, chosen, ends)[0] is None  # fluxo antigo parava aqui
    res = RT.recuperar_pos_voz(case, chosen, ends, [])
    assert res['status'] == 'SINCRONIZADO' and res['metodo'] == 'REDUCAO_DE_PLANOS'
    assert [ch['needs'] for ch in res['case']['chapters']] == [['a1'], ['b1']]
    starts = [0] + res['imagem_ends'][:-1]
    for ch, s, e in zip(res['case']['chapters'], starts, res['imagem_ends']):
        lo, hi = RT._limites(chosen, ch['needs'])
        assert lo <= e - s <= hi and abs(e - ends[res['case']['chapters'].index(ch)]) <= 36
    assert res['imagem_ends'][-1] == 140  # fala preservada, nada esticado


def test_alternativas_revisadas_de_todos_os_capitulos_do_conflito():
    case = {'chapters': [_ch('A', 'a'), _ch('B', 'b'), _ch('C', 'c')], 'editorial_asset_first': {'core_units': []}}
    chosen = {'a': {'min': 1.4, 'cap': 3.0}, 'b': {'min': 1.4, 'cap': 3.0}, 'c': {'min': 1.4, 'cap': 8.0}}
    pedidos = []

    ch_all = {**chosen, 'a_alt': {'min': 1.4, 'cap': 3.0}, 'b_alt': {'min': 1.4, 'cap': 3.0}}

    def alternativas(indices):
        pedidos.append(indices)
        return {0: [('a_alt', 'A:1')], 1: [('b_alt', 'B:1')]}, ch_all, lambda c: ch_all
    res = RT.recuperar_pos_voz(case, chosen, [120, 240, 360], [], alternativas=alternativas)
    assert pedidos == [[0, 1]]  # os dois capítulos do prefixo inviável, não só os >1,2 s
    assert res['status'] == 'SINCRONIZADO' and res['metodo'] == 'REPARO_GUIADO_POR_CONFLITO'
    # one reviewed alternative is enough (the search does not attach everything)
    usados = [i for ch in res['case']['chapters'] for i in ch['needs']]
    assert len(usados) == 4 and ('a_alt' in usados) != ('b_alt' in usados)


def test_sem_solucao_relata_todas_as_tentativas_sem_inventar_sincronia():
    case = {'chapters': [_ch('A', 'a')], 'editorial_asset_first': {'core_units': []}}
    res = RT.recuperar_pos_voz(case, {'a': {'min': 1.4, 'cap': 3.8}}, [300], [])
    assert res['status'] == 'SEM_SOLUCAO'
    assert [t['etapa'] for t in res['tentativas']] == ['CORTE_ATUAL', 'SINCRONIA_CONJUNTA', 'REDUCAO_DE_PLANOS']


def _obs(**kw):
    pts = [{'indice': k, 'elementos': [{'nome': 'montanha', 'bbox': [0.1, 0.1, 0.5, 0.5]}]} for k in range(3)]
    return {'veredito': 'pertinente', 'mudanca_observada': False, 'indices_mudanca': [], 'sujeito_visivel': True, 'pontos': pts, **kw}


def test_minimo_de_inteligibilidade_so_encurta_com_prova_da_revisao():
    assert P.amostras_necessarias(_obs(), {'evidencia_visual': 'contexto'}) == 1
    assert P.amostras_necessarias(_obs(), {'evidencia_visual': 'movimento'}) is None
    assert P.amostras_necessarias(_obs(mudanca_observada=True, indices_mudanca=[1, 2]), {}) is None
    assert P.amostras_necessarias(_obs(sujeito_visivel=False), {}) is None
    sem_bbox = _obs()
    sem_bbox['pontos'][2]['elementos'] = []
    assert P.amostras_necessarias(sem_bbox, {}) is None


# ---------------------------------------------------------------- C
def test_autorizacao_da_voz_so_no_ramo_que_pede_voz_nova():
    """Auditoria C: OV/tts/livre não podem ser variáveis de main usadas fora
    do ramo autorizado (UnboundLocalError com voz reaproveitada)."""
    tree = ast.parse((ROOT / 'scripts/qa_documentario_integral_e254.py').read_text())
    main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'main')
    aut = next(n for n in ast.walk(main) if isinstance(n, ast.FunctionDef) and n.name == 'autorizar_tts')
    dentro = {id(n) for n in ast.walk(aut)}
    fora = [n.id for n in ast.walk(main) if isinstance(n, ast.Name) and n.id in ('OV', 'tts', 'livre', 'saldo') and id(n) not in dentro]
    assert fora == []
    chamadas = [n for n in ast.walk(main) if isinstance(n, ast.Call) and getattr(n.func, 'id', None) == 'autorizar_tts']
    assert len(chamadas) == 2  # voz nova e variante textual, nunca no reuso


# ---------------------------------------------------------------- E
def test_palavras_medidas_reutilizadas_sem_nova_transcricao(tmp_path, monkeypatch):
    from src import voz
    wav = tmp_path / 'a.wav'
    wav.write_bytes(b'RIFF' + b'\0' * 100)
    pal = [{'w': 'um', 'start': 0.1, 'end': 0.3}]
    cache = voz.gravar_medicao(tmp_path / 'p.json', wav, pal, 'TESTE')
    assert voz.ler_medicao(cache, wav) == pal
    outro = tmp_path / 'b.wav'
    outro.write_bytes(b'RIFF' + b'\1' * 100)
    assert voz.ler_medicao(cache, outro) is None  # áudio diferente: nunca cache obsoleto
    monkeypatch.setenv('WHISPER_MODELO', 'small')
    assert voz.ler_medicao(cache, wav) is None  # medidor diferente
    monkeypatch.delenv('WHISPER_MODELO')
    monkeypatch.setattr(voz, '_palavras_do_audio', lambda w: (_ for _ in ()).throw(AssertionError('transcreveu de novo')))
    monkeypatch.setattr(voz, '_duracao', lambda w: 1.0)
    monkeypatch.setattr(voz, '_conferir_fala', lambda p, f, d: 'nao bate')
    voz.TEMPOS.clear()
    assert voz.medir_gravacao(wav, [{'fala': 'um'}], cache=cache) is None  # roteiro sempre reconferido
    assert voz.TEMPOS.get('palavras_reutilizadas') is True


def test_duracao_falada_de_cada_afirmacao_vem_das_palavras_medidas():
    case = {'chapters': [{'title': 'A', 'needs': ['x', 'y'], 'claims': [
        {'unit': 'a:1', 'text': 'Primeira frase aqui.', 'needs': ['x']}, {'unit': 'a:2', 'text': 'Segunda frase dita.', 'needs': ['y']}]},
        _ch('B', 'b')]}
    words = [{'w': w, 's': s} for w, s in [('Primeira', 0.1), ('frase', 0.5), ('aqui', 1.0), ('Segunda', 2.0), ('frase', 2.4), ('dita', 2.8)]]
    assert RT.duracoes_faladas(case, [120, 210], words) == {(0, 0): 2.0, (0, 1): 2.0, (1, 0): 3.0}


def test_planejador_aceita_meta_por_afirmacao():
    from src.v4 import planejador_global_e405 as PG
    needs = {'a': {'central': True, 'capitulo': 0, 'afirmacao': (0, 0)}}
    opcoes = {'a': [{'chave': 'a#0', 'reserva': {}, 'cap': 3.8, 'min': 3.4, 'qualidade': 1, 'modalidade': 'video'},
                    {'chave': 'a#m0', 'reserva': {}, 'cap': 7.6, 'min': 3.4, 'qualidade': 1, 'modalidade': 'video'}]}
    r = PG.planejar(needs, opcoes, lambda x, y: False, minimo_s=0, metas_capitulos={(0, 0): 4.7})
    assert r['escolha'] == {'a': 1}  # the measured 4.7 s claim gets the longer reviewed option


def test_duracao_medida_da_frase_exige_a_capacidade_real_no_planejamento(tmp_path, monkeypatch):
    from src.v4.formatos import duracoes_medidas_e407 as DM
    from src.v4.formatos import asset_first_e405 as AF
    case = {'chapters': [{'title': 'A', 'needs': ['x'], 'claims': [{'unit': 'f1:1', 'text': 'Um avião voa bem acima das montanhas aqui.', 'needs': ['x']}]}]}
    words = [{'w': w, 's': 0.2 + 0.4 * i} for i, w in enumerate('Um avião voa bem acima das montanhas aqui.'.split())]
    arq = tmp_path / DM.ARQUIVO
    assert DM.gravar(arq, case, [140], words, audio_sha256='x', medicao='ENVELOPE') is None  # só medição real
    DM.gravar(arq, case, [140], words, audio_sha256='x', medicao='PALAVRAS_MEDIDAS')
    monkeypatch.setenv(DM.ENV, str(arq))
    assert DM.segundos(['Um avião voa bem acima das montanhas aqui.']) == round(140 / 30, 3)
    assert DM.segundos(['Outra frase diferente.']) is None  # texto alterado: intervalo genérico
    um = {'x': {'kind': 'video', 'min': 3.47, 'cap': 3.8, 'need': {'evidencia_visual': 'movimento'}}}
    # generic (8 words, 2.7-4.3 s): one 3.8 s shot is enough; measured 7.0 s
    # (slow delivery): even with both J/L cuts (2.4 s) it needs a second shot
    assert AF.combinations(['x'], um, 8, opening=True) is not None
    assert AF.combinations(['x'], um, 8, opening=True, medido_s=7.0) is None
    dois = {**um, 'y': {'kind': 'video', 'min': 1.4, 'cap': 3.8, 'need': {'evidencia_visual': 'contexto'}}}
    assert AF.combinations(['x', 'y'], dois, 8, opening=True, medido_s=7.0)[3] == ['x', 'y']
    # a sentence measured SHORTER than the generic band is not discarded by the
    # minimum of its shot when the J/L cuts can absorb it (necessary condition)
    assert AF.combinations(['x'], um, 8, opening=True, medido_s=2.0) is not None


def test_pedido_de_medicao_pos_voz_so_dentro_de_aquisicao_isolada():
    from scripts.portao_validacao_privada_e405 import validar_pedido_v2
    base = {'schema': 'coringa.validation.private.launch.v2', 'id': 'e406-tibete-medicao-1', 'cases': ['tibete_avioes'],
            'mode': 'private_validation', 'publish': False, 'production_release': False,
            'progresso': {'tibete_avioes': {'run_id': 48544407970, 'commit': 'fb7e4b1c9298', 'release_id': 0}}, 'originais': {}}
    assert validar_pedido_v2({**base, 'somente_aquisicao': True, 'medicao_pos_voz': True})
    with pytest.raises(ValueError, match='MEDICAO-POS-VOZ'):
        validar_pedido_v2({**base, 'medicao_pos_voz': True})
    assert validar_pedido_v2({**base, 'medicoes': {'tibete_avioes': {'run_id': 1, 'commit': 'a' * 12}}})
    with pytest.raises(ValueError, match='MEDICOES'):
        validar_pedido_v2({**base, 'medicoes': {'outro': {'run_id': 1, 'commit': 'a' * 12}}})


def test_revisao_pontual_do_acervo_nao_abre_busca_nem_download(monkeypatch):
    """Only originals ALREADY in the library are reviewed; external leads and
    network routes stay closed (no search, no download)."""
    from src.v4 import aquisicao_dirigida_e405 as AQ
    monkeypatch.setenv('CORINGA_E407_SOMENTE_ACERVO', '1')
    inspecionados, buscas = [], []
    amb = AQ.Ambiente(local=lambda n: [], inspecionar=lambda c, n: inspecionados.append(c['source_id']) or {'estado': 'INSUFICIENTE', 'motivo': 'SEM_PERTINENCIA'},
                      planejar=lambda rev: ({}, {'lacunas': []}), pode_continuar=lambda: True,
                      buscar=lambda n, **k: buscas.append(1) or ([], []))
    case = {'fatos': [{'id': 'f1', 'descricao': 'x', 'fonte': 'https://example.org'}], 'chapters': [{'title': 'f1', 'needs': ['n1']}]}
    n = {'id': 'n1', 'necessidade': 'registro', 'fatos': ['f1'], 'sujeito': 'montanhas', 'mostrar': 'cordilheira', 'evidencia_visual': 'estatica',
         'pesquisa': {'consultas_en': ['himalaya aerial']}}
    amb.local_por_sha = lambda h, lead: {'fonte': 'biblioteca_v3', 'tipo': 'video', 'pagina': 'p2', 'source_id': 'restaurado', 'sha_catalogo': h}
    d = AQ.DiretorAquisicao(case, [n], amb)
    s = d.S['n1']
    ja = {'fonte': 'commons', 'tipo': 'video', 'pagina': 'https://commons.wikimedia.org/wiki/File:y', 'source_id': 'ja-baixado'}
    d.prog_identidades[AQ.identidade(ja)] = 'h2'
    s['fila'] = [{'fonte': 'commons', 'tipo': 'video', 'pagina': 'https://commons.wikimedia.org/wiki/File:x', 'source_id': 'externo'}, ja,
                 {'fonte': 'biblioteca_v3', 'tipo': 'video', 'pagina': 'p', 'source_id': 'acervo', 'sha_catalogo': 'h'}]
    s['rotas'] = ['pool', 'necessidade']
    for _ in range(5):
        d.passo('n1')
    # library item AND the remote lead whose original was restored are reviewed (from local bytes)
    assert sorted(inspecionados) == ['acervo', 'ja-baixado'] and buscas == [] and s['esgotada']
