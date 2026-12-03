"""P19 — fiscalização determinística de todos os quadros decodificados (render real via FFmpeg)."""
import json
import shutil
import subprocess

import pytest

from scripts import qa_deterministico_e405 as Q

pytestmark = pytest.mark.skipif(not shutil.which('ffmpeg'), reason='ffmpeg ausente')


def _render(path, filtros, dur):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', filtros, '-t', str(dur), '-r', '30', '-pix_fmt', 'yuv420p',
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', str(path)], check=True)


def _concat(tmp_path, partes):
    lst = tmp_path / 'l.txt'
    lst.write_text(''.join(f"file '{p}'\n" for p in partes))
    out = tmp_path / 'filme.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(lst), '-c', 'copy', str(out)], check=True)
    return out


def _props(shots, dur):
    return {'duracao': dur, 'shots': [{'id': i, 'type': t, 'start': a, 'end': b} for i, t, a, b in shots]}


def test_filme_limpo_passa_e_registra_momentos(tmp_path):
    a, b = tmp_path / 'a.mp4', tmp_path / 'b.mp4'
    _render(a, 'testsrc2=size=108x192:rate=30', 2)
    _render(b, 'mandelbrot=size=108x192:rate=30', 2)
    v = _concat(tmp_path, [a, b])
    r = Q.analisar(Q.decodificar(v), _props([('s1', 'video', 0, 2), ('s2', 'video', 2, 4)], 4))
    assert r['status'] == 'PASS' and r['decoded_frames'] == 120 and r['ai_used'] is False
    assert len(r['shots']) == 2 and all(0 <= s['momento_mais_ativo_s'] < 4 for s in r['shots'])
    assert not [w for w in r['warnings'] if w['shot'] == 's2']  # corte real detectado


def test_quadros_pretos_entre_amostras_sao_detectados(tmp_path):
    """As amostras fixas (15/50/85 %) de uma cena 0–4 s caem em 0,6/2,0/3,4 s; o buraco preto em 1,0–1,3 s escapava."""
    a, k, c = tmp_path / 'a.mp4', tmp_path / 'k.mp4', tmp_path / 'c.mp4'
    _render(a, 'testsrc2=size=108x192:rate=30', 1)
    _render(k, 'color=black:size=108x192:rate=30', 0.3)
    _render(c, 'testsrc2=size=108x192:rate=30', 2.7)
    v = _concat(tmp_path, [a, k, c])
    r = Q.analisar(Q.decodificar(v), _props([('s1', 'video', 0, 4)], 4))
    assert r['status'] == 'FAIL'
    e = next(x for x in r['errors'] if x['rule'] == 'QUADROS_PRETOS')
    assert e['shot'] == 's1' and 0.9 <= e['start_s'] <= 1.1


def test_video_congelado_e_detectado_mas_foto_estatica_nao(tmp_path):
    a, f = tmp_path / 'a.mp4', tmp_path / 'f.mp4'
    _render(a, 'testsrc2=size=108x192:rate=30', 1)
    _render(f, 'smptebars=size=108x192:rate=30', 2)  # quadro idêntico repetido (vídeo congelado)
    v = _concat(tmp_path, [a, f])
    fr = Q.decodificar(v)
    r = Q.analisar(fr, _props([('s1', 'video', 0, 1), ('s2', 'video', 1, 3)], 3))
    assert any(x['rule'] == 'VIDEO_CONGELADO' and x['shot'] == 's2' for x in r['errors'])
    r2 = Q.analisar(fr, _props([('s1', 'video', 0, 1), ('s2', 'photo', 1, 3)], 3))
    assert r2['status'] == 'PASS'


def test_duracao_divergente_reprova(tmp_path):
    a = tmp_path / 'a.mp4'
    _render(a, 'testsrc2=size=108x192:rate=30', 2)
    r = Q.analisar(Q.decodificar(a), _props([('s1', 'video', 0, 3)], 3))
    assert any(x['rule'] == 'DURACAO_DIVERGENTE' for x in r['errors'])


def test_main_vincula_sha_e_atualiza_qa(tmp_path):
    a = tmp_path / 'filme.mp4'
    _render(a, 'testsrc2=size=108x192:rate=30', 2)
    (tmp_path / 'props.json').write_text(json.dumps(_props([('s1', 'video', 0, 2)], 2)))
    (tmp_path / 'qa.json').write_text('{}')
    import sys
    sys.argv = ['x', str(tmp_path)]
    Q.main()
    qa = json.loads((tmp_path / 'qa.json').read_text())
    rep = json.loads((tmp_path / 'qa-deterministico.json').read_text())
    assert qa['deterministic_status'] == 'PASS' and rep['video_sha256'] == Q.sha(a) and qa['deterministic_sha256'] == Q.sha(tmp_path / 'qa-deterministico.json')
