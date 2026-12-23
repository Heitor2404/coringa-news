"""E451: redação local ancorada no acervo, conferência e ciclo de replanejamento. Defeitos reais do Niágara (run 50410272741) viram regressão."""
import json
from src.v4 import redacao_e451 as RD
from scripts import e451_documentario as D

RES = {'assunto': 'Cataratas do Niágara', 'assunto_en': 'Niagara Falls'}
PS = [{'id': 'p1', 'texto': 'As Cataratas do Niágara despejam 168 mil metros cúbicos de água por minuto.', 'titulo': 'Cataratas do Niágara', 'url': 'https://pt.wikipedia.org/wiki/N', 'lang': 'pt'},
      {'id': 'p2', 'texto': 'The Rainbow Bridge opened in 1941 below the falls.', 'titulo': 'Niagara Falls', 'url': 'https://en.wikipedia.org/wiki/N', 'lang': 'en'}]


def it(i, tipo='foto', mud=.0, titulo='Niagara'):
    return {'id': f'a{i}', 'chave': f'k{i}', 'tipo': tipo, 'titulo': titulo, 'descricao': '', 'duracao_s': 20., 'inicio_s': 2. if tipo != 'foto' else None, 'mudanca': mud, 'sha256': f'{i:064d}',
            'pagina': f'https://x/{i}', 'cego': {'main_subject': 'waterfall', 'visible_action': 'water falls'}}


def test_defeitos_reais_do_niagara_caem_por_codigo():
    assert 'FRASE_CORTADA' in RD.defeitos_de_texto('Em 1879, o estado comissionou Olmsted e James T.')
    assert 'FRASE_CORTADA' in RD.defeitos_de_texto('O nome Seneca significa que as falésias estão.')
    for t in ('Esta imagem foi tirada do lado canadense.', 'A figura silhuetada está presente na fotografia original.', 'Pattinson fotografou Horseshoe Falls para ilustrar obras famosas.'):
        assert 'FALA_DA_IMAGEM' in RD.defeitos_de_texto(t)
    assert 'PRONOME_SOLTO' in RD.defeitos_de_texto('Ela despeja milhões de litros por minuto.')
    assert 'INGLES_NO_TEXTO' in RD.defeitos_de_texto('A primeira ponte ficava perto do river e caiu.')
    assert RD.defeitos_de_texto('Horseshoe Falls é a maior das três quedas do Niágara.') == []


class Falso:
    """Redator de mentira: responde pela forma do esquema."""
    def __init__(self, frases, conf):
        self.f, self.c, self.pedidos = frases, conf, []

    def __call__(self, prompt, schema, n):
        self.pedidos.append(prompt)
        if 'interesse' in str(schema):
            return {'itens': [{'i': i, 'texto': json.loads(l)['frase'], 'interesse': 3} for i, l in enumerate(prompt.split('ITENS\n')[1].splitlines())]}
        if 'itens' in schema['properties']:
            return {'itens': [{'i': i, 'trecho': json.loads(l)['passagem'][:60], 'passagem': 'SUSTENTA', 'portugues': 'ok', 'arquivo': 'coisa', 'motivo': '', **self.c.get(json.loads(l)['frase'], {})}
                              for i, l in enumerate(prompt.split('ITENS\n')[1].splitlines())]}
        return {'frases': self.f.pop(0) if self.f else []}


def fr(t, a=('a1',), p=('p1',)):
    return {'passagens': list(p), 'acervo': list(a), 'texto': t, 'sujeito': 'Niágara', 'papel': 'contexto'}


BOA = 'As Cataratas despejam 168 mil metros cúbicos por minuto.'
PONTE = 'A Rainbow Bridge foi inaugurada em 1941 abaixo das quedas.'


