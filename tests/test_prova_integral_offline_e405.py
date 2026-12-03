"""Prova integral OFFLINE >= 60 s pela rota canônica (render Remotion REAL).

Simulados apenas: revisão de visão (IA), voz (áudio sintético SEM fala) e API
do Telegram. Não é homologação editorial."""
import json
import os
import shutil
from pathlib import Path

import pytest

from src.v4 import operacao_e405 as OP

REPO = Path(__file__).resolve().parents[1]
CHROME = next((c for c in ('/usr/bin/google-chrome', '/usr/bin/chromium') if Path(c).exists()), None)
pytestmark = pytest.mark.skipif(not (CHROME and (REPO / 'motor4/node_modules/remotion').is_dir() and shutil.which('ffmpeg')), reason='Chrome/Remotion/FFmpeg ausentes')


def test_prova_integral_60s_render_real_retomada_e_entrega_simulada(tmp_path, monkeypatch):
    from scripts.prova_integral_offline_e405 import executar
    root = REPO / 'stage_documental' / 'prova'
    shutil.rmtree(root, ignore_errors=True)
    cofre = tmp_path / 'cofre'
    cwd = os.getcwd()
    try:
        o = executar(str(REPO), str(cofre))
    finally:
        os.chdir(cwd)
    assert [s for _, s in o.execucoes] == ['EXECUTADA'] * 8
    qa = json.loads((root / 'qa.json').read_text())
    assert qa['duration'] >= 60 and qa['has_audio'] and (qa['width'], qa['height']) == (540, 960)
    assert abs(qa['probe_duration'] - qa['duration']) < 0.15
    det = json.loads((root / 'qa-deterministico.json').read_text())
    assert det['status'] == 'PASS' and det['decoded_frames'] >= 1800 and det['video_sha256'] == qa['video_sha256']
    assert json.loads((root / 'aderencia-cenas.json').read_text())['status'] != 'FAIL'
    assert json.loads((root / 'sincronia-afirmacoes.json').read_text())['status'] == 'SINCRONIZADO'
    film_sha = qa['video_sha256']
    # Perda completa do diretório local: recuperação só pelos objetos persistidos, sem re-render.
    shutil.rmtree(root)
    try:
        o2 = executar(str(REPO), str(cofre))
    finally:
        os.chdir(cwd)
    assert [s for _, s in o2.execucoes] == ['REUTILIZADA'] * 8
    assert json.loads((root / 'qa.json').read_text())['video_sha256'] == film_sha
    # Entrega privada simulada (API externa indisponível) pelo código real de entrega.
    from scripts import documentario_telegram as D
    from src.v4 import entrega_estado_e405 as EE, orcamento_visao as O
    calls = []
    monkeypatch.setattr(D, 'verificar_video', lambda *a: None)
    monkeypatch.setattr(D.T, 'chat_autorizado', lambda: ('123', {'tipo': 'private'}))
    monkeypatch.setattr(D.T, '_caber', lambda p: p)
    monkeypatch.setattr(D.T, '_api', lambda *a, **k: calls.append(1) or {'message_id': 1, 'video': {'file_id': 'x'}})
    v = D.sha(root / 'filme.mp4'); d = EE.destino_sha('123'); k = EE.chave(v, d)
    r = D.entregar(root, 'Dois canais que encurtam o planeta', livro=EE.Livro(O.ArmazemLocal(tmp_path / 'entregas' / f'{k}.json'), k, v, d))
    assert r['enviado'] and r['publicado'] is False and len(calls) == 1
    with pytest.raises(OP.OperacaoBloqueada, match='PUBLICACAO'):
        OP.Orquestrador(root).etapa('publicar', lambda: pytest.fail('publicou'), publicacao=True)
