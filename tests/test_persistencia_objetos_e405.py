"""P16/P08 (3ª rodada): persistência endereçada por conteúdo, robusta.

Lógica real de persistência (sem mocks); o cofre remoto é substituído pelo
TransporteLocal (mesmo contrato)."""
import json
import os
import threading

import pytest

from src.v3 import pacote_biblioteca as PB
from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes, TransporteLocal


def _w(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data if isinstance(data, bytes) else data.encode())
    return p


def test_mesmo_nome_em_pastas_diferentes_e_caminhos_relativos(tmp_path):
    raiz = tmp_path / 'stage'; t = TransporteLocal(tmp_path / 'cofre')
    o = ObjetosPersistentes(t, raiz=raiz)
    o.put(_w(raiz / 'originais/a/foto.jpg', b'A')); o.put(_w(raiz / 'originais/b/foto.jpg', b'B'))
    destino = tmp_path / 'novo'
    m = ObjetosPersistentes(t, raiz=destino).restaurar(destino)
    assert set(m) == {'originais/a/foto.jpg', 'originais/b/foto.jpg'}
    assert (destino / 'originais/a/foto.jpg').read_bytes() == b'A' and (destino / 'originais/b/foto.jpg').read_bytes() == b'B'


def test_json_persistido_leva_os_arquivos_que_referencia(tmp_path):
    raiz = tmp_path / 'stage'; t = TransporteLocal(tmp_path / 'cofre')
    _w(raiz / 'originais/v.mp4', b'video'); _w(raiz / 'janelas/j1.json', '{}')
    rel = _w(raiz / 'acervo.json', json.dumps({'itens': [{'arquivo': 'originais/v.mp4'}, {'janela': 'janelas/j1.json'}, {'url': 'https://x/y'}]}))
    ObjetosPersistentes(t, raiz=raiz).put(rel)
    destino = tmp_path / 'perda-total'
    ObjetosPersistentes(t, raiz=destino).restaurar(destino)
    assert (destino / 'originais/v.mp4').read_bytes() == b'video' and (destino / 'janelas/j1.json').is_file()


def test_nova_instancia_nao_perde_referencias_e_nao_reenvia_original(tmp_path):
    raiz = tmp_path / 'stage'; t = TransporteLocal(tmp_path / 'cofre')
    o1 = ObjetosPersistentes(t, raiz=raiz); o1.put(_w(raiz / 'grande.bin', os.urandom(4096))); o1.put(_w(raiz / 'plano.json', '{"v":1}'))
    o2 = ObjetosPersistentes(t, raiz=raiz)                 # nova instância do orquestrador
    o2.put(_w(raiz / 'plano.json', '{"v":2}')); o2.put(raiz / 'grande.bin')
    assert [n for n in o2.enviados if not n.startswith('manifesto')] == ['obj-' + PB.sha(raiz / 'plano.json')]  # original não reenviado
    destino = tmp_path / 'r'
    ObjetosPersistentes(t, raiz=destino).restaurar(destino)
    assert (destino / 'grande.bin').is_file() and json.loads((destino / 'plano.json').read_text()) == {'v': 2}


def test_manifesto_parcial_e_ignorado_e_reportado(tmp_path):
    raiz = tmp_path / 'stage'; cofre = tmp_path / 'cofre'; t = TransporteLocal(cofre)
    ObjetosPersistentes(t, raiz=raiz).put(_w(raiz / 'a.txt', 'a'))
    (cofre / 'manifesto-000099-x-deadbeef0000.json').write_text('{"schema": "coringa.objects.manifest.v2", "arqu')  # escrita interrompida
    o = ObjetosPersistentes(t, raiz=raiz)
    assert o.invalidos == ['manifesto-000099-x-deadbeef0000.json'] and 'a.txt' in o.mapa


def test_escritores_concorrentes_com_mesmo_numero_sequencial(tmp_path):
    raiz = tmp_path / 'stage'; t = TransporteLocal(tmp_path / 'cofre')
    a = ObjetosPersistentes(t, raiz=raiz, escritor='wa'); b = ObjetosPersistentes(t, raiz=raiz, escritor='wb')
    barreira = threading.Barrier(2)
    def put(o, nome):
        barreira.wait(); o.put(_w(raiz / nome, nome))
    th = [threading.Thread(target=put, args=(a, 'x.json')), threading.Thread(target=put, args=(b, 'y.json'))]
    [x.start() for x in th]; [x.join() for x in th]
    mans = [n for n in t.listar() if n.startswith('manifesto-')]
    assert len(mans) == 2  # nenhum sobrescreveu o outro, mesmo com seq igual
    assert {'x.json', 'y.json'} <= set(ObjetosPersistentes(t, raiz=raiz).mapa)


