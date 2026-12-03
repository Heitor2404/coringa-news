"""NOAA (P15): contrato de integração OFFLINE do adaptador do diretor.

Sem rede nesta sessão (proxy recusa oceanexplorer.noaa.gov). O HTML abaixo é
SINTÉTICO, no formato que o código existente (galerias_oficiais_e356) espera;
valida a integração e a classificação de falhas, não o host real."""
import pytest

from src.v4 import provedores_reais_e405 as PR
from src.v4.diretor_editorial_e405 import FalhaProvedor

BUSCA = b'''<html><body><form method="get" action="/multimedia/"><label for="k">Keyword</label><input id="k" name="keys"></form>
<div class="card"><h3>Humpback whale bubble net feeding video</h3><p>video of humpback whales</p><a href="/multimedia/bubble-net/">Watch Video</a></div>
<div class="card"><h3>Humpback whale page without download video</h3><p>video humpback</p><a href="/multimedia/sem-arquivo/">Watch Video</a></div>
</body></html>'''
COM = b'''<html><body><p>Credit:</p><p>NOAA Ocean Exploration, Gulf of Maine 2026</p>
<a href="https://archive.oceanexplorer.noaa.gov/media/bubble.mp4">Download high resolution version (12 MB)</a></body></html>'''
SEM = b'''<html><body><p>Credit:</p><p>NOAA Ocean Exploration</p><p>Streaming only.</p></body></html>'''


class T:
    def __init__(self, falhar=None):
        self.falhar, self.urls = falhar, []

    def get(self, url, hosts, lim, **k):
        self.urls.append(url)
        if self.falhar:
            raise self.falhar
        if 'bubble-net' in url:
            return COM
        if 'sem-arquivo' in url:
            return SEM
        return BUSCA

    def get_file(self, url, hosts, lim, dest, **k):
        assert 'archive.oceanexplorer.noaa.gov' in hosts
        open(dest, 'wb').write(b'\x00' * 10)
        return {}


def test_recibo_individual_distingue_arquivo_adquirivel_de_referencia_sem_arquivo(tmp_path):
    p = PR.ProvedorGaleriaOficial('noaa', 'video', transport=T())
    refs = {r['id'].rsplit('/', 2)[-2]: r for r in p.buscar('humpback whale bubble net')}
    assert refs['bubble-net']['arquivo_disponivel'] and refs['bubble-net']['url_variante'].endswith('bubble.mp4')
    assert refs['bubble-net']['autor'].startswith('NOAA Ocean Exploration')
    assert refs['sem-arquivo']['arquivo_disponivel'] is False and refs['sem-arquivo']['licenca'] is None
    with pytest.raises(FalhaProvedor) as e:
        p.adquirir(refs['sem-arquivo'], tmp_path / 'x.mp4')
    assert e.value.categoria == 'REFERENCIA_SEM_ARQUIVO'
    assert p.adquirir(refs['bubble-net'], tmp_path / 'b.mp4').is_file()


@pytest.mark.parametrize('exc,cat', [(TimeoutError('read timed out'), 'FALHA_TEMPORARIA'), (ValueError('ORIGEM_NAO_AUTORIZADA'), 'DIREITOS_INSUFICIENTES')])
def test_falhas_classificadas_para_o_diretor(exc, cat):
    with pytest.raises(FalhaProvedor) as e:
        PR.ProvedorGaleriaOficial('noaa', 'video', transport=T(exc)).buscar('humpback')
    assert e.value.categoria == cat


def test_noaa_nao_declarada_funcional_sem_rede():
    assert PR.STATUS_REAL['noaa'] == 'CONTRATO_OFFLINE_VALIDADO_REDE_NAO_VALIDADA'
