"""E444: roteiro escrito a partir do acervo verificado. Regressões permanentes dos defeitos medidos no E426."""
from src.v4 import acervo_primeiro_e444 as A


def _arq(t, mime='video/webm', desc='', s=20):
    return {'t': 'File:' + t, 'mime': mime, 'w': 1920, 'h': 1080, 's': s, 'mb': 20, 'lic': 'Public domain', 'autor': 'NASA', 'desc': desc}


def _ok(x):
    return True


def test_relevancia_exige_o_termo_do_assunto_nao_so_o_genero():
    al = A.alvo('James Webb Space Telescope')
    assert A.relevancia(_arq('Space Shuttle launch.webm'), al) == 0           # "space"/"telescope" sozinhos não bastam
    assert A.relevancia(_arq('Webb mirror unfolds.webm'), al) > 0
    assert A.relevancia(_arq('Clean room.webm', desc='James Webb Space Telescope mirror'), al) > 0


def test_viabilidade_conta_arquivos_distintos_do_assunto():
    al = A.alvo('Fagradalsfjall')
    arqs = [_arq(f'Fagradalsfjall lava {i}.webm') for i in range(9)] + [_arq(f'Fagradalsfjall {i}.jpg', 'image/jpeg') for i in range(22)] + [_arq('Etna.webm')]
    v = A.viabilidade(arqs, al, _ok)
    assert v == {'arquivos': 32, 'utilizaveis': 32, 'relevantes': 31, 'videos': 9, 'fotos': 22, 'viavel': True}
    assert not A.viabilidade(arqs[:8] + arqs[9:20], al, _ok)['viavel']


def test_escolher_videos_primeiro_e_no_maximo_dois_da_mesma_serie():
    al = A.alvo('Kilauea')
    arqs = [_arq(f'Kilauea eruption part {i}.webm') for i in range(5)] + [_arq('Kilauea lava lake.webm'), _arq('Kilauea summit.jpg', 'image/jpeg')]
    e = [A.nome(x) for x in A.escolher(arqs, al, _ok, n=10)]
    assert sum('part' in x for x in e) == 2 and e[-1] == 'Kilauea summit' and 'Kilauea lava lake' in e


def _it(i, tipo='video', mud=.1):
    return {'id': f'a{i}', 'chave': f'k{i}', 'tipo': tipo, 'titulo': f'Arquivo {i}', 'descricao': 'Lava flow', 'duracao_s': 12, 'inicio_s': 0.0, 'mudanca': mud,
            'cego': {'main_subject': 'lava flow', 'visible_action': 'lava advances', 'readability': 'clear', 'medium': 'photo_or_video'}, 'sha256': str(i) * 64,
            'local_source': f'/tmp/{i}.webm'}


def test_ancorar_deriva_a_cena_do_arquivo_e_recusa_repeticao_e_frase_longa():
    inv = [_it(1), _it(2, 'foto', 0)]
    ok, ruins = A.ancorar([
        {'texto': 'A lava avança pelo vale em poucas horas.', 'acervo': 'a1'},
        {'texto': 'A mesma lava volta a aparecer aqui no vale.', 'acervo': 'a1'},
        {'texto': 'Uma frase longa demais que passa muito do limite de palavras permitido.', 'acervo': 'a2'},
        {'texto': 'Arquivo que não existe no inventário verificado.', 'acervo': 'a9'}], inv)
    assert [f['acervo'] for f in ok] == ['a1']
    assert ok[0]['mostrar_en'] == 'lava flow; lava advances' and ok[0]['evidencia'] == 'movimento' and ok[0]['consultas_en'] == ['Arquivo 1']
    assert [r['motivos'][0] for r in ruins] == ['ACERVO_REPETIDO', 'EXTENSAO_12_PALAVRAS', 'ACERVO_INEXISTENTE']


PS = [{'id': 'p1', 'texto': 'Em 2021 a lava do Fagradalsfjall avançou pelo vale de Geldingadalir.', 'url': 'u', 'titulo': 'Fagradalsfjall', 'lang': 'pt'},
      {'id': 'p2', 'texto': 'A erupção durou seis meses.', 'url': 'u', 'titulo': 'Fagradalsfjall', 'lang': 'pt'}]
RES = {'assunto': 'Fagradalsfjall', 'assunto_en': 'Fagradalsfjall', 'relacionados': []}


