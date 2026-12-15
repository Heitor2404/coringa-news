"""E411: comando -> plano, sem rede, sem chave e com mídia sintética."""
import json
import subprocess

import numpy as np
import pytest
from PIL import Image

from src.v4 import descoberta_universal_e407 as U
from src.v4.autonomia_e411 import aquisicao as AQ, capacidade as CP, editorial as ED, motor as M, pesquisa as PQ

FATOS = [
    ('A quartz comet crossed the valley in 1911 and burned for nine nights.', 'Um cometa de quartzo cruzou o vale em 1911 e queimou por nove noites.', 'gancho'),
    ('The Zubrian valley lies between two cold mountain ranges of the north.', 'O vale Zubrian fica entre duas cordilheiras geladas do norte distante dali.', 'contexto'),
    ('Local farmers thought that the light came from a distant forest fire.', 'Os agricultores da região pensaram que a luz vinha de um incêndio florestal.', 'quebra'),
    ('Researchers asked why the ground stayed warm during the whole winter.', 'Pesquisadores perguntaram por que o chão permaneceu quente durante todo o inverno.', 'investigacao'),
    ('The impact melted the sand because the rock was rich in heavy iron.', 'O impacto derreteu a areia porque a rocha era rica em ferro pesado.', 'mecanismo'),
    ('Melted sand became green glass that covers 40 square kilometres today.', 'A areia derretida virou vidro verde e hoje cobre 40 quilômetros quadrados.', 'consequencia'),
    ('Workers opened a museum near the crater in 1954 to protect the glass.', 'Trabalhadores abriram um museu perto da cratera em 1954 para proteger o vidro.', 'contexto'),
    ('In 1987 a drill found a second crater hidden below the valley river.', 'Em 1987 uma perfuração encontrou uma segunda cratera escondida sob o rio do vale.', 'revelacao'),
    ('The second crater is older and formed before any village existed there.', 'A segunda cratera é mais antiga e surgiu antes de qualquer aldeia existir ali.', 'revelacao'),
    ('Every year students collect tiny glass drops along the dry river bank.', 'Todos os anos estudantes recolhem pequenas gotas de vidro na margem seca do rio.', 'contexto'),
    ('The river changed its course after the great flood that came in 1962.', 'O rio mudou de curso depois da grande enchente que chegou em 1962.', 'consequencia'),
    ('Satellites still follow the warm scar of the comet across the valley.', 'Satélites ainda acompanham a cicatriz quente do cometa ao longo do vale inteiro.', 'contexto'),
    ('Scientists keep one quartz block inside a sealed room of the museum.', 'Cientistas guardam um bloco de quartzo dentro de uma sala fechada do museu.', 'contexto'),
    ('The old road to the crater was rebuilt by volunteers of the village.', 'A antiga estrada até a cratera foi reconstruída por voluntários da aldeia vizinha.', 'contexto'),
    ('Nobody has seen another quartz comet over the valley since that night.', 'Ninguém viu outro cometa de quartzo sobre o vale desde aquela noite distante.', 'fecho'),
    ('Visitors walk on a raised path so that the fragile glass stays intact.', 'Visitantes caminham por uma passarela elevada para que o vidro frágil fique intacto.', 'contexto'),
]
PALAVRA = ['comet', 'mountain', 'farmer', 'ground', 'impact', 'glass', 'museum', 'drill', 'crater', 'student', 'flood', 'satellite', 'scientist', 'road', 'night', 'path']


class Wiki:
    def buscar(self, lang, q, n=4):
        return ['Quartz comet'] if lang == 'en' else []

    def artigo(self, lang, t):
        return {'lang': 'en', 'titulo': 'Quartz comet', 'url': 'https://en.wikipedia.org/wiki/Quartz_comet',
                'texto': '\n'.join(a for a, _, _ in FATOS) + '\n== References ==\nNothing to read here at all, please ignore this whole line.',
                'outro_idioma': None, 'desambiguacao': False, 'lonlat': None} if lang == 'en' else None

    def coordenada(self, t):
        return None


