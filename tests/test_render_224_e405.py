"""P06 (2ª rodada) — render Remotion REAL de cena declarativa de 224 quadros a 30 fps."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from src.v4.formatos import cena_declarativa_e202 as CD
from scripts.qa_deterministico_e405 import decodificar

CHROME = next((c for c in ('/usr/bin/google-chrome', '/usr/bin/chromium') if Path(c).exists()), None)
pytestmark = pytest.mark.skipif(not (CHROME and Path('motor4/node_modules/remotion').is_dir() and shutil.which('ffprobe')), reason='Chrome/Remotion/FFmpeg ausentes')


def test_cena_224_quadros_renderizada_aceita_e_animada(tmp_path):
    fx = json.loads(Path('tests/dados/e202_cena_sintetica.json').read_text())
    cena = fx['plano']['cenas'][0]; nb = len(cena['beats'])
    sg = CD.compilar(cena, [(224 // nb + (i < 224 % nb)) / 30 for i in range(nb)], fx['caso']['fatos'], None, 'x')['scene_graph']
    props = tmp_path / 'p.json'; props.write_text(json.dumps({'graph': sg, 'frames': 224, 'source': 'https://example.org/fonte'}))
    out = tmp_path / 'c.mp4'
    subprocess.run(['npx', '--no-install', 'remotion', 'render', 'remotion/src/e405-clean-graph-index.tsx', 'CleanSceneGraphE405', str(out),
                    f'--props={props}', '--codec=h264', '--crf=20', '--concurrency=2', '--public-dir=remotion/public', '--log=error'],
                   cwd='motor4', check=True, timeout=900, env={**os.environ, 'REMOTION_CHROME': CHROME})
    q = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_entries',
                                            'stream=nb_read_frames,width,height,r_frame_rate:format=duration', '-of', 'json', str(out)]))
    s = q['streams'][0]
    assert int(s['nb_read_frames']) == 224 and (s['width'], s['height']) == (1080, 1920) and s['r_frame_rate'] == '30/1'
    assert abs(float(q['format']['duration']) - 224 / 30) < 0.01
    fr = decodificar(out).astype(np.int16)
    palco = fr[:, 22:70, :]  # stage area of the clean graph (450..1350 px of 1920)
    diff = np.abs(palco[1:] - palco[:-1]).mean(axis=(1, 2))
    assert (diff > 0.05).sum() > 60          # the animation actually moves (no frozen scene)
    assert palco[-1].max() > 40              # last frame still shows the scene (action concluded, not black)