def test_objeto_remoto_com_bytes_incorretos_nao_e_confiado(tmp_path):
    raiz = tmp_path / 'stage'; cofre = tmp_path / 'cofre'; t = TransporteLocal(cofre)
    f = _w(raiz / 'o.bin', b'correto'); h = PB.sha(f)
    _w(cofre / ('obj-' + h), b'corrompido')  # objeto pré-existente com bytes errados
    o = ObjetosPersistentes(t, raiz=raiz); o.put(f)
    assert o.mapa['o.bin']['objeto'] == f'obj-{h}.r1'
    destino = tmp_path / 'r'
    ObjetosPersistentes(t, raiz=destino).restaurar(destino)
    assert (destino / 'o.bin').read_bytes() == b'correto'


def test_sobrevivencia_parcial_restaura_so_o_que_falta_e_corrige_divergente(tmp_path):
    raiz = tmp_path / 'stage'; t = TransporteLocal(tmp_path / 'cofre')
    o = ObjetosPersistentes(t, raiz=raiz)
    for n in ('a.json', 'b.json', 'c/d.bin'):
        o.put(_w(raiz / n, n * 3))
    os.remove(raiz / 'a.json'); (raiz / 'b.json').write_text('adulterado')
    o2 = ObjetosPersistentes(t, raiz=raiz); o2.restaurar(raiz)
    assert set(o2.ultimos_restaurados) == {'a.json', 'b.json'} and (raiz / 'b.json').read_text() == 'b.json' * 3


@pytest.mark.skipif(not __import__('shutil').which('ffmpeg'), reason='FFmpeg ausente')
def test_original_maior_que_40mb_segmentado_remontado_e_verificado(tmp_path):
    """B3: original > 40 MB -> armazenamento -> manifesto -> recuperação -> remontagem -> SHA -> uso."""
    import subprocess
    raiz = tmp_path / 'stage'; cofre = tmp_path / 'cofre'; t = TransporteLocal(cofre)
    big = raiz / 'originais/video-grande.mp4'; big.parent.mkdir(parents=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'life=size=1920x1080:rate=30:mold=10:ratio=0.5:seed=5', '-t', '3',
                    '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '14', '-pix_fmt', 'yuv420p', str(big)], check=True)
    assert big.stat().st_size > 40_000_000  # vídeo real decodificável, sem reduzir qualidade
    h = PB.sha(big)
    o = ObjetosPersistentes(t, raiz=raiz); o.put(big)
    partes = o.mapa['originais/video-grande.mp4']['partes']
    assert len(partes) >= 2 and all(p['bytes'] <= PB.PARTE_MAX for p in partes)
    assert all((cofre / p['objeto']).stat().st_size <= PB.PARTE_MAX for p in partes)
    destino = tmp_path / 'perda'
    ObjetosPersistentes(t, raiz=destino).restaurar(destino)
    assert PB.sha(destino / 'originais/video-grande.mp4') == h
    probe = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'stream=width,height', '-of', 'json', str(destino / 'originais/video-grande.mp4')]))
    assert probe['streams'][0]['width'] == 1920  # disponível para o motor (decodificável, resolução original)
    assert [n for n in ObjetosPersistentes(t, raiz=raiz).enviados] == []  # reabrir não reenvia
    # segmento adulterado no cofre é detectado na remontagem
    (cofre / partes[1]['objeto']).write_bytes(b'x')
    with pytest.raises(ValueError, match='SEGMENTO-SHA'):
        ObjetosPersistentes(t, raiz=tmp_path / 'z', verificar=False).restaurar(tmp_path / 'z')


def test_transporte_cofre_objetos_append_only_contrato_real(tmp_path):
    """§722: real archive + real object transport, simulated gh only."""
    from tests.test_indice_append_only_e405 import FakeGh, R_
    from src.v4.checkpoint_incremental_e405 import TransporteCofre
    from scripts import cofre_release_resiliente as C
    from pathlib import Path

    class GhObjetos(FakeGh):
        def __call__(self, args):
            if args[:2] == ['release', 'download']:
                tag, nome = args[2], args[args.index('--pattern') + 1]
                dest = Path(args[args.index('--dir') + 1])
                (dest / nome).write_bytes(self.blobs[(tag, nome)])
                return R_(0)
            return super().__call__(args)

    gh = GhObjetos()
    tag = 'review-objetos-e405-rota-estuario-1-1'
    raiz = tmp_path / 'stage'
    t = TransporteCofre(tag, run=gh, pause=lambda _: None)
    o = ObjetosPersistentes(t, raiz=raiz, escritor='wa')
    a = _w(raiz / 'originais/a.bin', b'original')
    o.put(a)
    b = _w(raiz / 'revisao.json', json.dumps({'arquivo': 'originais/a.bin'}))
    o.put(b)
    antes = dict(gh.blobs)
    o2 = ObjetosPersistentes(TransporteCofre(tag, run=gh, pause=lambda _: None),
                             raiz=raiz, escritor='wb')
    o2.put(_w(raiz / 'plano.json', '{"plano":1}'))
    assert all(gh.blobs[k] == v for k, v in antes.items())
    destino = tmp_path / 'restaurado'
    ObjetosPersistentes(TransporteCofre(tag, run=gh, pause=lambda _: None),
                        raiz=destino).restaurar(destino)
    assert (destino / 'originais/a.bin').read_bytes() == b'original'
    assert (destino / 'revisao.json').read_bytes() == b.read_bytes()
    assert json.loads((destino / 'plano.json').read_text()) == {'plano': 1}
    regra = C.append_only(tag)
    assert regra.fullmatch('manifesto-000001-wa-abcdef012345.json')
    assert regra.fullmatch('obj-' + 'a' * 64 + '.r1')
    assert regra.fullmatch('manifesto-000001.json')  # compatibilidade anterior
    assert not regra.fullmatch('revisao.json')
    assert C.append_only('review-e254-coverage-estuario-1-1') is None