def test_conferencia_separa_fato_portugues_e_arquivo():
    conf = {PONTE: {'arquivo': 'outra'}, BOA: {'arquivo': 'afirmacao'}}
    ped = Falso([[fr(BOA, ('a1', 'a2')), fr(PONTE, ('a2', 'a3'), ('p2',)), fr('As Cataratas do Niágara despejam 200 mil metros por minuto.')], []], conf)
    r = RD.Redator(ped, 'm', {})
    out = r.frases(RES, PS, [it(1), it(2), it(3)], 3)
    assert [(f['texto'], f['visivel']) for f in out] == [(BOA, 'afirmacao')]
    m = [x['motivos'][0] for x in r.log[0]['recusadas']]
    assert any(x.startswith('NUMERO_FORA') for x in m) and 'ARQUIVO_DE_OUTRA_COISA' in m
    assert 'ERROS A NÃO REPETIR' in [p for p in ped.pedidos if 'ACERVO\n' in p][1]          # o segundo pedido leva o motivo


def test_frase_longa_exige_dois_arquivos_e_fato_repetido_cai():
    longa = 'As Cataratas do Niágara despejam juntas 168 mil metros cúbicos de água por minuto.'
    r = RD.Redator(Falso([], {}), 'm', {})
    ok, ruins = r._conferir([fr(longa), fr(BOA)], PS, [it(1)], RES, [])
    assert ruins[0]['motivos'] == ['LONGA_COM_UM_ARQUIVO'] and [f['texto'] for f in ok] == [BOA]
    ok, ruins = r._conferir([fr(longa, ('a1', 'a2'))], PS, [it(1), it(2)], RES, [BOA])
    assert not ok and 'FATO_REPETIDO' in ruins[0]['motivos']


def test_abertura_so_recebe_video_com_acao_e_prefere_afirmacao_visivel():
    ped = Falso([[{'acervo': 'a2', 'passagens': ['p1'], 'texto': BOA, 'sujeito': 'Niágara'}]], {})
    r = RD.Redator(ped, 'm', {})
    assert r.ganchos(RES, PS, [it(1)]) == []
    g = r.ganchos(RES, PS, [it(1), it(2, 'video', .3), it(3, 'video', .001)])
    assert [f['acervo'] for f in g] == [['a2']] and 'a3 |' not in ped.pedidos[0] and 'a1 |' not in ped.pedidos[0]


def test_mesmo_pedido_nao_paga_duas_vezes():
    c, ped = {}, Falso([[fr(BOA)]], {})
    RD.Redator(ped, 'm', c).frases(RES, PS, [it(1)], 1)
    n = len(ped.pedidos)
    r = RD.Redator(ped, 'm', c)
    r.frases(RES, PS, [it(1)], 1)
    assert len(ped.pedidos) == n and r.chamadas == 0


def test_consulta_de_acervo_so_usa_coisa_citada_nos_documentos():
    r = RD.Redator(lambda *a: {'consultas': ['Rainbow Bridge', 'Rainbow bridge', 'Eiffel Tower night']}, 'm', {})
    assert r.consultas(RES, PS) == ['Rainbow Bridge']


def test_montagem_nunca_perde_a_abertura_nem_inventa_indice():
    r = RD.Redator(lambda *a: {'titulo': 'A força do Niágara', 'ordem': [5, 2, 5], 'fora': [7]}, 'm', {})
    assert r.montar(RES, {2: 'x', 3: 'abre', 5: 'y', 7: 'z', 9: 'w'}, 3) == ([3, 5, 2, 9], [7], 'A força do Niágara')
    quebra = RD.Redator(lambda *a: 1 / 0, 'm', {})
    assert quebra.montar(RES, {2: 'x', 3: 'abre'}, 3)[0] == [3, 2]


def filme(n, provas):
    f = D.Filme(RES, PS, [it(i) for i in range(1, 9)], 'x', '.', {})
    f.frases = [{'texto': BOA, 'visivel': 'afirmacao', 'gancho': i == 0} for i in range(n)]
    f.provas = {i: [{'item': f'a{k + 1}', 'grau': g, 'need': {'id': f'n{k}'}} for k, g in enumerate(gs)] for i, gs in provas.items()}
    return f


def test_nucleo_so_aceita_afirmacao_visivel_com_prova_direta():
    """'Dois corpos foram removidos debaixo das quedas' sobre um panorama tinha virado prova direta."""
    f = filme(4, {0: ['direta'], 1: ['contexto'], 2: ['direta'], 3: ['direta']})
    f.frases[3]['visivel'] = 'coisa'
    assert f.aberturas() == [0] and f.centrais(0) == [0, 2]
    f.provas[0][0]['grau'] = 'contexto'
    assert f.aberturas() == []


