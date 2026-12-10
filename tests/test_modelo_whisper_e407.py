"""E407 §834-ART: manifesto estrito do modelo Whisper fixado."""
import json

import pytest

from scripts import modelo_whisper_e407 as MW


def _pasta(tmp_path, **kw):
    d = tmp_path / 'm'
    d.mkdir()
    arq = {}
    for n in MW.ARQUIVOS:
        (d / n).write_bytes(n.encode() * 3)
        arq[n] = {'sha256': MW.sha(d / n), 'bytes': (d / n).stat().st_size}
    m = {'schema': MW.SCHEMA, 'repo': MW.REPO_HF, 'licenca': 'MIT', 'revisao': 'a' * 40, 'arquivos': arq, **kw}
    (d / MW.MANIFESTO).write_text(json.dumps(m))
    return d, m


def test_copia_integra_aceita_e_revisao_nao_aprovada_rejeitada(tmp_path):
    d, m = _pasta(tmp_path)
    assert MW.conferir(d, None) == m
    with pytest.raises(MW.ModeloInvalido, match='REVISAO-NAO-APROVADA'):
        MW.conferir(d, 'b' * 40)


@pytest.mark.parametrize('estrago,erro', [
    (lambda d, m: (d / 'model.bin').write_bytes(b'x'), 'CORROMPIDO'),
    (lambda d, m: (d / 'extra.bin').write_bytes(b'x'), 'EXTRAS'),
    (lambda d, m: (d / MW.MANIFESTO).write_text(json.dumps({**m, 'arquivos': {}})), 'CONJUNTO'),
    (lambda d, m: (d / MW.MANIFESTO).write_text(json.dumps({**m, 'repo': 'outro/modelo'})), 'PROCEDENCIA'),
    (lambda d, m: (d / MW.MANIFESTO).write_text(json.dumps({**m, 'revisao': 'main'})), 'REVISAO-INVALIDA'),
])
def test_copia_divergente_e_rejeitada_explicitamente(tmp_path, estrago, erro):
    d, m = _pasta(tmp_path)
    estrago(d, m)
    with pytest.raises(MW.ModeloInvalido, match=erro):
        MW.conferir(d, None)


def test_modo_fixado_nunca_cai_para_o_hub(tmp_path, monkeypatch):
    from src import voz
    monkeypatch.setattr(MW, 'BASE', tmp_path / 'vazio')
    monkeypatch.setenv('CORINGA_WHISPER_FIXADO', 'exigir')
    voz._FIXADO.clear()
    with pytest.raises(MW.ModeloInvalido, match='FIXADO-AUSENTE'):
        voz._modelo_fixado()
    voz._FIXADO.clear()