def test_persistencia_escopo_restrito_e_referencia_publica(tmp_path):
    base = tmp_path / 'repo'
    stage = base / 'stage'
    public = base / 'public' / 'film_editorial'
    t = TransporteLocal(tmp_path / 'cofre')
    o = ObjetosPersistentes(t, raiz=base, limites=[stage, public], bases_referencias=[public.parent])
    video = _w(public / 'v.mp4', b'video')
    segredo = _w(base / 'segredo.txt', b'nao arquivar')
    props = _w(stage / 'props.json', json.dumps({'asset': 'film_editorial/v.mp4', 'fora': str(segredo)}))
    o.put(props)
    assert set(o.mapa) == {'stage/props.json', 'public/film_editorial/v.mp4'}
    with pytest.raises(ValueError, match='FORA-DO-ESCOPO'):
        o.put(segredo)
    video.unlink()
    o.restaurar(base, preservar_existentes=True)
    assert video.read_bytes() == b'video'


def test_restauracao_rejeita_caminho_fora_da_raiz(tmp_path):
    t = TransporteLocal(tmp_path / 'cofre')
    raiz = tmp_path / 'stage'
    o = ObjetosPersistentes(t, raiz=raiz)
    o.put(_w(raiz / 'v.txt', b'video'))
    o.mapa['../fora.txt'] = o.mapa['v.txt']
    o._manifesto()
    with pytest.raises(ValueError, match='CAMINHO-INVALIDO'):
        o.restaurar(raiz)
    assert not (tmp_path / 'fora.txt').exists()


def test_cofre_reutiliza_recibo_sha_sem_rebaixar_objeto_apos_upload(tmp_path):
    from tests.test_indice_append_only_e405 import FakeGh
    from src.v4.checkpoint_incremental_e405 import TransporteCofre
    from scripts import cofre_release_resiliente as C
    class Contagem(FakeGh):
        def __init__(self):
            super().__init__();self.chamadas=[]
        def __call__(self,args):
            self.chamadas.append(list(args))
            # No download allowed during persistence: API digest must prove it.
            return super().__call__(args)
    gh=Contagem()
    raiz=tmp_path/'stage'
    t=TransporteCofre('review-objetos-e405-rota-estuario-1-1',run=gh,pause=lambda _:None)
    o=ObjetosPersistentes(t,raiz=raiz)
    for i in range(5):o.put(_w(raiz/f'{i}.bin',f'original {i}'))
    assert len(o.mapa)==5
    assert not any(a[:2]==['release','download'] for a in gh.chamadas)
    assert sum(a[:2]==['release','view'] for a in gh.chamadas)<10
    assert all(t.digest_verificado(e['objeto'],e['sha256']) for e in o.mapa.values())
    # E406: after the release exists, each object costs one direct upload
    # verified from the API receipt; vault identity is checked once per run.
    antes=len(gh.chamadas)
    o.put(_w(raiz/'extra.bin','mais um original'))
    novas=gh.chamadas[antes:]
    assert [a[:3] for a in novas if a[:3]==['api','--method','POST']] and not any(a[:2]==['release','upload'] for a in novas)
    assert len(novas)<=4 and not any(a[:2]==['api','repos/'+C.REPO] for a in novas)



def test_relatorio_e_dependencias_confirmados_em_um_manifesto(tmp_path):
    raiz=tmp_path/'stage'; t=TransporteLocal(tmp_path/'cofre')
    _w(raiz/'a.bin',b'A');_w(raiz/'b.bin',b'B')
    o=ObjetosPersistentes(t,raiz=raiz)
    o.put(_w(raiz/'relatorio.json',json.dumps({'a':'a.bin','b':'b.bin'})))
    mans=[n for n in t.listar() if n.startswith('manifesto-')]
    assert len(mans)==1
    assert set(o.mapa)=={'relatorio.json','a.bin','b.bin'}
    destino=tmp_path/'recuperado'
    ObjetosPersistentes(t,raiz=destino).restaurar(destino)
    assert (destino/'a.bin').read_bytes()==b'A' and (destino/'b.bin').read_bytes()==b'B'