def modelo(prompt, leve):
    if prompt.startswith('Confira'):
        linhas = json.loads(prompt[prompt.index('\n[') + 1:])
        return {'vereditos': [{'i': x['i'], 'veredito': 'SUSTENTA'} for x in linhas]}
    if 'FRASES SEM IMAGEM' in prompt or 'ARQUIVOS NÃO USADOS' in prompt:
        return {'frases': []}
    return {'titulo': 'O cometa', 'pergunta': 'O que caiu no vale?', 'promessa': 'x', 'frases': [
        {'texto': pt, 'papel': p, 'central': k in (0, 4, 7), 'reserva': k in (13, 15), 'passagens': [f'p{k + 1}'], 'sujeito': 'Cometa', 'mostrar_en': f'a {PALAVRA[k]} in the valley',
         'consultas_en': [f'quartz comet {PALAVRA[k]}', f'{PALAVRA[k]} valley'], 'alternativas_en': [f'old {PALAVRA[k]} quartz'], 'evidencia': 'estatica', 'rota_nativa': 'nenhuma', 'lugar_en': None}
        for k, (_, pt, p) in enumerate(FATOS)]}


@pytest.fixture(scope='module')
def midia(tmp_path_factory):
    d = tmp_path_factory.mktemp('m')
    rng = np.random.default_rng(7)
    fotos = []
    for k in range(60):
        Image.fromarray(rng.integers(0, 255, (8, 6, 3), np.uint8)).resize((1080, 1440), 3).save(d / f'{k}.jpg')
        fotos.append(d / f'{k}.jpg')
    v = d / 'v.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'mandelbrot=s=1080x1920:r=10', '-t', '9', '-pix_fmt', 'yuv420p', str(v)], check=True)
    return fotos, v


def aquisidor(midia, falhar=()):
    fotos, v = midia
    conta = {'n': 0, 'baixados': []}

    def rotas(tipo):
        def fn(q):
            w = next((x for x in PALAVRA if x in q.replace('quartz comet ', '')), None)
            if not w or (tipo == 'video' and w != 'comet'):
                return []
            return [{'w': w, 'k': k} for k in range(1 if tipo == 'video' else 3)]
        return [('acervo_a', fn)]

    def canon(raw, fonte, tipo):
        i = f"{raw['w']}-{tipo}-{raw['k']}"
        return {'fonte': fonte, 'tipo': tipo, 'titulo': f"quartz comet {raw['w']} valley old", 'descricao': '', 'url': 'https://x.example/' + i, 'pagina': 'https://x.example/' + i,
                'licenca': 'CC BY 4.0', 'credito': 'Autor', 'largura_declarada': 1080, 'altura_declarada': 1440}

    def sample(c, out, t, need):
        conta['baixados'].append(c['pagina'])
        if any(x in c['pagina'] for x in falhar):
            raise ValueError('HTTP 404')
        if c['tipo'] == 'video':
            return {'sha256': 'v' * 64, 'bytes': 10}, v
        conta['n'] += 1
        return {'sha256': f"{conta['n']:064d}", 'bytes': 10}, fotos[conta['n'] - 1]
    return conta, lambda raiz, en, visao: AQ.Aquisidor(raiz, en, visao=None, rotas=rotas, canonico=canon, sample=sample, transporte=lambda: None, paralelos=1)


def motor(tmp, midia, falhar=(), pedir=modelo):
    conta, fab = aquisidor(midia, falhar)
    return conta, M.Motor(tmp, wiki=Wiki(), descobrir=lambda a, p: ([], {}), pedir=pedir, visao=False, paginas=object(), aquisidor=fab)


@pytest.mark.parametrize('c,e', [('Quero um vídeo sobre o Holocausto', 'Holocausto'), ('faça um documentário curto sobre a Muralha da China.', 'Muralha da China'),
                                 ('Por que o céu é azul?', 'Por que o céu é azul?'), ('Ilha de Páscoa', 'Ilha de Páscoa')])
