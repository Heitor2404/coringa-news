"""E409 (Claude) — regressões das correções genéricas de cobertura (§869).

1. Frase fora da gravação preservada não segura imagem nem conta capacidade.
2. Superfície divisível: recorte de cobertura CONTIDO na ROI revisada, só para
   referentes de superfície, sem ampliação > 1,25x; objetos/relações intactos.
3. Triagem de pautas conhece quem preenche o quadro 9:16 (metadados).
"""
import json

from src.v4.formatos import duracoes_medidas_e407 as DM
from src.v4.formatos import superficie_divisivel_e409 as S
from src.v4.formatos.filme_editorial import propor_recorte_foto
from src.v4 import descoberta_universal_rotas_e407 as DU
from src.v4 import selecao_pautas_e407 as SP


def _medidas(tmp_path, monkeypatch, textos):
    p = tmp_path / 'dm.json'
    p.write_text(json.dumps({'schema': DM.SCHEMA, 'medicao': 'PALAVRAS_MEDIDAS', 'publicar': False,
                             'por_texto': {DM.chave(t): 2.0 for t in textos}}))
    monkeypatch.setenv(DM.ENV, str(p))
    DM._CACHE.clear()


def test_fora_da_gravacao_detecta_frase_nunca_narrada(tmp_path, monkeypatch):
    u = {'f1:1': {'text': 'A primeira frase.'}, 'f2:1': {'text': 'Frase que a voz juntou.'},
         'f2:2': {'text': 'Segunda frase juntada.'}, 'f3:1': {'text': 'Frase que nunca foi gravada.'}}
    # f2:1 + f2:2 were measured as ONE claim (adjacent join), f3:1 never voiced
    _medidas(tmp_path, monkeypatch, ['A primeira frase.', 'Frase que a voz juntou. Segunda frase juntada.'])
    assert DM.fora_da_gravacao(u) == {'f3:1'}


def test_fora_da_gravacao_sem_medicao_nao_exclui(monkeypatch):
    monkeypatch.delenv(DM.ENV, raising=False)
    DM._CACHE.clear()
    assert DM.fora_da_gravacao({'f1:1': {'text': 'x'}}) == set()


def _need(mostrar, **kw):
    return {'id': 'n', 'necessidade': 'registro', 'mostrar': mostrar + ' | Frase factual: algo com avião. | Exigir evidência direta.', **kw}


def test_classifica_superficie_e_veta_objeto_ou_relacao():
    assert S.classificar(_need('Mostrar terreno montanhoso remoto do Tibete'))
    assert S.classificar(_need('Mostrar o relevo do planalto tibetano em imagem aérea ou de satélite'))
    # the factual sentence (after '|') never decides; objects/relations veto
    assert not S.classificar(_need('Mostrar montanhas nevadas vistas de um avião em voo'))
    assert not S.classificar(_need('Mostrar o aeroporto de Lhasa'))
    assert not S.classificar(_need('Mostrar paisagem do lago', papel_visual='comparacao'))
    assert not S.classificar({'necessidade': 'lacuna_explicativa', 'mostrar': 'terreno'})


def test_recorte_contido_alta_resolucao_preenche_vertical():
    q = S.recorte_contido({'bbox': [0, 0, 1, 1]}, (5184, 3456))
    assert q['height'] == 1920 and q['ampliacao'] <= S.MAX_AMPLIACAO and q['modo'] == 'superficie_contida_e409'


def test_recorte_contido_recusa_ampliacao_e_janela_fora_da_roi():
    # 1280x720: any 9:16/4:5 cover window would need > 1.25x upscale
    assert S.recorte_contido({'bbox': [0, 0, 1, 1]}, (1280, 720)) is None
    # a band ROI (lower 58%) cannot contain the full-height cover window
    assert S.recorte_contido({'bbox': [0, .415, 1, 1]}, (1438, 1080)) is None


