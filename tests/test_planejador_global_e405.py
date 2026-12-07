"""P11 (3ª rodada) + P26: planejador global como autoridade e repetição semântica.

Mídia REAL do repositório (fotos Commons do piloto Ever Given e vídeos Commons
do Canal do Panamá); nenhuma decisão do planejador é simulada."""
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from src.v3.pacote_biblioteca import sha
from src.v4 import planejador_global_e405 as PG, repeticao_semantica_e405 as RS
from src.v4.formatos import ponte_cobertura_filme as P

REPO = Path(__file__).resolve().parents[1]
IMG = REPO / 'tests/piloto_ever_given/img'
VID = REPO / 'tests/midia'


# ───────────────────────── helpers ─────────────────────────
def _o(chave, sha_, cap=3.8, minimo=1.4, q=.5, mod='photo', page=None, rng=None):
    return {'chave': chave, 'reserva': {'kind': 'video' if rng else mod if mod != 'photo' else 'photo', 'page': page or 'p-' + sha_, 'sha': sha_, 'range': rng},
            'cap': cap, 'min': minimo, 'qualidade': q, 'modalidade': mod}


def _conf(a, b):
    return P._conflitam(a, b)


def _ok(i, o):
    return True, None


# ───────────────────────── A4: planejador ─────────────────────────
def test_a_aceita_v1_v2_b_aceita_so_v1():
    needs = {'A': {}, 'B': {}}
    op = {'A': [_o('A1', 'v1'), _o('A2', 'v2')], 'B': [_o('B1', 'v1')]}
    esc, aud = PG.resolver(needs, op, _conf, _ok, minimo_s=0)
    assert esc['A']['chave'] == 'A2' and esc['B']['chave'] == 'B1' and aud['retorno_guloso'] is False


def test_falha_na_revalidacao_reorganiza_outras_escolhas():
    # Plano inicial: A=x, B=y. A revalidação reprova x; A só pode usar y, então B
    # precisa trocar para z — recalculado globalmente, não por remendo local.
    needs = {'A': {}, 'B': {}}
    op = {'A': [_o('Ax', 'x'), _o('Ay', 'y')], 'B': [_o('By', 'y'), _o('Bz', 'z', q=.4)]}
    chamadas = []

    def validar(i, o):
        chamadas.append(o['chave'])
        return (o['chave'] != 'Ax', 'RESERVA_SEM_REVISAO_REVALIDADA')
    esc, aud = PG.resolver(needs, op, _conf, validar, minimo_s=0)
    assert (esc['A']['chave'], esc['B']['chave']) == ('Ay', 'Bz')
    assert aud['opcoes_removidas'] == [{'id': 'A', 'chave': 'Ax', 'motivo': 'RESERVA_SEM_REVISAO_REVALIDADA'}]
    assert len(aud['iteracoes']) == 2 and len(chamadas) == len(set(chamadas))  # nenhuma validação repetida


def test_necessidade_opcional_nao_toma_o_unico_recurso_da_central():
    needs = {'OPC': {'central': False}, 'CEN': {'central': True}}
    op = {'OPC': [_o('o', 'r', q=1.0)], 'CEN': [_o('c', 'r', q=.1)]}
    esc, aud = PG.resolver(needs, op, _conf, _ok, minimo_s=0)
    assert list(esc) == ['CEN'] and aud['pontuacao']['centrais'] == 1
    assert aud['diagnostico'] == [{'id': 'OPC', 'central': False, 'motivo': 'CONFLITO_OU_TEMPO_COM_ESCOLHAS_SUPERIORES', 'opcoes_restantes': ['o']}]


def test_duas_janelas_legitimas_do_mesmo_arquivo():
    a = _o('A', 's', rng=(0, 3.8, ['fa'], {'acao': 'eclusa enche'}), mod='video', page='pg')
    b = _o('B', 's', rng=(10, 13.8, ['fb'], {'acao': 'navio sai'}), mod='video', page='pg')
    esc, _ = PG.resolver({'A': {}, 'B': {}}, {'A': [a], 'B': [b]}, _conf, _ok, minimo_s=0)
    assert set(esc) == {'A', 'B'}


