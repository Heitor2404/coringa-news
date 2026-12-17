import copy,json
import pytest
from src.v4.formatos import github_animation_e423 as G
from scripts import animacoes_externas_e406 as E

def test_only_asset_specific_approved_licenses():
    r=G.entries()[0];c=G.candidate(r)
    assert G.licensed(c) and E.licensed(c)
    for lic in ('MIT','Apache-2.0','CC-BY-NC-4.0','CC-BY-ND-4.0','CC-BY-SA-4.0','UNKNOWN'):
        assert not G.valid({**r,'license':lic})
    assert not G.valid({**r,'path':'../a.mp4'})
    assert not G.licensed({**c,'url':'https://evil.example/asset'})
    assert not G.licensed({**c,'licenca':'CC BY 4.0'})
    assert not G.licensed({**c,'github_asset':{**r,'commit':'a'*40}})

def test_matching_is_not_coverage():
    n={'sujeito':'streaming e download de vídeo','mostrar':'Comparar os dois'}
    c=G.discover(n)
    assert len(c)==1 and c[0]['estado']=='PISTA_ANIMACAO_NAO_INSPECIONADA'
    assert G.discover({'sujeito':'hidrelétrica reversível','mostrar':'reservatório'})==[]
    assert len(G.discover({'sujeito':'conjectura de Collatz'}))==1

def test_exact_license_and_asset_hash(monkeypatch,tmp_path):
    data=b'fixture media';license_data=b'The resulting video file is licensed for commercial use CC0.'
    r={**G.entries()[0],'blob':G.blob(data),'size':len(data),'license_blob':G.blob(license_data),'license_clause':'licensed for commercial use CC0'}
    monkeypatch.setattr(G,'entries',lambda:[r])
    c=G.candidate(r)
    class T:
        def get(self,url,hosts,limit):assert hosts=={'raw.githubusercontent.com'};return license_data
    proof=G.verify_license(c,T())
    assert proof['commercial_allowed'] and proof['publish'] is False
    p=tmp_path/'video';p.write_bytes(data);G.verify_file(c,p)
    p.write_bytes(b'other content')
    with pytest.raises(ValueError,match='SIZE|BLOB'):G.verify_file(c,p)
    class Changed:
        def get(self,*args):return license_data+b'!'
    with pytest.raises(ValueError,match='LICENSE'):G.verify_license(c,Changed())

def test_repository_discovery_only_leads():
    calls=[]
    class T:
        def get(self,url,hosts,limit):
            calls.append(url);assert hosts=={'api.github.com'}
            return json.dumps({'items':[{'full_name':'a/b','private':False,'license':{'spdx_id':'CC0-1.0'}},{'full_name':'c/d','private':False,'license':{'spdx_id':'MIT'}},{'full_name':'x/y','private':False,'license':{'spdx_id':'CC-BY-NC-4.0'}}]}).encode()
    leads=G.repository_leads('hydro',T())
    assert len(calls)==2 and len(leads)==1 and leads[0]['coverage_credit'] is False