def test_frase_com_mais_fala_que_imagem_nao_conta():
    f = filme(1, {0: ['direta']})
    f.frases[0]['texto'] = ' '.join(['palavra'] * 14) + '.'
    assert f.cobertas() == [] and f.segundos() == 0
    f.provas[0].append({'item': 'a2', 'grau': 'direta', 'need': {'id': 'z'}})
    assert f.cobertas() == [0]


def test_aparar_tira_contexto_do_fim_e_preserva_abertura_nucleo_e_fecho():
    fs = [{'texto': ' '.join(['p'] * 13)} for _ in range(5)]                  # 5 s cada
    pv = {0: [{'grau': 'direta'}], 1: [{'grau': 'contexto'}], 2: [{'grau': 'direta'}], 3: [{'grau': 'contexto'}], 4: [{'grau': 'contexto'}]}
    assert D.aparar([0, 1, 2, 3, 4], fs, pv, [0, 2], teto=20) == [0, 1, 2, 4]
    assert D.aparar([0, 1, 2, 3, 4], fs, pv, [0, 1, 2, 3], teto=1) == [0, 1, 2, 3, 4]


def test_um_modelo_por_vez():
    vivos, log = set(), []

    class S:
        def __init__(self, n): self.n = n
        def __enter__(self): assert not vivos; vivos.add(self.n); return self
        def __exit__(self, *a): vivos.discard(self.n)
        def __call__(self, *a, **k): log.append(self.n); return {}
    import scripts.e426_modelo_local as M
    a, b = M.Local, M.Texto
    M.Local, M.Texto = lambda *x, **k: S('v'), lambda *x, **k: S('t')
    try:
        m = D.Modelos('v', 't', '.')
        m.visao([], '', {}); m.visao([], '', {}); m.texto('', {}, 9); m.visao([], '', {}); m.fechar()
    finally:
        M.Local, M.Texto = a, b
    assert log == ['v', 'v', 't', 'v'] and m.trocas == 3 and not vivos


def test_nome_traduzido_so_vale_se_o_original_esta_na_passagem():
    """Ensaio 51117264768: "Estados Unidos" e "Segunda Guerra Mundial" caíam como nome fora dos documentos."""
    ps = PS + [{'id': 'p3', 'texto': 'After World War II tourism grew in the United States.', 'titulo': 'Niagara Falls', 'url': 'https://en.wikipedia.org/wiki/N', 'lang': 'en'}]
    r = RD.Redator(Falso([], {}), 'm', {})
    t = 'O turismo cresceu nos Estados Unidos após a Segunda Guerra.'
    assert [f['texto'] for f in r._conferir([fr(t, ('a1',), ('p3',))], ps, [it(1)], RES, [])[0]] == [t]
    assert r._conferir([fr(t, ('a1',), ('p1',))], PS, [it(1)], RES, [])[1][0]['motivos'][0].startswith('NOME_FORA')


def test_cada_video_tem_a_sua_abertura_e_origem_repetida_nao_concorre():
    """Ensaio 51117264768: seis aberturas idênticas para o mesmo vídeo."""
    a, b, c = it(1, 'video', .4), it(2, 'video', .3), it(3, 'video', .2)
    c['sha256'] = a['sha256']
    vistos = []
    def pedir(p, s, n):
        if 'frases' in s['properties']:
            vistos.append([x['properties']['acervo']['const'] for x in s['properties']['frases']['prefixItems']])
            return {'frases': [{'acervo': i, 'passagens': ['p1'], 'texto': '', 'sujeito': 'x'} for i in vistos[-1]]}
    assert RD.Redator(pedir, 'm', {}).ganchos(RES, PS, [a, b, c]) == [] and vistos == [['a1', 'a2']]


