"""P06 — contrato temporal único Python↔TypeScript (quadros inteiros).

Incidente real: 224 quadros a 30 fps = 7.466666… s; o compilador serializava
round(t, 4) = 7.4667 > dur e o validador TS (`k.t > dur + 1e-6`) rejeitava a
cena com E202-STATE. Nenhuma tolerância foi ampliada: o lado Python passou a
emitir tempos derivados dos quadros.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from src.v4.formatos import cena_declarativa_e202 as CD
from src.v4.formatos import tempo_quadros_e405 as TQ

FX = json.loads(Path('tests/dados/e202_cena_sintetica.json').read_text(encoding='utf8'))
ICONES = Path('motor4/node_modules/@iconify-json/fluent-emoji-flat')
TS_CORE = Path('motor4/remotion/src/formatos/SceneGraphCoreE201.ts')
ESBUILD = Path('motor4/node_modules/.bin/esbuild')


def _duracoes(frames, nb):
    return [(frames // nb + (i < frames % nb)) / 30 for i in range(nb)]


@pytest.mark.parametrize('frames', [224, 90, 91, 239, 240, 7, 1000])
def test_quadros_ida_e_volta_exatos(frames):
    assert TQ.quadros(TQ.segundos(frames)) == frames
    assert TQ.segundos(frames) == frames / 30  # mesma operação do TS


def test_tempo_fora_do_quadro_e_rejeitado_sem_arredondar():
    with pytest.raises(ValueError, match='FORA-DO-QUADRO'):
        TQ.quadros(7.4667)
    with pytest.raises(ValueError):
        TQ.quadros(float('nan'))


def test_soma_de_beats_normalizada_para_quadros():
    partes = _duracoes(224, 3)
    assert TQ.duracao_exata(partes) == 224 / 30


@pytest.mark.parametrize('t,dur', [(7.46666666, 224 / 30), (224 / 30, 224 / 30), (7.4666669, 224 / 30), (0.0, 1.0), (0.3333333333, 1.0)])
def test_serializacao_nunca_ultrapassa_a_duracao(t, dur):
    v = TQ.serializar(t, dur)
    assert 0 <= v <= dur


@pytest.mark.skipif(not ICONES.is_dir(), reason='npm ci --prefix motor4 ausente (pacote de ícones)')
@pytest.mark.parametrize('frames', [224, 239, 91, 150])
def test_compilador_produz_cena_aceita_pelo_contrato_ts(frames):
    cena = FX['plano']['cenas'][0]
    nb = len(cena['beats'])
    sg = CD.compilar(cena, _duracoes(frames, nb), FX['caso']['fatos'], None, 'x')['scene_graph']
    assert TQ.validar_estados_ts(sg, frames) == []
    finais = {a['states'][-1]['t'] for a in sg['actors']}
    assert max(finais) <= frames / 30
    assert sg['camera'][-1]['t'] == frames / 30


@pytest.mark.skipif(not (ICONES.is_dir() and ESBUILD.is_file() and shutil.which('node')), reason='node/esbuild ausentes')
def test_validador_typescript_real_aceita_224_quadros(tmp_path):
    """Executa o validateSceneV2 real (transpilado), não apenas o espelho Python."""
    cena = FX['plano']['cenas'][0]
    sg = CD.compilar(cena, _duracoes(224, len(cena['beats'])), FX['caso']['fatos'], None, 'x')['scene_graph']
    (tmp_path / 'g.json').write_text(json.dumps(sg))
    bundle = tmp_path / 'core.mjs'
    subprocess.run([str(ESBUILD), str(TS_CORE), '--bundle', '--format=esm', '--platform=node', f'--outfile={bundle}'], check=True, capture_output=True)
    script = tmp_path / 'run.mjs'
    script.write_text(
        "import {validateSceneV2} from './core.mjs';import fs from 'fs';"
        "const g=JSON.parse(fs.readFileSync(new URL('./g.json',import.meta.url)));"
        "validateSceneV2(g,224/30);console.log('OK');")
    out = subprocess.run(['node', str(script)], capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.strip() == 'OK', out.stderr[-400:]