def test_comando(c, e):
    assert PQ.interpretar(c) == e


def test_comando_vazio():
    with pytest.raises(ValueError):
        PQ.interpretar('quero um vídeo sobre o ')


def test_um_comando_vira_plano_de_60s(tmp_path, midia):
    conta, m = motor(tmp_path, midia)
    r = m.produzir('Quero um vídeo sobre o quartz comet')
    assert r['estado'] == 'PLANO_EXECUTAVEL', r['bloqueios']
    p = json.loads((tmp_path / 'plano-compositor.json').read_text())
    assert p['duracao_s'] >= 60 and p['publicar'] is False and p['cenas'][0]['planos'][0]['tipo'] == 'video'
    # contínuo, sem repetir trecho e sem passar da capacidade do trecho
    q, vistos = 0, set()
    for c in p['cenas']:
        assert c['de_q'] == q
        for s in c['planos']:
            assert s['de_q'] == q and 0 < s['ate_q'] - s['de_q'] <= s['capacidade_s'] * 30 + 1e-6
            k = (s['sha256'], s['inicio_na_fonte_s'])
            assert k not in vistos
            vistos.add(k)
            q = s['ate_q']
        assert c['ate_q'] == q
    assert len(conta['baixados']) == len(set(conta['baixados']))  # nunca baixa duas vezes
    assert r['minimo_60s'] == {'atingido': True, 'falta_so_margem': False}
    assert r['brief_canonico']['valido'] and r['credito_cobertura_canonica'] is False
    b = json.loads((tmp_path / 'brief.json').read_text())
    assert all(f['curadoria_documental']['estado'] == 'AUTOMATICA_PENDENTE_REVISAO' for f in b['caso']['fatos'])


def test_falha_de_uma_fonte_usa_outro_original(tmp_path, midia):
    _, m = motor(tmp_path, midia, falhar=('glass-foto-0', 'museum-foto-0'))
    r = m.produzir('quartz comet')
    assert r['estado'] == 'PLANO_EXECUTAVEL' and r['aquisicao']['downloads_falhos'] >= 1


def test_esgotamento_para_com_causa_e_sem_laco(tmp_path, midia):
    _, m = motor(tmp_path, midia, falhar=('foto', 'video'))
    r = m.produzir('quartz comet')
    assert r['estado'] == 'BLOQUEADO' and r['bloqueios'] and r['plano']['duracao_s'] == 0
    assert {b['causa'] for b in r['bloqueios']} <= set(CP.CAUSAS)
    assert any(b['causa'] == 'FALHA_DE_AQUISICAO' for b in r['bloqueios'])
    assert len(r['historico']) <= 9 and r['minimo_60s']['atingido'] is False


def test_sem_modelo_nao_inventa(tmp_path, midia):
    def fora(*a):
        raise RuntimeError('cota')
    _, m = motor(tmp_path, midia, pedir=fora)
    r = m.produzir('quartz comet')
    assert r['estado'] == 'BLOQUEADO' and r['bloqueios'][0]['causa'] == 'INSUFICIENCIA_NARRATIVA'


def test_numero_e_nome_fora_da_passagem_sao_recusados():
    pas = {'p1': {'texto': 'In 1942 about 1.1 million people were sent to Auschwitz.'}}
    base = {'passagens': ['p1'], 'consultas_en': ['auschwitz camp'], 'mostrar_en': 'camp gate in winter'}
    corpus = {'ausc', 'peop'}
    assert not ED.conferir_frase({**base, 'texto': 'Em 1942, cerca de 1,1 milhão de pessoas foram enviadas a Auschwitz.'}, pas, corpus)
    assert any('NUMERO' in x for x in ED.conferir_frase({**base, 'texto': 'Em 1943, cerca de 2 milhões de pessoas foram enviadas a Auschwitz.'}, pas, corpus))
    assert any('NOME' in x for x in ED.conferir_frase({**base, 'texto': 'Em 1942, muitas pessoas foram enviadas a Treblinka pelo regime.'}, pas, corpus))


