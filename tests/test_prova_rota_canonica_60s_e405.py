"""Prova integral OFFLINE >= 60 s PELA ROTA CANÔNICA compartilhada com o E254
(3ª rodada). O diretor decide a mídia a partir de um catálogo com duplicatas,
mídia sem licença e imagem abaixo da resolução; o planejador global seleciona;
render Remotion REAL; perda total; invalidação da composição e re-render com
os originais recuperados. Simulados: provedores/visão (anotações), narração
(áudio SINTÉTICO sem voz). Não é homologação editorial."""
import json
import shutil
from pathlib import Path

import pytest

from src.v4 import rota_canonica_e405 as R

REPO = Path(__file__).resolve().parents[1]
CHROME = next((c for c in ('/usr/bin/google-chrome', '/usr/bin/chromium') if Path(c).exists()), None)
pytestmark = pytest.mark.skipif(not (CHROME and (REPO / 'motor4/node_modules/remotion').is_dir() and shutil.which('ffmpeg')), reason='Chrome/Remotion/FFmpeg ausentes')


def test_prova_60s_rota_canonica_render_real_perda_total_e_rerender(tmp_path):
    raiz = REPO / 'stage_documental' / 'prova_rota_canonica'
    shutil.rmtree(raiz, ignore_errors=True)
    cofre = tmp_path / 'cofre'
    perfil = R.PerfilOffline(REPO / 'benchmarks/e405/casos_contrastantes/prova_60s_canais.json')
    o = R.executar(raiz, perfil, cofre=cofre)
    assert all(s == 'EXECUTADA' for _, s in o.execucoes) and len(o.execucoes) == 10
    qa = json.loads((raiz / 'qa.json').read_text())
    assert qa['duration'] >= 60 and qa['has_audio'] and (qa['width'], qa['height']) == (540, 960) and abs(qa['probe_duration'] - qa['duration']) < .15
    det = json.loads((raiz / 'qa-deterministico.json').read_text())
    assert det['status'] == 'PASS' and det['video_sha256'] == qa['video_sha256']
    assert json.loads((raiz / 'aderencia-cenas.json').read_text())['status'] != 'FAIL'
    assert json.loads((raiz / 'sincronia-afirmacoes.json').read_text())['status'] == 'SINCRONIZADO'
    film, props = qa['video_sha256'], qa['props_sha256']
    shutil.rmtree(raiz)                                   # perda total depois do render
    o2 = R.executar(raiz, perfil, cofre=cofre)
    assert all(s == 'REUTILIZADA' for _, s in o2.execucoes)
    assert json.loads((raiz / 'qa.json').read_text())['video_sha256'] == film
    (raiz / 'filme.mp4').unlink()                         # invalidação seletiva da composição
    o3 = R.executar(raiz, perfil, cofre=cofre)
    st = dict(o3.execucoes)
    assert st['direcao'] == st['planejamento_temporal'] == 'REUTILIZADA' and st['composicao'] == 'EXECUTADA'
    from src.v3.pacote_biblioteca import sha
    novo = sha(raiz / 'filme.mp4')
    # o fiscal só é refeito se o re-render mudou os bytes (render determinístico no runner: reutilizado com o mesmo SHA)
    assert st['fiscalizacao'] == ('REUTILIZADA' if novo == film else 'EXECUTADA')
    assert json.loads((raiz / 'qa.json').read_text())['video_sha256'] == novo
    qa3 = json.loads((raiz / 'qa.json').read_text())
    # re-render a partir dos originais recuperados: mesma composição (props idênticas), filme novo aprovado
    # (os bytes do MP4 não são garantidamente idênticos entre renders do Remotion)
    assert qa3['props_sha256'] == props and qa3['duration'] == qa['duration']
    assert json.loads((raiz / 'qa-deterministico.json').read_text())['status'] == 'PASS'
