"""E406 regression of run 48217051173 (jubartes): plan applied, real voice
61.79 s, blocked by SINCRONIA_POR_AFIRMACAO_INCOMPLETA in chapters f3 and f5.
Planning reproduced EXACTLY from the run's sanitized table (chapter limits
equal the recorded replanejamento-temporal.json); speech boundaries and claim
starts are the MEASURED values printed by the read-only replay 48227265868."""
import json
from pathlib import Path

from src.v4.formatos import simulacao_tabela_e406 as S, replanejamento_temporal_e405 as RT

T = json.loads(Path('tests/dados/tabela_planejamento_jubartes_48217051173.json').read_text())
ENDS = [134, 284, 606, 864, 1027, 1130, 1491, 1653, 1753, 1854]
INICIOS = {3: 703, 6: 1255}
LIMITES_REGISTRADOS = [(126, 238), (104, 187), (316, 326), (312, 342), (176, 176), (104, 191), (250, 424), (129, 129), (104, 114), (42, 114)]


def cenario():
    novo, chosen, _, a = S.simular(T, 'jubartes')
    starts = [0] + ENDS[:-1]
    words = []
    for k, ch in enumerate(novo['chapters']):
        words += [{'w': w, 's': (starts[k] + 2 + i) / 30} for i, w in enumerate(ch['claims'][0]['text'].split()[:2])]
        if k in INICIOS:
            words += [{'w': w, 's': (INICIOS[k] + i) / 30} for i, w in enumerate(ch['claims'][1]['text'].split()[:2])]
    return novo, chosen, words, a


def test_reproduz_o_plano_e_a_falha_reais():
    novo, chosen, words, a = cenario()
    assert a['applied'] and [RT._limites(chosen, ch['needs']) for ch in novo['chapters']] == LIMITES_REGISTRADOS
    adj, rep = RT.fronteiras_capitulos(novo, chosen, ENDS)
    assert adj == [134, 254, 570, 882, 1058, 1162, 1520, 1649, 1753, 1854]          # recorded fronteiras_imagem
    _, sync = RT.subdivisoes_por_afirmacao(novo, chosen, ENDS, words, imagem_ends=adj)
    assert sync['capitulos_sem_sincronia'] == ['f3', 'f5']


def test_um_plano_a_menos_na_frase_rapida_sincroniza_o_filme_inteiro_sem_esticar():
    novo, chosen, words, _ = cenario()
    tri = {n['id']: n for n in novo['necessidades']}
    c2, red = RT.reduzir_planos_para_sincronia(novo, chosen, ENDS, words, tri=tri, max_fracao_reconstrucao=.35)
    assert red['status'] == 'SINCRONIZADO' and red['esticar_ou_congelar'] is False and red['narracao_preservada'] is True
    assert red['reducoes'] == [{'capitulo': 'f3', 'afirmacao': 'f3:2', 'plano_retirado': 'n3_3'}]   # the brief's primary picture stays
    ends, subs, rep = RT.sincronia_conjunta(c2, chosen, ENDS, words)
    assert ends[-1] == ENDS[-1] and rep['status'] == 'SINCRONIZADO'
    # every segment within its reviewed [min, cap]; claim starts within 0.5 s of the spoken claim
    for k, gs in subs.items():
        ini = ([0] + ends[:-1])[k]
        for j, (needs, fim) in enumerate(gs):
            lo, hi = RT._limites(chosen, needs)
            assert lo <= fim - ini <= hi
            if j:
                assert abs(ini - INICIOS[k]) <= RT.MAX_DESVIO_AFIRMACAO
            ini = fim
    # texts untouched; each claim still has picture; motion claim keeps a video
    assert all(cl['needs'] for ch in c2['chapters'] for cl in ch['claims'])
    f32 = next(cl for ch in c2['chapters'] for cl in ch['claims'] if cl['unit'] == 'f3:2')
    assert f32['needs'] == ['n3_2'] and chosen['n3_2']['kind'] == 'video'


def test_sem_subconjunto_valido_nao_inventa_sincronia():
    novo, chosen, words, _ = cenario()
    ends = list(ENDS); ends[3] = 700          # f3 spoken absurdly fast: nothing reviewed fits
    c2, red = RT.reduzir_planos_para_sincronia(novo, chosen, ends, words, tri={n['id']: n for n in novo['necessidades']})
    assert c2 is None and red['status'] == 'SEM_SUBCONJUNTO_SINCRONIZAVEL'