def test_conferencia_so_rebaixa():
    r = ED.Redator(lambda p, leve: {'vereditos': [{'i': 0, 'veredito': 'PARCIAL', 'motivo': 'causa não dita'}]})
    pas = {'p1': {'texto': 'The comet crossed the valley at night.'}}
    ok, ruins = r._validar([{'texto': 'O cometa destruiu o vale durante aquela noite.', 'passagens': ['p1'], 'consultas_en': ['comet valley'], 'mostrar_en': 'comet over valley'}], pas, {'come'})
    assert not ok and 'PARCIAL' in ruins[0]['motivos'][0]


def test_substituta_central_preserva_fato():
    res = {'assunto': 'x', 'assunto_en': 'x'}
    ps = [{'id': 'p1', 'texto': 'The comet crossed the valley.', 'titulo': 'c', 'url': 'u'}, {'id': 'p2', 'texto': 'The museum opened later.', 'titulo': 'c', 'url': 'u'}]
    f = {'texto': 'O cometa cruzou o vale naquela noite.', 'papel': 'mecanismo', 'central': True, 'reserva': False, 'passagens': ['p1']}
    troca = {'i': 1, 'texto': 'O museu abriu as portas muito depois.', 'passagens': ['p2'], 'mostrar_en': 'museum door open', 'consultas_en': ['museum door']}
    r = ED.Redator(lambda p, leve: {'frases': [troca]} if 'SEM IMAGEM' in p else {'vereditos': [{'i': 0, 'veredito': 'SUSTENTA'}]})
    assert r.substituir(res, ps, {'frases': [{**f, 'texto': 'Abertura diferente do cometa.'}, f]}, [1], []) == {}


def test_direitos_separados_da_descoberta():
    def L(page, kind, media=None, lic=None):
        return U.lead(page, kind, 'Topic', media=media, provider='public_page', license_hint=lic)
    by = 'https://creativecommons.org/licenses/by/4.0/'
    assert AQ.rotear(L('https://museum.example.org/a', 'image', 'https://media.example.org/a.jpg', by)) == ('web_licenciada', 'CC BY 4.0')
    assert AQ.rotear(L('https://museum.example.org/a', 'image', 'https://cdn.other.com/a.jpg', by))[0] == 'REFERENCIA_SOMENTE'
    assert AQ.rotear(L('https://museum.example.org/a', 'image', 'https://media.example.org/a.jpg', 'https://creativecommons.org/licenses/by-nc/4.0/'))[0] == 'REFERENCIA_SOMENTE'
    assert AQ.rotear(L('https://news.example.com/a', 'video', 'https://news.example.com/a.mp4'))[1] == 'DIREITOS_NAO_DECLARADOS'
    assert AQ.rotear(L('https://svs.gsfc.nasa.gov/30165', 'web')) == ('nasa_svs', 'https://svs.gsfc.nasa.gov/30165/')
    assert AQ.rotear(L('https://commons.wikimedia.org/wiki/File:A_b.webm', 'video')) == ('commons_video', 'File:A b.webm')


def test_janelas_distintas_do_mesmo_original():
    js = AQ.janelas_de({'tipo': 'video', 'duracao_s': 60., 'n_cortes': 0, 'janelas_continuas': [{'inicio_s': 0., 'fim_s': 60., 'movimento': 3.}]})
    ini = sorted(j['inicio_s'] for j in js)
    assert len(js) >= 4 and all(b - a >= AQ.PLANO_S for a, b in zip(ini, ini[1:]))