def test_duas_janelas_conflitantes_do_mesmo_arquivo():
    a = _o('A', 's', rng=(0, 3.8, ['f'], {'acao': 'x'}), mod='video', page='pg')
    b = _o('B', 's', rng=(2, 5.8, ['g'], {'acao': 'y'}), mod='video', page='pg')
    alt = _o('B2', 't', mod='photo')
    esc, _ = PG.resolver({'A': {}, 'B': {}}, {'A': [a], 'B': [b, alt]}, _conf, _ok, minimo_s=0)
    assert esc['A']['chave'] == 'A' and esc['B']['chave'] == 'B2'


def test_combinacao_mapa_video_animacao_e_qualidade_antes_de_segundos():
    needs = {'local': {}, 'mecanismo': {}, 'acao': {}}
    op = {'local': [_o('local-video', 'v9', cap=3.8, q=.2, mod='video'), _o('local-atlas', 'm1', cap=3.0, q=.9, mod='atlas_map')],
          'mecanismo': [_o('mec-anim', 'an1', cap=4.0, q=.9, mod='animation_clip')],
          'acao': [_o('acao-video', 'v2', cap=3.8, q=.8, mod='video')]}
    esc, aud = PG.resolver(needs, op, _conf, _ok, minimo_s=0)
    assert {i: o['modalidade'] for i, o in esc.items()} == {'local': 'atlas_map', 'mecanismo': 'animation_clip', 'acao': 'video'}
    assert aud['pontuacao']['diversidade'] == 6


def test_capacidade_bruta_alta_mas_inviavel_no_tempo_da_fala():
    # capítulo 0 tem 5 s de fala: o vídeo longo exige mínimo de 6 s (seu evento não
    # cabe); a combinação viável, com menos segundos brutos, é a escolhida.
    needs = {'A': {'capitulo': 0}, 'B': {'capitulo': 0}}
    op = {'A': [_o('A-longo', 'L', cap=9.0, minimo=6.0, q=.5), _o('A-foto', 'F', cap=3.8, minimo=1.4, q=.5)],
          'B': [_o('B-foto', 'G', cap=3.8, minimo=1.4)]}
    esc, aud = PG.resolver(needs, op, _conf, _ok, minimo_s=0, orcamento_capitulos={0: 5.0})
    assert esc['A']['chave'] == 'A-foto' and esc['B']['chave'] == 'B-foto'
    sem_tempo, _ = PG.resolver(needs, op, _conf, _ok, minimo_s=0)
    assert sem_tempo['A']['chave'] == 'A-longo'  # sem medida da fala, o longo seria preferido


def test_mais_segundos_nao_vencem_cobertura_central():
    needs = {'A': {}, 'B': {}}
    op = {'A': [_o('A-30s', 'x', cap=30.0), _o('A-4s', 'y', cap=3.8)], 'B': [_o('B', 'x', cap=3.8)]}
    esc, _ = PG.resolver(needs, op, _conf, _ok, minimo_s=0)
    assert set(esc) == {'A', 'B'} and esc['A']['chave'] == 'A-4s'


def test_sem_solucao_com_diagnostico_verificavel():
    needs = {'A': {}, 'B': {}}
    op = {'A': [_o('A1', 'a1'), _o('A2', 'a2')], 'B': []}
    esc, aud = PG.resolver(needs, op, _conf, lambda i, o: (False, 'BYTES_DIVERGENTES'), minimo_s=0)
    assert esc == {}
    d = {x['id']: x for x in aud['diagnostico']}
    assert d['A']['motivo'] == 'TODAS_OPCOES_REPROVADAS_NA_REVALIDACAO' and {r['chave'] for r in d['A']['reprovacoes']} == {'A1', 'A2'}
    assert d['B']['motivo'] == 'SEM_OPCAO_VALIDADA'


