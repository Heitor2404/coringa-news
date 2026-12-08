"""E406: declared originals re-verified and seeded once, deduplicated by SHA."""
import hashlib
import json
import shutil
import subprocess

import pytest

from src.v4 import semeadura_originais_e406 as S

pytestmark = pytest.mark.skipif(not shutil.which('ffmpeg'), reason='FFmpeg ausente')


def _video(tmp_path, nome='original.mp4', cor='blue'):
    p = tmp_path / nome
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'testsrc2=size=1280x720:rate=30:duration=5', '-vf', f'drawbox=c={cor}@0.5:t=fill',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(p)], check=True)
    return p


def _recibo(p, **mudar):
    raw = p.read_bytes()
    ind = {'file_id': 33933944, 'article_id': 19095035, 'doi': '10.3389/fmars.2022.747788.s001', 'authors': ['A. Autora', 'B. Autor'],
           'name': 'Video 1.mp4', 'title': 'Evidence for feeding by marine animals - Video 1', 'description': 'Supplementary video.',
           'metadata_sha256': 'c' * 64, 'license_url': 'https://creativecommons.org/licenses/by/4.0/', 'bytes': len(raw),
           'md5': hashlib.md5(raw).hexdigest(), 'url': 'https://ndownloader.figshare.com/files/33933944', 'publish': False, 'coverage_credit': False}
    ind.update(mudar)
    return {'supplement': 'Video 1', 'individual_receipt': ind, 'sha256': hashlib.sha256(raw).hexdigest(), 'duration_s': 5.0,
            'publish': False, 'coverage_credit': False, 'rights_approved': False}


def test_original_declarado_e_inserido_uma_vez_sem_origem(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    v = _video(tmp_path)
    dst = tmp_path / 'aquisicao-persistente'
    r1 = S.inserir_no_diario(dst, v, _recibo(v), tmp_path / 'w1')
    assert r1['status'] == 'INSERIDO_SEM_APROVACAO' and r1['origem_requisicoes'] == 0 and r1['licenca'] == 'CC BY 4.0'
    idx = json.loads((dst / 'pacotes' / r1['pacote'] / 'index.json').read_text())
    assert [a['sha256'] for a in idx['arquivos']] == [r1['sha256']]
    # Same bytes again (any name, any request): deduplicated by content.
    copia = tmp_path / 'outro-nome.mp4'; shutil.copyfile(v, copia)
    r2 = S.inserir_no_diario(dst, copia, _recibo(copia), tmp_path / 'w2')
    assert r2 == {'status': 'JA_PRESENTE_NO_ACERVO', 'sha256': r1['sha256'], 'pacote': r1['pacote'], 'origem_requisicoes': 0}
    assert len(list((dst / 'pacotes').iterdir())) == 1


@pytest.mark.parametrize('mudar,erro', [
    ({'license_url': 'https://creativecommons.org/licenses/by-nc/4.0/'}, 'E406-LICENCA-INDIVIDUAL-INCOMPATIVEL'),
    ({'authors': []}, 'E406-AUTORIA-AUSENTE'),
    ({'md5': '0' * 32}, 'E406-ORIGINAL-DIVERGENTE'),
])
def test_recibo_ou_bytes_divergentes_nao_entram(tmp_path, monkeypatch, mudar, erro):
    monkeypatch.chdir(tmp_path)
    v = _video(tmp_path)
    with pytest.raises(ValueError, match=erro):
        S.inserir_no_diario(tmp_path / 'aq', v, _recibo(v, **mudar), tmp_path / 'w')
    assert not (tmp_path / 'aq' / 'pacotes').exists()