def test_fonte_que_falha_e_suspensa_e_busca_equivalente_nao_repete(tmp_path):
    n = {'x': 0}

    def ruim(q):
        n['x'] += 1
        raise OSError('fora')
    a = AQ.Aquisidor(tmp_path, 'topic', rotas=lambda t: [('ruim', ruim)])
    for k in range(9):
        a.buscar([f'topic tema{k}'], ('foto',))
    assert n['x'] == 4 and 'ruim' in a.suspensas
    b = AQ.Aquisidor(tmp_path, 'topic', rotas=lambda t: [('ok', lambda q: [])])
    b.buscar(['big topic'], ('foto',))
    b.buscar(['topic big'], ('foto',))
    assert b.cont['consultas'] == 1 and b.cont['consultas_evitadas'] == 1


def test_provedor_pago_e_recusado(monkeypatch):
    from src import caixa
    monkeypatch.setattr(caixa, 'faturamento', lambda p: 'pago')
    with pytest.raises(RuntimeError, match='NAO-GRATUITO'):
        M.texto_gratuito('x', True)


def _aq(tmp_path, itens, en='The Holocaust'):
    a = AQ.Aquisidor(tmp_path, en)
    for k, (t, d) in enumerate(itens):
        a.somar({'fonte': 'commons', 'tipo': 'foto', 'titulo': t, 'descricao': d, 'pagina': f'p{k}', 'url': 'u', 'largura_declarada': 2000, 'altura_declarada': 2000}, 'q')
    return a


def test_regressoes_da_primeira_execucao_real(tmp_path):
    """Run 49550875519: homônimo, série repetida, título alheio e mídia que deforma o tema."""
    a = _aq(tmp_path, [('Holocaust Denial Books', 'holocaust books'), ('Auschwitz Main Camp 305899', 'holocaust auschwitz camp'), ('Auschwitz Main Camp 305899 (cropped)', 'holocaust auschwitz camp'),
                       ('House flag George Thompson', 'holocaust auschwitz camp gate words everywhere')])
    q = ['holocaust auschwitz camp']
    assert 'p0' not in a.fila(q, False) and 'p0' in a.fila(['holocaust denial books'], False)
    assert a.pool['p1']['familia'] == a.pool['p2']['familia'] != a.pool['p3']['familia']
    assert a.fila(q, False)[-1] == 'p3' and not a.no_titulo(a.pool['p3'], q)
    f = {'consultas_en': q, 'alternativas_en': [], 'mostrar_en': 'camp gate', 'central': True}
    at = {'termos': a.pool['p3']['termos'], 'pista': a.pool['p3'], 'candidato': a.pool['p3']['c']}
    assert CP.avaliar(a, at, {'movimento': False}, f)[0] is None
    assert CP.avaliar(a, at, {'movimento': False}, {**f, 'central': False})[0] is None
    # com o assunto no próprio título, casar só com o tema vale como contexto
    k = {'titulo': {'holoc'}, 'termos': {'holocaust', 'monument', 'night'}, 'familia': 'x'}
    b = {'termos': k['termos'], 'pista': k, 'candidato': at['candidato']}
    g = {**f, 'consultas_en': ['holocaust monument'], 'central': False}
    assert CP.avaliar(a, b, {'movimento': False}, g)[0] == 'COMPATIVEL'
    assert CP.avaliar(a, {**b, 'termos': {'holocaust'}}, {'movimento': False}, {**g, 'consultas_en': ['holocaust']})[0] == 'CONTEXTO'


def test_arquivo_com_licenca_restrita_nao_gasta_download(tmp_path):
    a = AQ.Aquisidor(tmp_path, 'coral')
    for k, lic in enumerate(('http://creativecommons.org/licenses/by-nc-nd/4.0/', 'http://creativecommons.org/licenses/publicdomain/', 'https://creativecommons.org/licenses/by/3.0/')):
        a.somar({'fonte': 'archive_video', 'tipo': 'video', 'titulo': 'coral reef film', 'descricao': '', 'pagina': f'a{k}', 'url': 'u', 'licenca_url': lic}, 'q')
    assert sorted(a.fila(['coral reef'], True)) == ['a1', 'a2']