def _frase(t, a, central=False, ps=('p1',)):
    return {'texto': t, 'acervo': a, 'passagens': list(ps), 'sujeito': 'Fagradalsfjall', 'papel': 'contexto', 'central': central, 'reserva': False}


class _Pedir:
    def __init__(self, roteiros, trocas=()):
        self.roteiros, self.trocas, self.prompts = list(roteiros), list(trocas), []

    def __call__(self, prompt, schema):
        self.prompts.append((prompt, schema))
        if 'vereditos' in schema['properties']:
            import json, re
            n = len(json.loads(prompt[prompt.index('['):]))
            return {'vereditos': [{'i': i, 'veredito': 'SUSTENTA', 'motivo': 'ok'} for i in range(n)]}
        if 'titulo' in schema['properties']:
            return self.roteiros.pop(0)
        return self.trocas.pop(0)


def test_redator_abre_com_video_em_acao_e_o_esquema_so_aceita_ids_reais():
    inv = [_it(1, 'foto', 0), _it(2), _it(3, 'video', 0.0)]
    r = {'titulo': 'Lava na Islândia', 'pergunta': '', 'promessa': '', 'frases': [
        _frase('A lava do Fagradalsfjall avançou pelo vale em 2021.', 'a1', True),
        _frase('A erupção do Fagradalsfjall durou seis meses inteiros.', 'a2', True, ('p2',)),
        _frase('Em 2021 a lava avançou pelo vale de Geldingadalir.', 'a3', True)]}
    p = _Pedir([r, r, r])
    rot = A.Redator(p).escrever(RES, PS, inv)
    assert rot['frases'][0]['acervo'] == 'a2'                         # o único vídeo com ação virou o gancho
    sch = p.prompts[0][1]['properties']['frases']['items']['properties']
    assert sch['acervo'] == {'enum': ['a1', 'a2', 'a3']} and sch['passagens']['items'] == {'enum': ['p1', 'p2']}
    assert 'visível: lava flow; lava advances' in p.prompts[0][0]


def test_numero_fora_da_passagem_continua_recusado_no_roteiro_ancorado():
    inv = [_it(1), _it(2)]
    r = {'titulo': 'Lava na Islândia', 'pergunta': '', 'promessa': '', 'frases': [
        _frase('A lava do Fagradalsfjall avançou pelo vale em 2021.', 'a1', True),
        _frase('A erupção do Fagradalsfjall durou 9 meses inteiros agora.', 'a2', False, ('p2',))]}
    rot = A.Redator(_Pedir([r, r, r])).escrever(RES, PS, inv)
    assert [f['acervo'] for f in rot['frases']] == ['a1']


class _Rev:
    def __init__(self, diretas):
        self.diretas, self.vistos = set(diretas), []

    def julgar(self, im, need, fala, c):
        self.vistos.append((fala, need['mostrar']))
        return {'classe': 'direta' if fala in self.diretas else 'recusa', 'motivo': 'DEMONSTRA_A_FALA' if fala in self.diretas else 'FONTE_DECLARA_OUTRA_COISA', 'juizo': {}}


def test_replanejamento_troca_so_a_frase_recusada_por_arquivo_livre_e_julga_de_novo():
    inv = [_it(1), _it(2), _it(3)]
    rot = {'titulo': 't', 'frases': [dict(_frase('A lava do Fagradalsfjall avançou pelo vale em 2021.', 'a1', True), mostrar_en='x'),
                                     dict(_frase('A erupção do Fagradalsfjall durou seis meses inteiros.', 'a2', False, ('p2',)), mostrar_en='x')]}
    troca = {'frases': [{'i': 1, 'texto': 'Por seis meses a erupção do Fagradalsfjall continuou.', 'acervo': 'a3', 'passagens': ['p2'], 'sujeito': 'Fagradalsfjall'}]}
    rev = _Rev({'A lava do Fagradalsfjall avançou pelo vale em 2021.', 'Por seis meses a erupção do Fagradalsfjall continuou.'})
    red = A.Redator(_Pedir([], [troca]))
    j = A.provar_roteiro(red, rev, lambda *a: [b'q'], RES, PS, rot, inv, {f'k{i}': {} for i in (1, 2, 3)}, log=lambda *a: None)
    assert A.sequencia(rot, j) == [0, 1] and rot['frases'][1]['acervo'] == 'a3' and rot['frases'][1]['substitui'].startswith('A erupção')
    assert len(rev.vistos) == 3                                        # a frase já provada não é julgada de novo
    troca_prompt = next(p for p, _ in red.pedir.prompts if 'ARQUIVOS LIVRES' in p)
    assert 'a1 |' not in troca_prompt.split('ARQUIVOS LIVRES')[1] and 'a2 |' not in troca_prompt.split('ARQUIVOS LIVRES')[1]


