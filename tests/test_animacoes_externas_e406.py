import json
import pytest
from scripts import animacoes_externas_e406 as A
from src import midia

def candidate():
    return {'natureza_preliminar':'REPRESENTACAO_DECLARADA','direitos':'DECLARACAO_INDIVIDUAL_PENDENTE_AUDITORIA','pagina':'https://commons.wikimedia.org/wiki/File:Example.webm','url':'https://upload.wikimedia.org/example.webm','source_id':42,'autor_integral':'Example author','credito':'Example author (CC BY 4.0)','licenca':'CC BY 4.0','licenca_url':'https://creativecommons.org/licenses/by/4.0/','restricoes':''}

def test_license_fail_closed():
    c=candidate()
    assert A.licensed(c)
    for patch in ({'licenca':'CC BY-SA 4.0'},{'licenca':'CC BY-NC 4.0'},{'autor_integral':'unknown'},
                  {'licenca_url':'https://example.org/'},{'restricoes':'permission required'},
                  {'pagina':'https://example.org/File:Example.webm'},{'url':'https://example.org/v.webm'},
                  {'natureza_preliminar':'PENDENTE_INSPECAO'},{'autor_integral':None}):
        assert not A.licensed({**c,**patch})

def test_metadata_search_uses_transport(monkeypatch):
    calls=[]
    class Transport:
        def get(self,url,hosts,limit):
            calls.append((url,hosts,limit))
            return json.dumps({'query':{'pages':[]}}).encode()
    monkeypatch.setattr(midia.requests,'get',lambda *a,**k:pytest.fail('unaccounted metadata GET'))
    assert midia.candidatos_arquivo('hydraulic animation',estrito=True,preferir_vertical=True,explicativo=True,transport=Transport())==[]
    assert len(calls)==1 and calls[0][1]=={'commons.wikimedia.org'}

def test_preserved_mode_is_explicit():
    from pathlib import Path
    assert "'--autonomo', '--preservado'" in Path('scripts/integral_preservado_e406.py').read_text()
    assert "'--preservado' not in sys.argv[2:]" in Path('scripts/entregas_integral_e405.py').read_text()