def test_recibo_archive_aceita_dominio_publico_e_recusa_nc():
    from scripts import qa_pesquisa_documental_e246 as Q

    class T:
        lic = None

        def get(self, *a):
            return json.dumps({'dir': '/1/items/x', 'server': 'dn720004.ca.archive.org', 'metadata': {'identifier': 'x', 'licenseurl': self.lic, 'creator': 'NARA'},
                               'files': [{'name': 'x.mp4', 'md5': 'a' * 32, 'size': '10'}]}).encode()
    t = T()
    t.lic = 'http://creativecommons.org/licenses/publicdomain/'
    c = {'source_id': 'x'}
    assert Q.archive_receipt(c, t)[0] and c['licenca'] == 'Public Domain'
    t.lic = 'http://creativecommons.org/licenses/by-nc/3.0/'
    with pytest.raises(ValueError, match='LICENCA'):
        Q.archive_receipt({'source_id': 'x'}, t)


def test_central_cortada_por_antecedente_volta_ao_diagnostico():
    fs = [{'texto': 'a b c d e.', 'central': c, 'reserva': False, 'consultas_en': [], 'alternativas_en': []} for c in (True, False, True)]

    class A:
        pool, tentados = {}, {}
    d = CP.diagnosticar(A(), fs, {'escolha': {0: [], 2: []}, 'nativos': {}, 'opcoes': {}}, {'sequencia': [0], 'deps': {2: [1]}}, None)
    assert any(x.get('acao') == 'COBRIR_ANTECEDENTE' and x['frase'] == 1 for x in d)


def test_homonimo_nao_vira_fonte():
    """Run 49550875519: 'Firefly' trouxe Adobe Firefly e Firefly Learning como documentos."""
    bicho = {'texto': 'Firefly beetles produce light to attract mates. Female beetles flash at night and larvae hunt snails in forests. ' * 3}
    v = PQ.vocabulario([bicho])
    assert PQ.mesmo_assunto('Researchers count firefly beetles whose flash and light attract mates at night in forests.', v)
    assert not PQ.mesmo_assunto('Adobe Firefly is a generative model for Photoshop and Illustrator, announced at the MAX conference.', v)


def test_recibo_archive_chega_ao_compositor_com_a_mesma_licenca():
    from src.v4.formatos import filme_editorial as F
    url = 'https://dn720004.ca.archive.org/1/items/x/x.mp4'
    a = {'license': 'Public domain', 'page': 'https://archive.org/details/x', 'credit': 'NARA', 'expected_sha256': 'b' * 64, 'rights_status': 'REVIEW_PENDING',
         'documentary_receipt': {'provedor': 'archive_video', 'sha256_origem': 'b' * 64, 'url_adquirida': url, 'bytes': 10, 'publicar': False, 'direitos_aprovados': False,
                                 'recibo': {'identifier': 'x', 'metadata_sha256': 'c' * 64, 'licenca_url': 'https://creativecommons.org/licenses/publicdomain', 'direitos': 'PENDENTE_AUDITORIA_INDIVIDUAL',
                                            'variantes': [{'url': url, 'size': 10, 'md5': 'a' * 32}]}}}
    assert F.recibo_documental_valido(a)
    a['documentary_receipt']['recibo']['licenca_url'] = 'https://creativecommons.org/licenses/by-nc/4.0'
    assert not F.recibo_documental_valido(a)


def test_servico_ocupado_repete_e_nao_vira_zero(tmp_path):
    n = {'x': 0}

    def ocupado(q):
        n['x'] += 1
        if n['x'] < 3:
            raise ValueError('MEDIAWIKI_API:cirrussearch-too-busy-error')
        return []
    a = AQ.Aquisidor(tmp_path, 'topic', rotas=lambda t: [('commons', ocupado)])
    a.espera_s = 0
    a.buscar(['topic film'], ('foto',))
    assert n['x'] == 3 and a.cont['consultas_falhas'] == 0