def test_par_usa_a_mesma_chave_de_cache_do_recuperador():
    """O juízo do par e a revisão final pedem a mesma coisa: a segunda não chama o modelo."""
    from src.v4.revisor_local_e426 import Revisor
    chamadas = []

    def perguntar(im, t, s):
        chamadas.append(t[:20])
        if 'readability' in s['properties']:
            return {'medium': 'photo_or_video', 'main_subject': 'lava flow', 'visible_action': 'lava advances', 'readability': 'clear'}
        return {'source_says_it_is': 'lava', 'statement_needs': 'lava', 'same_thing': 'same_thing', 'needed_object_visible': 'yes', 'needed_action_visible': 'yes',
                'problem': 'none', 'viewer_would_be_misled': 'no', 'verdict': 'demonstrates'}
    rev = Revisor(perguntar, modelo='m')
    it = _it(1)
    f = _frase('A lava do Fagradalsfjall avançou pelo vale em 2021.', 'a1')
    q = [b'\xff\xd8a', b'\xff\xd8b']
    import src.v4.revisor_local_e426 as RV
    RV_m = RV.mudanca
    RV.mudanca = lambda im: .3
    try:
        A.julgar_par(rev, lambda *a: q, f, it, {'titulo': 'Arquivo 1'})
        need = {'mostrar': A.tiro(it)['shot_pt'].rstrip('. ') + ' | Frase factual: ' + f['texto'] + ' | Exigir evidência direta.', 'sujeito': 'Fagradalsfjall', 'evidencia_visual': 'movimento'}
        n = len(chamadas)
        rev.julgar(q, need, f['texto'], {'titulo': 'Arquivo 1'})
        assert len(chamadas) == n == 2
    finally:
        RV.mudanca = RV_m


def test_alvo_usa_o_nome_proprio_e_nao_o_genero():
    """Run 50349820343: sem artigo em inglês o título português virou consulta; e 'eruption' sozinho traria outro vulcão."""
    al = A.alvo('2021 Fagradalsfjall eruption')
    assert al['fortes'] == {'fagra'} and A.relevancia(_arq('Etna eruption 2021.webm'), al) == 0
    al = A.alvo('International Space Station')
    assert al['min'] == 2 and A.relevancia(_arq('Space Shuttle.webm'), al) == 0 and A.relevancia(_arq('International Space Station flyover.webm'), al) > 0


def test_nomes_proprios_do_pedido_em_portugues():
    from scripts.e444_documentario import nomes_proprios
    assert nomes_proprios('Erupção do Fagradalsfjall na Islândia') == ['Fagradalsfjall', 'Islândia']


def test_mes_da_data_nao_e_o_assunto():
    """Run 50353651567: 'August' virou o termo forte do eclipse e o acervo caiu de 53 para 5 vídeos."""
    assert A.alvo('Solar eclipse of August 21, 2017')['fortes'] == {'eclip'}


def test_instancia_errada_da_mesma_serie_fica_fora_do_acervo():
    """Run 50349820343 (Artemis I): o inventário trouxe Artemis II e o juiz recusou as duas frases (FONTE_DECLARA_OUTRA_COISA)."""
    al = A.alvo('Artemis I')
    assert A.relevancia(_arq('Artemis II Splashdown.webm'), al) == 0 and A.relevancia(_arq('Artemis 2 crew.jpg', 'image/jpeg'), al) == 0
    assert A.relevancia(_arq('Artemis I launch.webm'), al) > 0 and A.relevancia(_arq('Artemis 1 stacking.webm'), al) > 0
    al = A.alvo('Apollo 11')
    assert A.relevancia(_arq('Apollo 12 launch.ogv'), al) == 0 and A.relevancia(_arq('Apollo 11 launch.ogv'), al) > 0