def test_propor_recorte_foto_so_usa_superficie_com_sinalizacao():
    sha = 'a' * 64
    base = {'bbox': [0, 0, 1, 1], 'escala_origem': 'xy_0_1000', 'sha256': sha, 'revisao_id': 'r1'}
    midia = {'expected_sha256': sha}
    # without the planner's flag the existing rule (ROI must fit) is unchanged
    assert propor_recorte_foto({'photo_roi_candidate': base}, midia, (5184, 3456)) is None
    q = propor_recorte_foto({'photo_roi_candidate': {**base, 'superficie_divisivel': True}}, midia, (5184, 3456))
    assert q and q['height'] == 1920 and q['revisao_id'] == 'r1'
    # a different SHA never receives a crop
    assert propor_recorte_foto({'photo_roi_candidate': {**base, 'superficie_divisivel': True}}, {'expected_sha256': 'b' * 64}, (5184, 3456)) is None


def test_capacidade_vertical_por_metadados():
    assert DU.capacidade_vertical('image', 2000, 3000) == 'capaz'
    assert DU.capacidade_vertical('video', 720, 720) == 'parcial'  # 1.5x upscale
    assert DU.capacidade_vertical('image', 5184, 3456) == 'capaz'
    assert DU.capacidade_vertical('video', 1920, 1080) == 'parcial'
    assert DU.capacidade_vertical('video', 1280, 720) == 'incapaz'
    assert DU.capacidade_vertical('image', None, None) == 'desconhecida'


def test_beat_so_com_letterbox_conta_como_sem_lead():
    prop = {'beats': [{'id': 'b1', 'papel': 'gancho', 'rotas': ['video_real']},
                      {'id': 'b2', 'papel': 'mecanismo', 'rotas': ['foto_real']}]}
    nivel, det, _ = SP.beats(prop, {'b1': 30, 'b2': 12}, {'b1': 4, 'b2': 0})
    assert det['beats_reais_sem_lead'] == ['b2']
    # unknown vertical capacity never becomes zero
    nivel2, det2, _ = SP.beats(prop, {'b1': 30, 'b2': 12}, {})
    assert det2['beats_reais_sem_lead'] == [] and nivel2 == 'forte'


def test_interesse_wikipedia_resumo_e_desconhecido_nunca_zero():
    from src.v4 import interesse_wikipedia_e409 as IW
    r = IW.resumir({'en:A': [100_000, 120_000, 500_000], 'pt:A': [10_000, 10_000, 10_000]})
    assert r['interesse'] == 'forte' and r['pico_relativo'] > 3
    assert IW.resumir({'en:X': []})['interesse'] == 'desconhecida'
    assert IW.coletar(['en:X'], lambda u: (_ for _ in ()).throw(OSError()))['interesse'] == 'desconhecida'


def test_pretriagem_janela_vertical_desconta_faixas_embutidas():
    from src.v4.pretriagem_local_e409 import janela_vertical
    assert janela_vertical(1080, 1920, [0, 0, 1, 1])['viewport'] == '9:16'
    # 1920x1080 with useful content only in the central 50% width (embedded bars)
    q = janela_vertical(1920, 1080, [.25, 0, .75, 1])
    assert q['viewport'] in ('4:5', '1:1') and q['ampliacao'] <= 1.25
    assert janela_vertical(1280, 720, [0, 0, 1, 1])['viewport'] == 'integral'


def test_superficie_video_janela_contida_em_todos_os_pontos():
    rel = {'modo': 'relacao_observada', 'pontos': [
        {'at': 0.0, 'fonte_s': 0.5, 'elementos': [{'nome': 'Mar de Aral', 'bbox': [0.2, 0.0, 0.77, 1.0]}]},
        {'at': 1.9, 'fonte_s': 2.4, 'elementos': [{'nome': 'Mar de Aral', 'bbox': [0.2, 0.0, 0.77, 1.0]}]}]}
    q = S.recorte_video_contido(rel, (3840, 2160))
    assert q['layout'] == 'recorte_relacional_seguro' and 'documentary_viewport' not in q and q['ampliacao'] <= S.MAX_AMPLIACAO
    assert [p['at'] for p in q['framing_positions']] == [0.0, 1.9]
    # 1080p source: no sharp 9:16/4:5 window inside a 57%-wide region -> 1:1 or None, never upscale > 1.25
    q2 = S.recorte_video_contido(rel, (1920, 1080))
    assert q2 is None or q2['ampliacao'] <= S.MAX_AMPLIACAO
    assert S.recorte_video_contido({'modo': 'fonte_integral'}, (3840, 2160)) is None