@pytest.mark.parametrize('a,n', [('Como funciona o marca-passo', 'marca-passo'), ('Por que os vaga-lumes brilham?', 'vaga-lumes'), ('A história da penicilina', 'penicilina'), ('Holocausto', 'Holocausto')])
def test_angulo_do_pedido_nao_atrapalha_a_busca(a, n):
    """Run 49561009086: pedido em forma de explicação não achava documento."""
    assert n in PQ.nucleos(a) and PQ.nucleos(a)[0] == a


def test_titulo_exato_vence_semelhante():
    """Run 49561009086: 'Aurora boreal' virou um vídeo sobre a Catedral da Aurora Boreal."""
    class W:
        def buscar(self, lang, q, n=4):
            return ['Catedral da Aurora Boreal', 'Aurora polar']

        def artigo(self, lang, t):
            r = {'Aurora boreal': 'Aurora polar', 'Aurora': 'Aurora'}.get(t, t)  # redirecionamento
            return {'lang': lang, 'titulo': r, 'url': 'https://x/' + r, 'texto': 'Aurora luz solar atmosfera. ' * 30, 'outro_idioma': 'Aurora' if lang == 'pt' else None, 'desambiguacao': False, 'lonlat': None}
    r = PQ.resolver('Aurora boreal', W())
    assert r['principais'][0]['titulo'] == 'Aurora polar' and r['assunto_en'] == 'Aurora'


def test_nome_traduzido_depende_da_conferencia():
    pas = {'p1': {'texto': 'Fireflies blink every June in Tennessee, United States.'}}
    f = {'texto': 'Os vaga-lumes piscam todo mês de junho nos Estados Unidos.', 'passagens': ['p1'], 'consultas_en': ['firefly tennessee'], 'mostrar_en': 'fireflies in a forest'}
    sim = ED.Redator(lambda p, leve: {'vereditos': [{'i': 0, 'veredito': 'SUSTENTA'}]})._validar([f], pas, {'tenn'})[0]
    assert len(sim) == 1 and 'nomes_a_conferir' not in sim[0]
    assert ED.Redator(lambda p, leve: {'vereditos': []})._validar([f], pas, {'tenn'})[0] == []


def test_ampliacao_entra_antes_do_fecho_e_nao_repete():
    ps = [{'id': 'p1', 'texto': 'The museum keeps green glass near the crater.', 'titulo': 'c', 'url': 'u'}]
    base = {'passagens': ['p1'], 'mostrar_en': 'museum glass case', 'consultas_en': ['museum glass'], 'papel': 'contexto'}
    novas = [{**base, 'texto': 'O museu guarda vidro verde perto da cratera.'}, {**base, 'texto': 'Frase que já existe no roteiro atual.'}]
    r = ED.Redator(lambda p, leve: {'frases': novas} if 'NÃO USADOS' in p else {'vereditos': [{'i': 0, 'veredito': 'SUSTENTA'}]})
    rot = {'frases': [{'texto': 'Frase que já existe no roteiro atual.'}, {'texto': 'Fecho do filme.'}]}
    assert r.ampliar({'assunto': 'x'}, ps, rot, ['FOTO: museum glass', 'FOTO: b']) == 1
    assert [f['texto'] for f in rot['frases']][1:] == ['O museu guarda vidro verde perto da cratera.', 'Fecho do filme.']


def test_nome_proprio_diferente_do_pedido():
    """Run 49569085479: 'trem-bala japonês' não chegava a Shinkansen."""
    class W:
        def buscar(self, lang, q, n=4):
            return ['Shinkansen', 'Sushi'] if lang == 'pt' else []

        def artigo(self, lang, t):
            if t not in ('Shinkansen', 'Sushi'):
                return None
            txt = 'Shinkansen é a rede de trem de alta velocidade, o trem-bala japonês. ' if t == 'Shinkansen' else 'Sushi é um prato de arroz. '
            return {'lang': 'pt', 'titulo': t, 'url': 'https://x/' + t, 'texto': txt * 20, 'outro_idioma': None, 'desambiguacao': False, 'lonlat': None}
    assert PQ.resolver('Trem-bala japonês', W())['principais'][0]['titulo'] == 'Shinkansen'

    class S(W):
        def buscar(self, lang, q, n=4):
            return ['Sushi']
    with pytest.raises(ValueError):
        PQ.resolver('Trem-bala japonês', S())