def test_redacao_por_arquivo_so_ve_passagens_dele_ordena_pelo_artigo_e_abre_com_video():
    ps = [{'id': 'p1', 'texto': 'A erupção do Fagradalsfjall começou em março de 2021.', 'url': 'u', 'titulo': 'F', 'lang': 'pt'},
          {'id': 'p2', 'texto': 'Turistas caminharam até a lava do Fagradalsfjall.', 'url': 'u', 'titulo': 'F', 'lang': 'pt'},
          {'id': 'p3', 'texto': 'A lava encheu o vale de Geldingadalir.', 'url': 'u', 'titulo': 'F', 'lang': 'pt'}]
    i1, i2, i3 = _it(1, 'foto', 0), _it(2), _it(3)
    i1['titulo'], i2['titulo'], i3['titulo'] = 'Turistas caminharam Fagradalsfjall', 'Geldingadalir vale encheu', 'Unrelated ship'
    for x in (i1, i2, i3):
        x['descricao'] = ''
    resp = {'a1': {'texto': 'Turistas caminharam até a lava do Fagradalsfjall.', 'passagem': 'p2', 'sujeito': 'Fagradalsfjall', 'interesse': 2},
            'a2': {'texto': 'A lava encheu o vale de Geldingadalir.', 'passagem': 'p3', 'sujeito': 'Geldingadalir', 'interesse': 5},
            'a3': {'texto': '', 'passagem': 'p1', 'sujeito': 'navio', 'interesse': 1}}

    class P(_Pedir):
        def __call__(self, prompt, schema):
            if 'vereditos' in schema['properties']:
                return super().__call__(prompt, schema)
            self.prompts.append((prompt, schema))
            return resp['a' + prompt.split('ARQUIVO que estará na tela: a')[1].split(' ')[0]]
    red = A.Redator(P([]), max_chamadas=10)
    rot = A.escrever_por_item(red, {'assunto': 'Fagradalsfjall', 'assunto_en': 'Fagradalsfjall'}, ps, [i1, i2, i3])
    assert [f['acervo'] for f in rot['frases']] == ['a2', 'a1'] and rot['frases'][0]['central']
    assert any(x.get('acao') in ('ITEM_SEM_FATO', 'ITEM_SEM_PASSAGEM') and x['acervo'] == 'a3' for x in red.log)


def test_item_recusado_por_forma_tem_uma_segunda_chance_e_ponto_final_e_completado():
    """Run 50359455237: 23 de 25 frases caíram por falta de ponto final ou por copiar a linha do inventário."""
    ps = [{'id': 'p1', 'texto': 'A lava encheu o vale de Geldingadalir.', 'url': 'u', 'titulo': 'F', 'lang': 'pt'}]
    it = _it(1)
    it['titulo'] = 'Geldingadalir lava'
    respostas = [{'texto': 'a1 | VIDEO 12s | fonte: Geldingadalir lava | descrição da fonte: Lava flow', 'passagem': 'p1', 'sujeito': 'vale', 'interesse': 3},
                 {'texto': 'A lava encheu o vale de Geldingadalir', 'passagem': 'p1', 'sujeito': 'vale', 'interesse': 3}]

    class P(_Pedir):
        def __call__(self, prompt, schema):
            if 'vereditos' in schema['properties']:
                return super().__call__(prompt, schema)
            self.prompts.append((prompt, schema))
            return respostas.pop(0)
    red = A.Redator(P([]), max_chamadas=10)
    rot = A.escrever_por_item(red, {'assunto': 'Fagradalsfjall', 'assunto_en': 'Fagradalsfjall'}, ps, [it])
    assert [f['texto'] for f in rot['frases']] == ['A lava encheu o vale de Geldingadalir.']
    assert 'foi recusada' in red.pedir.prompts[1][0]


def test_inventario_do_cache_e_renumerado():
    aq = type('Aq', (), {'ativos': [], 'tentados': {}, 'adquirir': lambda *a: []})()
    inv = A.Inventario(aq, None, resolver=None, quadros=None, janelas=None, comercial=None, mudanca=None)
    assert [x['id'] for x in inv.montar([], 10, anteriores=[_it(3), _it(7)])] == ['a1', 'a2']


def test_rotas_universais_contam_no_portao_do_acervo():
    """Run 50363179517 (Apollo 11): o Commons tinha só 4 vídeos HD; NASA e Internet Archive entram no mesmo portão."""
    al = A.alvo('Apollo 11')
    arqs = [_arq(f'Apollo 11 photo {i}.jpg', 'image/jpeg') for i in range(30)] + [_arq(f'Apollo 11 film {i}.webm') for i in range(4)]
    outras = [{'titulo': f'Apollo 11 launch restored {i}', 'tipo': 'video', 'fonte': 'nasa_video'} for i in range(5)] + [{'titulo': 'Apollo 12 landing', 'tipo': 'video'}]
    assert not A.viabilidade(arqs, al, _ok)['viavel']
    v = A.viabilidade(arqs, al, _ok, [c for c in outras if A.relevancia(A.de_rota(c), al) > 0])
    assert v['videos'] == 9 and v['viavel']


