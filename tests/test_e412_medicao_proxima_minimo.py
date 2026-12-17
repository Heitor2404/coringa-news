import pytest
from src.v4.formatos.asset_first_e405 import medir_candidato_proximo_minimo as medir

def test_default_remains_strict(monkeypatch):
    monkeypatch.delenv('CORINGA_E412_MEDIR_PROXIMO_MINIMO',raising=False)
    assert not medir(154,2.6,60)

def test_only_bounded_private_measurement(monkeypatch):
    for k,v in {'CORINGA_E412_MEDIR_PROXIMO_MINIMO':'1','CORINGA_E405_CANONICAL':'1','CAIXA_TETO_USD':'0'}.items():monkeypatch.setenv(k,v)
    assert medir(154,2.6,60)
    assert not medir(153,2.6,60)
    assert not medir(156,2.6,60)
    assert not medir(154,2.6,61)
    monkeypatch.setenv('CAIXA_TETO_USD','1')
    assert not medir(154,2.6,60)