def test_satelite_e_ponto_de_vista_nao_objeto():
    assert S.classificar(_need('Mostrar em movimento imagens reais de satélite do Mar de Aral recuando ao longo dos anos'))
    assert not S.classificar(_need('Mostrar navios enferrujados encalhados na areia do antigo leito do Mar de Aral'))



def test_superficie_video_veta_regioes_separadas_e_referente_instavel():
    def point(at, name, bbox):
        return {'at':at,'elementos':[{'nome':name,'bbox':bbox}]}
    a=point(0,'lago',[0,0,1,1])
    b=point(1,'lago',[0,0,1,1])
    assert S.recorte_video_contido({'modo':'relacao_observada','pontos':[a,b]},(3840,2160))
    assert S.recorte_video_contido({'modo':'relacao_observada','pontos':[a,point(1,'campo',[0,0,1,1])]},(3840,2160)) is None
    two={'at':1,'elementos':[{'nome':'lago','bbox':[0,0,.1,1]},{'nome':'lago 2','bbox':[.9,0,1,1]}]}
    assert S.recorte_video_contido({'modo':'relacao_observada','pontos':[a,two]},(3840,2160)) is None
    assert S.recorte_video_contido({'modo':'relacao_observada','pontos':[a]},(3840,2160)) is None
    assert not S.classificar(_need('Mostrar satélite sobre o oceano'))


def test_superficie_video_planejador_e_compositor_mesma_regra_e_sha():
    import pytest
    from src.v4.formatos.filme_editorial import resolver_video_documental_e409
    sha='a'*64
    contract={'modo':'relacao_observada','sha256_origem':sha,
              'inspecao':'Inspecao real dos dois pontos da mesma superficie da imagem.',
              'pontos':[{'at':at,'fonte_s':at,'elementos':[{'nome':'lago','bbox':[.2,0,.77,1]}]} for at in (0.,1.9)]}
    c={'type':'video','start':0,'end':2.,'source_in_seconds':0.,'video_zoom':1,'video_framing':contract}
    need=_need('Mostrar imagem real de satélite do lago')
    q=resolver_video_documental_e409(c,{'expected_sha256':sha},(3840,2160),necessidade=need,adaptativo=True)
    assert q['layout']=='recorte_relacional_seguro' and q.get('modo')=='superficie_contida_e409'
    with pytest.raises(ValueError,match='SHA'):
        resolver_video_documental_e409(c,{'expected_sha256':'b'*64},(3840,2160),necessidade=need,adaptativo=True)
    other=resolver_video_documental_e409(c,{'expected_sha256':sha},(3840,2160),necessidade=_need('Mostrar avião sobre lago'),adaptativo=True)
    assert other.get('modo')!='superficie_contida_e409'



def test_superficie_roi_nao_esconde_erro_de_tempo_posterior():
    import pytest
    from src.v4.formatos.filme_editorial import resolver_video_documental_e409
    sha='a'*64
    contract={'modo':'roi_observada','sha256_origem':sha,'inspecao':'Quadros reais de uma superficie revisada.',
       'pontos':[{'at':0.,'fonte_s':0.,'area_essencial':[0,0,1,1]},
                 {'at':1.9,'fonte_s':99.,'area_essencial':[0,0,1,1]}]}
    c={'type':'video','start':0,'end':2.,'source_in_seconds':0.,'video_zoom':1,'video_framing':contract}
    with pytest.raises(ValueError):
        resolver_video_documental_e409(c,{'expected_sha256':sha},(3840,2160),necessidade=_need('Mostrar terreno'),adaptativo=True)