def test_cada_passagem_sustenta_uma_frase_so():
    ps = [{'id': 'p1', 'texto': 'O Perseverance pousou na cratera Jezero e coleta amostras de rocha.', 'url': 'u', 'titulo': 'P', 'lang': 'pt'}]
    its = [_it(1), _it(2), _it(3)]
    for x in its:
        x['descricao'] = 'cratera Jezero amostras rocha'
    resp = {'a1': 'O Perseverance pousou na cratera Jezero.', 'a2': 'O Perseverance coleta amostras de rocha.', 'a3': 'O Perseverance pousou na cratera Jezero agora.'}

    class P(_Pedir):
        def __call__(self, prompt, schema):
            if 'vereditos' in schema['properties']:
                return super().__call__(prompt, schema)
            a = 'a' + prompt.split('ARQUIVO que estará na tela: a')[1].split(' ')[0]
            return {'texto': resp[a], 'passagem': 'p1', 'sujeito': 'Perseverance', 'interesse': 3}
    red = A.Redator(P([]), max_chamadas=20)
    rot = A.escrever_por_item(red, {'assunto': 'Perseverance', 'assunto_en': 'Perseverance'}, ps, its)
    assert [f['acervo'] for f in rot['frases']] == ['a1']


def test_dois_momentos_da_mesma_origem_seguem_o_tempo_da_origem():
    a, b, c = _it(1), _it(2), _it(3)
    b['sha256'] = a['sha256']
    a['inicio_s'], b['inicio_s'] = 20.0, 4.0
    por = {x['id']: x for x in (a, b, c)}
    fs = [{'acervo': 'a1'}, {'acervo': 'a3'}, {'acervo': 'a2'}]
    o = [f['acervo'] for f in A.em_ordem_da_origem(fs, por)]
    assert o.index('a2') < o.index('a1') and sorted(o) == ['a1', 'a2', 'a3']


def test_video_longo_rende_dois_momentos_distantes():
    class Aq:
        ativos = [{'chave': 'k', 'candidato': {'tipo': 'video', 'titulo': 'File:Webb launch.webm', 'aquisicao': {'sha256': 'f' * 64, 'duration_s': 40}, 'local_source': '/x.webm'}}]
        tentados = {}
        assunto_en = 'Webb'
        def somar(self, c, q): pass
        def adquirir(self, *a): pass
    class Rev:
        def cego(self, fr): return {'main_subject': 'rocket', 'visible_action': 'lifts off', 'readability': 'clear', 'medium': 'photo_or_video'}
    inv = A.Inventario(Aq(), Rev(), resolver=lambda t, x: [{'pagina': 'k', 'tipo': 'video'}], quadros=lambda *a: [b'1', b'2'], janelas=lambda c, maximo: [10.0, 12.0, 30.0],
                       comercial=lambda c: True, mudanca=lambda f: .2, log=lambda *a: None).montar([_arq('Webb launch.webm')], 100)
    assert [(x['inicio_s'], x['janela']) for x in inv] == [(10.0, 0), (30.0, 1)]


def test_passagem_usada_nao_volta_para_o_proximo_arquivo():
    ps = [{'id': f'p{i}', 'texto': t, 'url': 'u', 'titulo': 'P', 'lang': 'pt'} for i, t in enumerate(['O rover decolou em 30 de julho de 2020.', 'O rover pousou na cratera Jezero.'], 1)]
    vistos = []

    class P(_Pedir):
        def __call__(self, prompt, schema):
            if 'vereditos' in schema['properties']:
                return super().__call__(prompt, schema)
            vistos.append(schema['properties']['passagem']['enum'])
            return {'texto': 'O rover decolou em 30 de julho de 2020.' if len(vistos) == 1 else 'O rover pousou na cratera Jezero hoje.', 'passagem': schema['properties']['passagem']['enum'][0], 'sujeito': 'rover', 'interesse': 3}
    its = [_it(1), _it(2)]
    for x in its:
        x['descricao'] = 'decolou julho pousou cratera Jezero'
    A.escrever_por_item(A.Redator(P([]), max_chamadas=20), {'assunto': 'Rover', 'assunto_en': 'Rover'}, ps, its)
    assert vistos[0] == ['p1', 'p2'] and vistos[1] == ['p2']


