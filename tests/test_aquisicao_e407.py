"""E407: preview pre-triage before downloads, platform stock as a true-context
route with its own receipt, effective-yield priority and acquisition-only
requests. Offline: no network, no vision provider."""
import io
import json

import pytest
from PIL import Image

from src.v4 import fontes_stock_e407 as FS, pretriagem_e407 as PT
from src.v4.diretor_editorial_e405 import Rendimento


def _jpeg(cor):
    b = io.BytesIO(); Image.new('RGB', (320, 180), cor).save(b, format='JPEG'); return b.getvalue()


def test_previa_e_derivada_somente_do_arquivo_do_proprio_provedor():
    v = PT.previa({'fonte': 'commons_video', 'url': 'https://upload.wikimedia.org/wikipedia/commons/transcoded/8/83/Foz_do_rio.webm/Foz_do_rio.webm.720p.vp9.webm'})
    assert v == 'https://upload.wikimedia.org/wikipedia/commons/thumb/8/83/Foz_do_rio.webm/320px--Foz_do_rio.webm.jpg'
    assert PT.previa({'fonte': 'commons', 'url': 'https://upload.wikimedia.org/wikipedia/commons/a/ab/Estuario.jpg'}).endswith('/thumb/a/ab/Estuario.jpg/320px-Estuario.jpg')
    assert PT.previa({'fonte': 'commons', 'url': 'https://example.org/wikipedia/commons/a/ab/X.jpg'}) is None
    assert PT.previa({'fonte': 'archive_video', 'source_id': 'x'}) is None
    assert PT.previa({'fonte': 'x', 'miniatura': 'https://evil.example/x.jpg'}) is None


def test_um_lote_uma_chamada_indice_reaproveitado_e_resposta_invalida_recusada():
    n = {'id': 'n1', 'sujeito': 'estuário', 'mostrar': 'Encontro real das águas em uma foz | Frase factual: x'}
    cands = [{'fonte': 'commons_video', 'pagina': f'https://commons.wikimedia.org/wiki/File:{i}.webm',
              'url': f'https://upload.wikimedia.org/wikipedia/commons/transcoded/a/ab/{i}.webm/{i}.webm.480p.webm'} for i in range(3)]
    chamadas, baixados = [], []
    def chamar(prompt, imgs):
        chamadas.append(len(imgs)); assert 'SUJEITO' in prompt and 'estuário' in prompt
        return {'itens': [{'indice': 0, 'sujeito': 'sim'}, {'indice': 1, 'sujeito': 'nao'}, {'indice': 2, 'sujeito': 'incerto'}]}
    indice = {}
    ver, k = PT.triar(n, cands, baixar=lambda u: baixados.append(u) or _jpeg((10, 90, 150)), chamar=chamar, indice=indice)
    assert k == 3 and chamadas == [3] and [ver[c['pagina']] for c in cands] == ['sim', 'nao', 'incerto']
    ver2, k2 = PT.triar(n, cands, baixar=lambda u: pytest.fail('reuso do indice'), chamar=lambda p, i: pytest.fail('reuso'), indice=indice)
    assert k2 == 0 and ver2 == ver
    with pytest.raises(ValueError):
        PT.triar(n, cands[:1], baixar=lambda u: _jpeg((0, 0, 0)), chamar=lambda p, i: {'itens': [{'indice': 5, 'sujeito': 'sim'}]})


def test_diretor_adia_sem_rejeitar_e_ainda_inspeciona_no_fim():
    from src.v4 import aquisicao_dirigida_e405 as AQ
    inspecionados = []
    amb = AQ.Ambiente(local=lambda n: [], inspecionar=lambda c, n: inspecionados.append(c['pagina']) or {'estado': 'INSUFICIENTE', 'motivo': 'SEM_PERTINENCIA'},
                      planejar=lambda rev: ({}, {'lacunas': []}), pode_continuar=lambda: True,
                      pretriar=lambda n, cs: ({c['pagina']: ('nao' if c['pagina'].endswith('a') else 'sim') for c in cs}, len(cs)))
    case = {'fatos': [{'id': 'f1', 'descricao': 'x', 'fonte': 'https://example.org'}], 'chapters': [{'title': 'f1', 'needs': ['n1']}]}
    n = {'id': 'n1', 'necessidade': 'registro', 'fatos': ['f1'], 'sujeito': 'estuário', 'mostrar': 'foz', 'evidencia_visual': 'estatica',
         'pesquisa': {'consultas_en': ['estuary aerial']}}
    d = AQ.DiretorAquisicao(case, [n], amb)
    s = d.S['n1']
    s['fila'] = [{'fonte': 'commons', 'tipo': 'foto', 'pagina': 'https://commons.wikimedia.org/wiki/File:a', 'source_id': 'a', 'tamanho_declarado': 5_000_000},
                 {'fonte': 'commons', 'tipo': 'foto', 'pagina': 'https://commons.wikimedia.org/wiki/File:b', 'source_id': 'b'}]
    s['rotas'] = []
    d.passo('n1'); d.passo('n1'); d.passo('n1')
    assert inspecionados[0].endswith('b') and inspecionados[-1].endswith('a')
    assert d.cont['pretriagem_adiadas'] == 1 and d.cont['pretriagem_chamadas'] == 1 and d.cont['pretriagem_bytes_evitados_declarados'] == 5_000_000