def test_obra_com_o_nome_do_assunto_nao_e_o_assunto():
    """Run 49577902503: 'trem-bala japonês' virou o filme 'Bullet Train'."""
    f = {'titulo': 'Bullet Train (filme)', 'texto': 'Bullet Train é um filme de comédia de ação estadunidense de 2022.'}
    assert PQ.obra_homonima(f, 'Trem-bala japonês') and not PQ.obra_homonima(f, 'o filme Trem-Bala')
    assert PQ.obra_homonima({'titulo': 'Firefly', 'texto': 'Firefly is an American space Western drama television series.'}, 'Vaga-lumes')
    for t in ('Shinkansen é uma rede ferroviária de alta velocidade do Japão.', 'A Peste Negra foi uma pandemia que devastou a Europa. Um filme de 1992 trata do tema.', 'Cleópatra foi a última governante do Egito.'):
        assert not PQ.obra_homonima({'titulo': 'X', 'texto': t}, 'x'), t


def test_texto_literal_nunca_vira_plano_nem_gasta_download(tmp_path, midia, monkeypatch):
    """Run 49577902503: sem cota, frases literais com imagens de foguete saíram como executáveis."""
    ps = {'titulo': 'x', 'pergunta': '', 'promessa': '', 'origem': 'EXTRATIVO_SEM_MODELO', 'frases': modelo('', False)['frases']}
    monkeypatch.setattr(ED.Redator, 'escrever', lambda self, *a, **k: ps)
    conta, m = motor(tmp_path, midia)
    r = m.produzir('quartz comet')
    assert r['estado'] == 'BLOQUEADO' and r['bloqueios'][0]['acao'] == 'REPETIR_QUANDO_A_COTA_GRATUITA_VOLTAR' and conta['baixados'] == []


def test_documento_que_cobre_o_pedido_inteiro_vence():
    """Run 49587246014: 'lua de Saturno Titã' foi para 'Anéis de Saturno'; 'por que o céu é azul' para o município Céu Azul."""
    base = {'Anéis de Saturno': 'Os anéis de Saturno são um sistema de anéis e uma lua os pastoreia.', 'Titã (satélite)': 'Titã é a maior lua de Saturno e tem atmosfera densa.',
            'Céu Azul': 'Céu Azul é um município brasileiro do Paraná.', 'Dispersão de Rayleigh': 'Dispersão de Rayleigh explica por que o céu parece azul durante o dia.'}

    class W:
        def buscar(self, lang, q, n=4):
            if lang == 'en':
                return []
            return ['Anéis de Saturno', 'Titã (satélite)'] if 'Saturno' in q else ['Céu Azul', 'Dispersão de Rayleigh']

        def artigo(self, lang, t):
            return {'lang': lang, 'titulo': t, 'url': 'https://x/' + t, 'texto': base[t], 'outro_idioma': None, 'desambiguacao': False, 'lonlat': None} if t in base and lang == 'pt' else None
    assert PQ.resolver('Lua de Saturno Titã', W())['principais'][0]['titulo'] == 'Titã (satélite)'
    assert PQ.resolver('Por que o céu é azul?', W())['principais'][0]['titulo'] == 'Dispersão de Rayleigh'


def test_angulo_reconhecido_depois_de_interpretar():
    """Run 49589107282: interpretar() tira o 'A' e 'História da Coca-Cola' caía em 'Coca-Cola Brasil'."""
    assert PQ.nucleos(PQ.interpretar('A história da Coca-Cola'))[1] == 'Coca-Cola'
    assert PQ.nucleos(PQ.interpretar('Quero um vídeo sobre o mistério da Ilha de Páscoa'))[1] == 'Ilha de Páscoa'