def test_dependencia_nao_coberta_nao_credita_a_dependente():
    needs = {'A': {}, 'B': {'depende_de': ['A']}}
    op = {'A': [], 'B': [_o('B', 'b')]}
    esc, _ = PG.resolver(needs, op, _conf, _ok, minimo_s=0)
    assert esc == {}


# ───────────────────────── A5: repetição semântica (mídia real) ─────────────────────────
def _foto_cand(path, refs=(), sha_=None):
    return {'tipo': 'foto', 'local_source': str(path), 'aquisicao': {'sha256': sha_ or sha(path)}, 'decisao': {'referentes': list(refs)}}


def test_original_e_versao_redimensionada(tmp_path):
    src = IMG / 'a23-g.jpg'
    small = tmp_path / 'menor.jpg'
    with Image.open(src) as im:
        im.resize((im.width // 2, im.height // 2)).save(small, quality=80)
    r = RS.comparar(RS.assinatura(_foto_cand(src)), RS.assinatura(_foto_cand(small)))
    assert r['repeticao'] and 'DHASH' in r['motivo']


def test_original_e_versao_recortada(tmp_path):
    src = IMG / 'a1-g.jpg'
    crop = tmp_path / 'recorte.jpg'
    with Image.open(src) as im:
        im.crop((120, 60, im.width - 200, im.height - 80)).save(crop, quality=85)
    r = RS.comparar(RS.assinatura(_foto_cand(src)), RS.assinatura(_foto_cand(crop)))
    assert r['repeticao'] and 'ORB' in r['motivo']


def test_pares_reais_da_prova_anterior_sao_detectados():
    """a5/a11 (mesmo arquivo Commons) e a6/a27 (recorte) foram excluídos À MÃO na 2ª rodada."""
    for x, y in (('a5-g.jpg', 'a11-g.jpg'), ('a6-g.jpg', 'a27-g.jpg')):
        assert RS.comparar(RS.assinatura(_foto_cand(IMG / x)), RS.assinatura(_foto_cand(IMG / y)))['repeticao']
    assert not RS.comparar(RS.assinatura(_foto_cand(IMG / 'a1-g.jpg')), RS.assinatura(_foto_cand(IMG / 'a23-g.jpg')))['repeticao']


def test_imagens_semelhantes_mas_informativamente_diferentes(tmp_path):
    # mesma cena; a segunda mostra um referente novo (navio desenhado) revisado como tal
    base = IMG / 'a23-g.jpg'
    outra = tmp_path / 'com-navio.jpg'
    with Image.open(base) as im:
        im = im.convert('RGB'); im.paste((240, 240, 240), (500, 300, 700, 360)); im.save(outra)
    x = RS.assinatura(_foto_cand(base, ['canal']))
    y = RS.assinatura(_foto_cand(outra, ['canal', 'navio']))
    r = RS.comparar(x, y)
    assert not r['repeticao'] and 'GANHO_INFORMATIVO' in r['motivo']
    assert RS.comparar(x, RS.assinatura(_foto_cand(outra, ['canal'])))['repeticao']


@pytest.mark.skipif(not shutil.which('ffmpeg'), reason='FFmpeg ausente')
def test_videos_com_janelas_visualmente_equivalentes(tmp_path):
    src = VID / 'video_horizontal_navio.mp4'
    copia = tmp_path / 'navio-640.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(src), '-vf', 'scale=640:-2', '-an', str(copia)], check=True)
    va = {'tipo': 'video', 'local_source': str(src), 'aquisicao': {'sha256': sha(src)}, 'decisao': {'acoes_observadas': ['navio avança']}}
    vb = {'tipo': 'video', 'local_source': str(copia), 'aquisicao': {'sha256': sha(copia)}, 'decisao': {'acoes_observadas': ['navio avança']}}
    w = {'source_in_seconds': 1.0, 'duracao_s': 3.0}
    r = RS.comparar(RS.assinatura(va, w), RS.assinatura(vb, w))
    assert r['repeticao'] and r['motivo'] == 'VIDEOS_DIFERENTES_JANELAS_EQUIVALENTES'


@pytest.mark.skipif(not shutil.which('ffmpeg'), reason='FFmpeg ausente')
def test_mesmo_video_com_acoes_distintas_nao_e_repeticao():
    src = VID / 'video_horizontal_timelapse.mp4'
    a = {'tipo': 'video', 'local_source': str(src), 'aquisicao': {'sha256': sha(src)}, 'decisao': {'acoes_observadas': ['navio entra na eclusa']}}
    b = {**a, 'decisao': {'acoes_observadas': ['navio sai da eclusa']}}
    r = RS.comparar(RS.assinatura(a, {'source_in_seconds': 0.0, 'duracao_s': 3.0}), RS.assinatura(b, {'source_in_seconds': 3.0, 'duracao_s': 3.0}))
    assert not r['repeticao'] and r['motivo'] == 'MESMO_VIDEO_JANELAS_DISTINTAS'


# ───────────────────────── integração na ponte ─────────────────────────
def _need(i, opcional=False):
    return {'id': i, 'necessidade': 'registro', 'mostrar': 'navio ' + i, 'fatos': ['f' + i], 'exigir_evidencia_direta': True,
            'evidencia_visual': 'estatica', **({'opcional': True} if opcional else {})}


def _cand(src_name, need, stage):
    dst = stage / (need + '-' + src_name)
    shutil.copyfile(IMG / src_name, dst)
    with Image.open(dst) as im:
        w, h = im.size
    return {'fonte': 'commons', 'source_id': need + src_name, 'tipo': 'foto', 'pagina': 'https://commons.wikimedia.org/wiki/File:' + need + src_name,
            'credito': 'Autor', 'licenca': 'CC BY 4.0', 'local_source': str(dst.relative_to(stage.parent)),
            'aquisicao': {'sha256': sha(dst), 'width': w, 'height': h},
            'decisao': {'estado': 'PERTINENTE_PRIVADO', 'necessidade_id': need, 'revisao_id': 'r-' + need + src_name, 'publicar': False, 'direitos_aprovados': False}}


def test_ponte_usa_repeticao_semantica_no_planejamento(tmp_path, monkeypatch):
    """A tem a5 (primário) e a23; B só tem a11 — a mesma fotografia que a5 em outro
    arquivo/página. O planejador reorganiza: A=a23, B=a11, sem repetir a informação."""
    monkeypatch.chdir(tmp_path)
    stage = tmp_path / 'stage_documental'; stage.mkdir()
    monkeypatch.setattr(P, 'revalidar_reserva', lambda n, c: True)
    a5, a23, b11 = _cand('a5-g.jpg', 'A', stage), _cand('a23-g.jpg', 'A', stage), _cand('a11-g.jpg', 'B', stage)
    report = {'publish': False, 'triagem': [_need('A'), _need('B')], 'cobertura': [
        {'necessidade_id': 'A', 'estado': 'CANDIDATO_PRIVADO_REVISADO', 'selecionado': ['commons', a5['source_id']], 'rodadas': [{'pesquisa': {'candidatos': [a23, a5]}}]},
        {'necessidade_id': 'B', 'estado': 'CANDIDATO_PRIVADO_REVISADO', 'selecionado': ['commons', b11['source_id']], 'rodadas': [{'pesquisa': {'candidatos': [b11]}}]}]}
    chosen, gate = P.preparar_cobertura(report, {'chapters': [{'needs': ['A', 'B']}]}, minimo_s=1.4)
    assert chosen['A']['candidate']['source_id'] == 'Aa23-g.jpg' and chosen['B']['candidate']['source_id'] == 'Ba11-g.jpg'
    assert gate['pronto_para_tts'] and gate['planejamento_global']['retorno_guloso'] is False


def test_ponte_opcional_sem_recurso_nao_bloqueia_e_central_vence(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    stage = tmp_path / 'stage_documental'; stage.mkdir()
    monkeypatch.setattr(P, 'revalidar_reserva', lambda n, c: True)
    o5, c11 = _cand('a5-g.jpg', 'O', stage), _cand('a11-g.jpg', 'C', stage)
    report = {'publish': False, 'triagem': [_need('O', opcional=True), _need('C')], 'cobertura': [
        {'necessidade_id': 'O', 'estado': 'CANDIDATO_PRIVADO_REVISADO', 'selecionado': ['commons', o5['source_id']], 'rodadas': [{'pesquisa': {'candidatos': [o5]}}]},
        {'necessidade_id': 'C', 'estado': 'CANDIDATO_PRIVADO_REVISADO', 'selecionado': ['commons', c11['source_id']], 'rodadas': [{'pesquisa': {'candidatos': [c11]}}]}]}
    chosen, gate = P.preparar_cobertura(report, {'chapters': [{'needs': ['O', 'C']}]}, minimo_s=1.4)
    assert list(chosen) == ['C'] and gate['pronto_para_tts']
    assert gate['lacunas_opcionais'][0]['id'] == 'O' and gate['lacunas_opcionais'][0]['motivo'] == 'REPETICAO_SEMANTICA'



def test_ponte_expande_janelas_aprovadas_e_recusa_vinculos_divergentes(monkeypatch):
    from src.v4.formatos import direcao_eventos as DE,revisao_documental as R
    need={'id':'A','mostrar':'acao','fatos':['f']}
    h='a'*64
    def row(rid,start,**changes):
        pk={'revisao_id':rid,'necessidade':'acao','fato_id':'f','sha256_origem':h,'inicio_s':start,'duracao_s':3.8,
            'revisao_assistida':{'revisao_id':rid,'necessidade_id':'A'}}
        pk.update(changes)
        return {'pacote':pk,'decisao':{'estado':'PERTINENTE_PRIVADO','revisao_id':rid}}
    c={'tipo':'video','aquisicao':{'sha256':h,'duration_s':20,'width':1280,'height':720},
       'decisao':{'revisao_id':'r0'},'selecao_janela':{'source_in_seconds':0},
       'janelas':[row('r0',0),row('r1',8),row('r2',12,necessidade='outra acao'),row('r3',16,sha256_origem='b'*64)]}
    monkeypatch.setattr(R,'decidir',lambda n,c,q,**kw:{'estado':'PERTINENTE_PRIVADO','revisao_id':q['revisao_id']})
    monkeypatch.setattr(DE,'candidato_revisado',lambda pk,m,**kw:{'estado':'CANDIDATO_PERTINENTE','revisao_id':pk['revisao_id'],'source_in_seconds':pk['inicio_s'],'duracao_s':pk['duracao_s']})
    vs=list(P.variantes_janelas_revisadas(need,c))
    assert [v['decisao']['revisao_id'] for v in vs]==['r0','r1']
    assert vs[1]['alternativa_janela_revisada'] and vs[1]['selecao_janela']['source_in_seconds']==8
    assert c['selecao_janela']['source_in_seconds']==0
    a0=_o('A0',h,rng=(0,3.8,['f'],None),mod='video')
    a1=_o('A1',h,rng=(8,11.8,['f'],None),mod='video')
    b=_o('B0',h,rng=(0,3.8,['g'],None),mod='video')
    chosen,_=PG.resolver({'A':{},'B':{}},{'A':[a0,a1],'B':[b]},_conf,_ok,minimo_s=0)
    assert chosen['A']['chave']=='A1' and chosen['B']['chave']=='B0'