def test_aquisicao_nao_usa_o_teto_historico_que_so_vale_para_uma_fonte(monkeypatch):
    """Run 51130808332: 50 de 50 downloads caíram por VIDEO_LIMITE_BYTES_INVALIDO; o teto por arquivo é do transporte."""
    from scripts import qa_pesquisa_documental_e246 as Q
    from src.v4.autonomia_e411 import aquisicao as AQ
    visto = {}
    monkeypatch.setattr(Q, 'sample', lambda *a, **k: visto.update(k) or ({}, None, 'x'))
    AQ.sample_canonico({'tipo': 'video'}, '.', None, {})
    assert visto.get('max_video_bytes') is None and AQ.TETO_ARQUIVO == 320_000_000


def test_busca_ocupada_do_commons_e_repetida_e_nao_derruba_a_pauta(monkeypatch):
    from scripts import e426_sonda as S
    resp = [{'error': {'code': 'cirrussearch-too-busy-error'}}, {'query': {'search': []}}]
    class R:
        status_code = 200
        def raise_for_status(self): pass
        def json(self): return resp.pop(0)
    monkeypatch.setattr(S.S, 'get', lambda *a, **k: R())
    monkeypatch.setattr(S.time, 'sleep', lambda s: None)
    assert S.api(list='search') == {'query': {'search': []}} and not resp


def test_foto_da_nasa_leva_a_pagina_oficial_e_id_com_espaco_vale():
    """Apollo 11: 10 fotos da NASA caíam por MISSING_PAGE_OR_CREDIT e IDs com espaço por NASA_ID."""
    import re
    from src.v4.formatos import filme_editorial as F
    nid = 'NHQ 2019 0719 Apollo 11'
    pg = 'https://images.nasa.gov/details/NHQ%202019%200719%20Apollo%2011'
    u = 'https://images-assets.nasa.gov/video/x/x~large.mp4'
    a = {'license': 'REVIEW_PENDING', 'page': pg, 'credit': 'NASA', 'expected_sha256': 'a' * 64, 'rights_status': 'REVIEW_PENDING',
         'documentary_receipt': {'provedor': 'nasa_video', 'sha256_origem': 'a' * 64, 'url_adquirida': u, 'bytes': 9, 'publicar': False, 'direitos_aprovados': False,
                                 'recibo': {'direitos': 'PENDENTE_AUDITORIA_INDIVIDUAL', 'nasa_id': nid, 'asset_response_sha256': 'b' * 64, 'variantes_declaradas': [{'href_https': u}]}}}
    assert F.recibo_documental_valido(a)
    a['page'] = pg + 'x'
    assert not F.recibo_documental_valido(a)


def test_triagem_por_metadado_antes_de_baixar_e_falha_nao_descarta():
    itens = [('Hoover Dam Close up 1', ''), ('J. Edgar Hoover portrait', ''), ('Hoover Dam (Blendon Township), Ohio', '')]
    r = RD.Redator(lambda p, s, n: {'notas': [2, 0, 0][:s['properties']['notas']['minItems']]}, 'm', {})
    assert r.triar({'assunto_en': 'Hoover Dam'}, 'x', [], itens) == [2, 0, 0]
    assert RD.Redator(lambda *a: 1 / 0, 'm', {}).triar({'assunto_en': 'Hoover Dam'}, 'x', [], itens) == [1, 1, 1]


def test_arquivo_recebe_frase_do_que_mostra_e_vazio_nao_vira_frase():
    """Etna (run 51134715456): fatos datados sobre fotos atuais, 4 provas em 60 revisões."""
    vistos = []
    def pedir(p, s, n):
        if 'itens' in s['properties']:
            return {'itens': [{'i': i, 'trecho': PS[0]['texto'], 'passagem': 'SUSTENTA', 'portugues': 'ok', 'arquivo': 'coisa', 'motivo': '', 'texto': '', 'interesse': 3} for i in range(s['properties']['itens']['minItems'])]}
        ids = [x['properties']['acervo']['const'] for x in s['properties']['frases']['prefixItems']]
        vistos.append(ids)
        return {'frases': [{'acervo': i, 'coisa': 'as quedas', 'passagens': ['p1'], 'texto': BOA if i == 'a2' else ''} for i in ids]}
    r = RD.Redator(pedir, 'm', {})
    out = r.por_arquivo(RES, PS, [it(1), it(2), it(3)], lote=2)
    assert vistos == [['a1', 'a2'], ['a3']] and [(f['acervo'], f['texto']) for f in out] == [(['a2'], BOA)]
    assert 'ANO_POR_EXTENSO' in RD.defeitos_de_texto('A lava de mil novecentos e vinte e oito destruiu uma vila.')
    assert 'ANO_POR_EXTENSO' not in RD.defeitos_de_texto('As quedas despejam 168 mil metros cúbicos por minuto.')