def _lead(prov='pexels'):
    page = 'https://www.pexels.com/video/foz-de-rio-123/' if prov == 'pexels' else 'https://pixabay.com/videos/foz-123/'
    host = 'videos.pexels.com' if prov == 'pexels' else 'cdn.pixabay.com'
    return {'provider': prov, 'id': '123', 'page': page, 'author': 'Ana', 'title': 'river mouth aerial estuary',
            'variants': [{'url': f'https://{host}/v/123-1080.mp4', 'w': 1080, 'h': 1920, 'size': 9_000_000}]}


def test_stock_vira_candidato_documental_com_recibo_e_so_contexto():
    from src.v4.acervo_v4 import _candidato_documental
    for prov in ('pexels', 'pixabay'):
        c = _candidato_documental(FS.documental(_lead(prov)), prov + '_video', 'video')
        assert c['grau_maximo'] == 'contexto' and c['recibo_stock']['prova_factual'] is False
        assert FS.recibo_valido(c)
        v, hosts = FS.escolhas(c)
        assert hosts == FS.HOSTS_MIDIA[prov] and v[0]['width'] == 1080
    ruim = FS.documental({**_lead(), 'variants': [{'url': 'https://evil.example/x.mp4', 'w': 1080, 'h': 1920}]})
    assert ruim is None


def test_stock_nunca_e_evidencia_direta():
    from src.v4.formatos import revisao_documental as R
    from src.v4.acervo_v4 import _candidato_documental
    c = _candidato_documental(FS.documental(_lead()), 'pexels_video', 'video')
    c['aquisicao'] = {'sha256': 'cd' * 32}
    n = {'id': 'n1', 'necessidade': 'registro', 'fatos': ['f1'], 'sujeito': 'estuário', 'evidencia_visual': 'estatica', 'papel_visual': 'contexto',
         'mostrar': 'x | Frase factual: Das 32 maiores cidades do mundo, 22 ficam em estuários. | y'}
    rev = {'sha256_origem': 'cd' * 32, 'necessidade_id': 'n1', 'revisao_id': 'r1',
           'resposta': {'veredito': 'pertinente', 'natureza_visual': 'registro_compativel', 'inspecao': 'Vista aérea de uma cidade junto a um estuário real.'}}
    assert R.decidir({**n, 'exigir_evidencia_direta': False}, c, rev, tipo='foto')['grau_evidencia'] == 'contexto'
    acao = {**n, 'mostrar': 'x | Frase factual: A baleia salta para fora da água. | y', 'exigir_evidencia_direta': False}
    assert R.decidir(acao, c, rev, tipo='foto')['motivo'] == 'STOCK_SOMENTE_CONTEXTO'


def test_rendimento_efetivo_penaliza_bytes_e_inspecoes_sem_aprovacao():
    r = Rendimento()
    r.registrar('a', 'x', consultas=4, aprovados=2, inspecoes=4, bytes=10_000_000)
    r.registrar('b', 'x', consultas=4, aprovados=2, inspecoes=20, bytes=900_000_000)
    P = lambda nome: type('P', (), {'nome': nome, 'especialidades': ()})()
    assert r.prioridade(P('a'), 'x', 10)[1] > r.prioridade(P('b'), 'x', 10)[1]
    antigo = Rendimento({'c': {'x': {k: 0 for k in Rendimento.CAMPOS if k not in ('bytes', 'inspecoes')}}})
    antigo.registrar('c', 'x', consultas=1, bytes=5)          # legacy persisted rows lack the new fields
    assert antigo.d['c']['x']['bytes'] == 5