def test_run_48228643950_fusao_de_afirmacoes_do_mesmo_fato_nao_central():
    """Second real take (voice 66.72 s): f6:2 was spoken in 4.4 s; its only
    reviewed shots give 3.47-3.8 s (one) or 6.9-7.6 s (two): no subset fits.
    The two claims of the calves' fact (not central) are voiced over their
    joined shots; core claims keep per-claim sync."""
    t = json.loads(Path('tests/dados/tabela_planejamento_jubartes_48228643950.json').read_text())
    ends = [133, 283, 615, 897, 1071, 1174, 1539, 1694, 1797, 2002]
    ini = {3: 722, 6: 1300, 9: 1870}
    novo, chosen, _, _ = S.simular(t, 'jubartes')
    starts = [0] + ends[:-1]; words = []
    for k, ch in enumerate(novo['chapters']):
        words += [{'w': w, 's': (starts[k] + 2 + i) / 30} for i, w in enumerate(ch['claims'][0]['text'].split()[:2])]
        if k in ini:
            words += [{'w': w, 's': (ini[k] + i) / 30} for i, w in enumerate(ch['claims'][1]['text'].split()[:2])]
    adj, _ = RT.fronteiras_capitulos(novo, chosen, ends)
    assert adj == [133, 266, 582, 894, 1070, 1174, 1564, 1693, 1797, 2002]       # recorded fronteiras_imagem
    _, sync = RT.subdivisoes_por_afirmacao(novo, chosen, ends, words, imagem_ends=adj)
    assert sync['capitulos_sem_sincronia'] == ['f3', 'f5', 'f6']
    nucleo = novo['editorial_asset_first']['core_units']
    c2, red = RT.reduzir_planos_para_sincronia(novo, chosen, ends, words, tri={n['id']: n for n in novo['necessidades']},
                                               max_fracao_reconstrucao=.35, nucleo=nucleo)
    assert red['status'] == 'SINCRONIZADO' and red['reducoes'] == [{'capitulo': 'f6', 'afirmacao': 'f6:1', 'fundida_com': 'f6:2'}]
    f6 = c2['chapters'][-1]['claims']
    assert len(f6) == 1 and f6[0]['units'] == ['f6:1', 'f6:2'] and f6[0]['needs'] == ['dyn-f6-1', 'n6_3']
    # central claims are never fused
    assert all(len(cl.get('units') or [cl['unit']]) == 1 or not set(cl['units']) & set(nucleo) for ch in c2['chapters'] for cl in ch['claims'])
    from src.v4 import verificacao_factual_e405 as VF, contratos_editoriais_e405 as CE
    vf = {'afirmacoes': [{'id': f['id'], 'texto': f['descricao'], 'estado_verificacao': CE.VERIFICADA} for f in S.caso_da_pauta('jubartes')['fatos']]}
    assert VF.fala_verificada(c2, {'triagem': novo['necessidades']}, vf) == []


def test_medidor_de_movimento_nao_dilui_fonte_vertical_com_barras(tmp_path):
    """Run 48233826574: a vertical source was letterboxed into the 160x90 box,
    so ~70% of the measured pixels were constant bars. Same thresholds; the
    measure now keeps the aspect ratio without padding."""
    import subprocess
    from src.v4.formatos import fiscal_progressao as FP
    v = tmp_path / 'v.mp4'
    # a single bar moving across a vertical frame, small relative to a 16:9 box
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=black:s=1080x1920:r=30:d=6', '-f', 'lavfi', '-i', 'color=c=white:s=180x1920:r=30:d=6',
                    '-filter_complex', "[0][1]overlay=x='mod(t*300,900)':y=0", '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(v)], check=True)
    g = FP.diagnosticar_janela_video(v, 0.0, 6.0)
    assert g['medida']['largura'] < 160 and g['status'] == 'SEM_ALERTA_PIXEL'
    estatico = tmp_path / 'e.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=gray:s=1080x1920:r=30:d=6', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(estatico)], check=True)
    assert FP.diagnosticar_janela_video(estatico, 0.0, 6.0)['status'] == 'REVISAR_CENA_QUASE_ESTATICA'
    assert FP.diagnosticar_nativo(estatico, 6.0)['status'] == 'REVISAR_CENA_QUASE_ESTATICA'