def test_lote_alterna_series():
    a = [{**it(i), 'titulo': t} for i, t in enumerate(['Hoover Dam Close up 1', 'Hoover Dam Close up 2', 'Lake Mead', 'Hoover Dam Close up 3'], 1)]
    assert [x['id'] for x in D.espalhar(a)] == ['a1', 'a3', 'a2', 'a4']


def test_conferencia_precisa_mostrar_o_trecho_e_o_codigo_verifica():
    assert RD.trecho_real('despejam 168 mil metros cúbicos', PS[0]['texto']) and RD.trecho_real('The Rainbow Bridge opened in 1941', PS[1]['texto'])
    assert not RD.trecho_real('nenhum', PS[0]['texto']) and not RD.trecho_real('técnicos ajustam o rover em trajes brancos', PS[0]['texto'])
    r = RD.Redator(Falso([], {BOA: {'trecho': 'a água desce branca pela borda'}}), 'm', {})
    assert r._conferir([fr(BOA)], PS, [it(1)], RES, [])[1][0]['motivos'][0] == 'TRECHO_NAO_ESTA_NA_PASSAGEM'


def test_recusa_da_preparacao_vira_prova_a_trocar():
    m = 'pré-produção reprovada: [{"codigo": "F-FIXTURE-NAO-AUTORIZADA", "cena": "e426-f8-1-2a1b81", "motivo": "x"}]'
    assert D.blocos_da_preparacao(m) == {'e426-f8-1-2a1b81': 'F-FIXTURE-NAO-AUTORIZADA'}
    assert D.blocos_da_preparacao('outra falha') == {}


def test_arquivo_que_o_compositor_recusa_nao_gasta_revisao():
    assert D.compositor_recebe({'pagina': 'https://commons.wikimedia.org/wiki/File:X.jpg'})
    assert not D.compositor_recebe({'pagina': 'https://www.flickr.com/photos/1/2', 'fonte': 'openverse', 'tipo': 'foto', 'aquisicao': {}})


def test_fato_ja_provado_sai_do_recorte_e_o_lote_escolhe_as_passagens():
    ps = [*PS, {'id': 'p3', 'texto': 'The Cave of the Winds tour follows wooden walkways rebuilt every spring.', 'titulo': 'x', 'url': 'u', 'lang': 'en'}]
    x = {**it(1, titulo='Wooden walkways Cave of the Winds'), 'cego': {'main_subject': 'walkways', 'visible_action': ''}}
    assert [p['id'] for p in RD.passagens_do_lote(ps, [x], set(), limite=75)] == ['p3']
    assert 'p3' not in [p['id'] for p in RD.passagens_do_lote(ps, [x], {'p3'})]


def test_lapidacao_da_o_texto_que_sera_conferido():
    def ped(prompt, schema, n):
        return {'itens': [{'i': 0, 'texto': 'A Rainbow Bridge abriu em 1941, logo abaixo das quedas.', 'interesse': 4}]}
    f = RD.Redator(ped, 'm', {}).lapidar([fr(PONTE, p=('p2',))], PS)[0]
    assert f['texto'].startswith('A Rainbow Bridge abriu') and f['rascunho'] == PONTE and f['interesse'] == 4


def test_genero_do_numeral_e_frase_sem_prova_nao_conta():
    assert 'GENERO_DO_NUMERAL' in RD.defeitos_de_texto('A ponte atravessa o estreito de um milha.')
    assert 'GENERO_DO_NUMERAL' not in RD.defeitos_de_texto('A ponte atravessa o estreito de uma milha.')
    fm = D.Filme(RES, PS, [], 'x', None, {})
    fm.frases = [{'texto': '', 'papel': 'contexto', 'passagens': []}]
    assert fm.cobertas() == []
