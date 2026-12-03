"""P08 — originais maiores que o antigo teto de 40 MB entram no checkpoint.

Incidente real: um vídeo de ~45,4 MB revisado não foi recuperado porque
`MAX_TOTAL=40_000_000` impedia o pacote. O original agora é segmentado em
partes planas com SHA por parte e verificação integral ao remontar.
"""
import os
import shutil
import zipfile

import pytest

from src.v3 import pacote_biblioteca as P
from src.v3.biblioteca import Biblioteca

TAMANHO_INCIDENTE = 45_400_000


def _grande(tmp_path, n=TAMANHO_INCIDENTE):
    f = tmp_path / 'clip.mp4'
    with f.open('wb') as out:
        out.write(os.urandom(n))
    return f


def _exportar(tmp_path, f):
    b = Biblioteca(tmp_path / 'a.db', tmp_path / 'a')
    r = b.ingerir(f, {'titulo': 'Example estuary', 'url': 'https://example.org/clip.mp4'})
    pack = tmp_path / 'pack'
    idx = P.exportar(b, [r['id']], pack, incluir_analises_privadas=True)
    b.fechar()
    return r, pack, idx


def test_original_de_45mb_e_empacotado_e_restaurado_byte_a_byte(tmp_path):
    f = _grande(tmp_path)
    r, pack, idx = _exportar(tmp_path, f)
    e = idx['arquivos'][0]
    assert e['bytes'] == TAMANHO_INCIDENTE and len(e['partes']) == 2
    assert all(x['bytes'] <= P.PARTE_MAX for x in e['partes'])
    z = shutil.make_archive(str(tmp_path / r['id']), 'zip', root_dir=pack)
    dest = P.extrair_checkpoint(z, tmp_path / 'x', expected_sha256=P.sha(z))
    c, rep = P.restaurar(dest, db=tmp_path / 'b.db', armazem=tmp_path / 'b')
    try:
        restored = c.caminho(r['sha256'], '.mp4')
        assert rep['originais_restaurados'] == 1 and rep['bytes_restaurados'] == TAMANHO_INCIDENTE
        assert P.sha(restored) == P.sha(f) == r['sha256']
    finally:
        c.fechar()


def test_parte_corrompida_ou_ausente_e_recusada(tmp_path, monkeypatch):
    monkeypatch.setattr(P, 'PARTE_MAX', 1000)
    f = _grande(tmp_path, 3500)
    _, pack, idx = _exportar(tmp_path, f)
    assert len(idx['arquivos'][0]['partes']) == 4
    p1 = pack / idx['arquivos'][0]['partes'][1]['arquivo']
    data = bytearray(p1.read_bytes()); data[0] ^= 1; p1.write_bytes(bytes(data))
    with pytest.raises(ValueError, match='E250-BYTES'):
        P.restaurar(pack, db=tmp_path / 'b.db', armazem=tmp_path / 'b')
    p1.unlink()
    with pytest.raises(ValueError, match='E250-BYTES'):
        P.restaurar(pack, db=tmp_path / 'c.db', armazem=tmp_path / 'c')


def test_partes_reordenadas_no_indice_sao_recusadas(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(P, 'PARTE_MAX', 1000)
    f = _grande(tmp_path, 2500)
    _, pack, idx = _exportar(tmp_path, f)
    idx['arquivos'][0]['partes'].reverse()
    (pack / 'index.json').write_text(json.dumps(idx))
    with pytest.raises(ValueError, match='E250-PARTES'):
        P.restaurar(pack, db=tmp_path / 'b.db', armazem=tmp_path / 'b')


def test_pacote_legado_sem_partes_continua_valido(tmp_path):
    f = _grande(tmp_path, 5000)
    r, pack, idx = _exportar(tmp_path, f)
    assert 'partes' not in idx['arquivos'][0]
    c, rep = P.restaurar(pack, db=tmp_path / 'b.db', armazem=tmp_path / 'b')
    c.fechar()
    assert rep['bytes_restaurados'] == 5000


def test_zip_com_nome_de_parte_fora_do_contrato_e_recusado(tmp_path):
    z = tmp_path / 'm.zip'
    with zipfile.ZipFile(z, 'w') as w:
        w.writestr('index.json', '{}'); w.writestr('manifesto.jsonl', '')
        w.writestr('../' + 'a' * 64 + '.mp4.parte-000', b'x')
    with pytest.raises(ValueError, match='E259-ZIP-NOME'):
        P.extrair_checkpoint(z, tmp_path / 'd', expected_sha256=P.sha(z))