def test_pedido_somente_aquisicao():
    from scripts.portao_validacao_privada_e405 import validar_pedido_v2
    doc = {'schema': 'coringa.validation.private.launch.v2', 'id': 'e406-aquisicao-e407-x', 'cases': ['estuario'], 'mode': 'private_validation',
           'publish': False, 'production_release': False, 'progresso': {}, 'originais': {}}
    assert validar_pedido_v2({**doc, 'somente_aquisicao': True})['somente_aquisicao'] is True
    with pytest.raises(ValueError):
        validar_pedido_v2({**doc, 'somente_aquisicao': False})


def test_descoberta_universal_todas_as_licencas_sem_evidencia(tmp_path):
    from src.v4 import descoberta_universal_rotas_e407 as DU
    class T:
        def __init__(self): self.urls = []
        def get(self, url, hosts, lim):
            from urllib.parse import urlsplit
            assert urlsplit(url).hostname in hosts and len(hosts) == 1
            self.urls.append(url)
            h = urlsplit(url).hostname
            if h == 'api.openverse.org':
                return json.dumps({'results': [{'foreign_landing_url': 'https://www.flickr.com/photos/x/1', 'url': 'https://live.staticflickr.com/1.jpg',
                                                'title': 'estuary aerial', 'license': 'by-nc', 'license_version': '2.0', 'thumbnail': 'https://api.openverse.org/t/1'}]}).encode()
            if h == 'api.sketchfab.com':
                return json.dumps({'results': [{'viewerUrl': 'https://sketchfab.com/3d-models/estuary-1', 'name': 'Estuary model', 'license': 'CC Attribution',
                                                'thumbnails': {'images': [{'width': 256, 'url': 'https://media.sketchfab.com/t.jpg'}]}}]}).encode()
            if h == 'science.nasa.gov': return b'[]'      # busca pública da NASA responde lista
            return json.dumps({'message': {'items': []}, 'results': [], 'articles': [], 'data': []}).encode()
    t = T()
    leads, resumo = DU.descobrir('estuary', t, tmp_path / 'cache.json')
    kinds = {x['kind'] for x in leads}
    assert {'image', 'model3d'} <= kinds
    assert all(x['rights'] == 'UNVERIFIED' and x['coverage_credit'] is False and x['download_authorized'] is False for x in leads)
    assert resumo['licencas'].get('restrita_referencia', 0) >= 1          # NC found and kept as reference
    assert resumo['web_universal']['brave'].startswith('NAO_CONFIGURADO')
    n = len(t.urls)
    DU.descobrir('estuary', t, tmp_path / 'cache.json')                    # persisted cache: no new request
    assert len(t.urls) == n, t.urls[n:]


def test_planejador_puro_nao_reavalia_sem_mudanca_de_aprovacoes():
    from src.v4 import aquisicao_dirigida_e405 as AQ
    n = {'id': 'n', 'fatos': ['f'], 'mostrar': 'x', 'sujeito': 'x', 'necessidade': 'registro', 'evidencia_visual': 'estatica', 'pesquisa': {'consultas_en': ['x y']}}
    calls = []
    a = AQ.Ambiente(local=lambda n: [], inspecionar=lambda c, n: {}, planejar=lambda rep: (calls.append(1) or ({}, {})),
                    pode_continuar=lambda: True, planejador_puro=True)
    d = AQ.DiretorAquisicao({'chapters': []}, [n], a)
    d.avaliar(); d.avaliar()
    assert len(calls) == 1 and d.cont['avaliacoes_reutilizadas'] == 1
    d.S['n']['aprovados'] = [{'fonte': 'commons', 'source_id': 1, 'aquisicao': {'sha256': 'a' * 64}}]
    d.avaliar()
    assert len(calls) == 2


def test_persistencia_assincrona_drena_pacotes_antes_do_diario(tmp_path):
    import json as _j
    from src.v4.aquisicao_dirigida_e405 import PersistenciaAquisicao
    from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes, TransporteLocal
    out = tmp_path / 'stage'; out.mkdir()
    t = TransporteLocal(tmp_path / 'cofre')
    p = PersistenciaAquisicao(t, out, assincrono=True)
    pk = tmp_path / 'pk'; pk.mkdir(); (pk / 'index.json').write_text('{}'); (pk / 'a.bin').write_bytes(b'x' * 1000)
    p.pacote('cm-1', pk)
    c = {'fonte': 'commons', 'source_id': 1, 'aquisicao': {'sha256': 'a' * 64}}
    p.concluir_inspecao({'id': 'n'}, c, {'estado': 'INSUFICIENTE', 'motivo': 'x'}, urgente=True)
    mapa = ObjetosPersistentes(TransporteLocal(tmp_path / 'cofre'), raiz=out).mapa
    assert 'aquisicao-persistente/pacotes/cm-1/a.bin' in mapa and 'aquisicao-persistente/progresso.json' in mapa