def test_homonimo_sai_antes_da_redacao_e_duvida_fica():
    a, b, c = _it(1), _it(2), _it(3)
    a['titulo'], b['titulo'], c['titulo'] = 'Hoover Dam Nevada', 'Alabama Rally Against Injustice protest in Hoover', 'Black Canyon concrete'
    resp = {'Hoover Dam Nevada': 'yes', 'Alabama Rally Against Injustice protest in Hoover': 'no', 'Black Canyon concrete': 'unsure'}
    cache, n = {}, []
    def perguntar(im, t, s):
        n.append(1)
        return {'file_is_about': 'x', 'same_subject': resp[t.split('FILE title: ')[1].split(chr(10))[0]]}
    ok, fora = A.mesma_entidade(perguntar, [a, b, c], 'Hoover Dam', 'Hoover Dam is a concrete dam in the Black Canyon', cache)
    assert [x['id'] for x in ok] == ['a1', 'a3'] and [x['id'] for x in fora] == ['a2']
    A.mesma_entidade(perguntar, [a, b, c], 'Hoover Dam', 'x', cache)
    assert len(n) == 3                                   # cache: não pergunta de novo


def test_passagem_sem_termo_da_fonte_do_arquivo_nao_entra():
    it = _it(1)
    it['titulo'], it['descricao'] = 'Perseverance Landing Skycrane', ''
    ps = [{'id': 'p1', 'texto': 'NASA chose the name Perseverance in a student contest.'}, {'id': 'p2', 'texto': 'A skycrane lowered Perseverance to the surface.'}]
    assert [p['id'] for p in A.passagens_do_item(it, ps, assunto={'perse'})] == ['p2']


def test_contexto_verdadeiro_so_cobre_frase_que_nao_e_central_nem_abertura():
    rot = {'frases': [{'central': True}, {'central': False}, {'central': True}, {'central': False}, {'central': False}]}
    j = {0: {'classe': 'direta'}, 1: {'classe': 'contexto', 'motivo': 'SO_CONTEXTO_VERDADEIRO'}, 2: {'classe': 'contexto', 'motivo': 'SO_CONTEXTO_VERDADEIRO'},
         3: {'classe': 'contexto', 'motivo': 'ACAO_NAO_VISIVEL'}, 4: {'classe': 'recusa', 'motivo': 'FONTE_DECLARA_OUTRA_COISA'}}
    assert A.sequencia(rot, j) == [0, 1]


def test_titulo_sem_termo_util_usa_o_que_se_ve():
    it = _it(1)
    it['titulo'], it['descricao'] = 'Verano 2005 Hoover Dam 269', ''
    it['cego'] = {**it['cego'], 'main_subject': 'concrete dam wall', 'visible_action': 'water below'}
    ps = [{'id': 'p1', 'texto': 'Hoover Dam was dedicated in 1935.'}, {'id': 'p2', 'texto': 'The concrete of Hoover Dam is still curing.'}]
    assert [p['id'] for p in A.passagens_do_item(it, ps, assunto={'hoove', 'dam'})] == ['p2']


def test_janela_do_inventario_e_a_que_a_revisao_canonica_admite(monkeypatch):
    """Run 50398314944: todas as janelas de vídeo caíram na revisão canônica (SEM_JANELA_ADMISSIVEL)."""
    from scripts import e444_documentario as D
    from src.v4.formatos import amostragem_documental as AD, fila_evidencia_e415 as FE
    monkeypatch.setattr(AD, 'varrer', lambda *a, **k: {'planos': [(0, 5.0), (5.0, 30.0)], 'pares': [], 'modo': 'continuo', 'maior_lacuna_s': .2, 'fps': 4})
    monkeypatch.setattr(FE, 'janelas', lambda c, maximo: [3.0, 12.0])            # 3,0 cruza o corte em 5,0
    js = D.janelas_admissiveis({'aquisicao': {'duration_s': 30.0}, 'local_source': '/x.mp4'})
    assert 3.0 not in js and js[0] == 12.0 and all(5.0 <= t and t + 3.8 <= 30.0 for t in js)
