from src.v4 import acervo_v4 as A
from src.v4.descoberta_paralela_e363 import RotaPublica
from src.v4.prioridade_fontes_e369 import afinidade,candidato_promissor
from src.v4.fontes_culturais_e366 import smithsonian_redirect
from src.v4.aquisicao_documental import Transporte,AquisiçãoErro
import pytest
def test_specialist_opportunity_and_no_budget_growth(monkeypatch):
    calls=[]
    def broad(q):calls.append('broad');return [{'url':'https://example.org/a','titulo':'octopus underwater'}]
    def specific(q,transport):calls.append('noaa');return [{'url':'https://example.org/b','titulo':'octopus underwater'}]
    monkeypatch.setattr(A,'fontes_documentais',lambda kind,**kw:[('commons_video',broad),('figshare',lambda q:[]),('noaa_pagina',RotaPublica('oceanexplorer.noaa.gov',specific))])
    n=dict(id='n',necessidade='registro',evidencia_visual='movimento',pesquisa={'consultas_en':['octopus underwater']})
    r=A.pesquisar_cobertura(n,max_buscas=2,progressivo=True)
    assert calls==['broad','noaa'] and len(r['buscas'])==2
    assert r['buscas'][1]['prioridade']=='AFINIDADE_FONTE' and not r['publicar']
def test_metadata_is_hint_not_veto():
    n={'necessidade':'registro','pesquisa':{'consultas_en':['octopus underwater']}}
    assert candidato_promissor(n,{'titulo':'octopus underwater'})
    assert not candidato_promissor(n,{'titulo':'unrelated video'})
    assert afinidade(n,'octopus underwater','noaa_pagina')>0
class R:
    def __init__(self,status,location=None):
        self.status_code=status;self.headers={'Location':location} if location else {}
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def close(self):pass
    def iter_content(self,n):yield b'abc'
class S:
    def __init__(self,*rs):self.rs=iter(rs);self.calls=[]
    def get(self,url,**kw):self.calls.append(url);return next(self.rs)
def test_redirect_budget_and_explicit_host():
    start='https://ids.si.edu/ids/deliveryService?id=123'
    target='https://ids.si.edu/ids/deliveryService/id/123'
    session=S(R(307,target),R(200))
    t=Transporte(session=session,max_http=2)
    assert t.get(start,{'ids.si.edu'},100,redirect_policy=smithsonian_redirect)==b'abc'
    assert t.http==2 and t.events[0]['redirect_permitido']
    for bad in ('https://evil.test/ids/deliveryService/id/123','http://ids.si.edu/ids/deliveryService/id/123','https://ids.si.edu/other','https://ids.si.edu/ids/deliveryService/%2e%2e/private'):
        t=Transporte(session=S(R(307,bad)))
        with pytest.raises(AquisiçãoErro,match='REDIRECT_PENDENTE'):t.get(start,{'ids.si.edu'},100,redirect_policy=smithsonian_redirect)
        assert t.http==1
def test_other_sources_do_not_follow_redirects():
    t=Transporte(session=S(R(307,'https://ids.si.edu/ids/deliveryService/id/123')))
    with pytest.raises(AquisiçãoErro):t.get('https://ids.si.edu/ids/deliveryService?id=123',{'ids.si.edu'},100)

def test_smithsonian_official_open_access_bucket_only():
    from src.v4.fontes_culturais_e366 import SMITH_DELIVERY_HOSTS
    start='https://ids.si.edu/ids/deliveryService?id=123'
    target='https://smithsonian-open-access.s3-us-west-2.amazonaws.com/media/nmah/123.jpg'
    assert smithsonian_redirect(start,target)
    session=S(R(307,target),R(200));transport=Transporte(session=session,max_http=2)
    assert transport.get(start,SMITH_DELIVERY_HOSTS,100,redirect_policy=smithsonian_redirect)==b'abc'
    assert transport.http==2
    for bad in ('https://evil.s3-us-west-2.amazonaws.com/media/nmah/123.jpg',
                'https://smithsonian-open-access.s3-us-west-2.amazonaws.com/metadata/123.jpg',
                'https://smithsonian-open-access.s3-us-west-2.amazonaws.com/media/../123.jpg'):
        assert not smithsonian_redirect(start,bad)


def test_short_empty_discovery_tries_different_provider(monkeypatch):
    calls=[]
    def commons(q):calls.append(('commons',q));return []
    def alternate(q):calls.append(('alternate',q));return []
    monkeypatch.setattr(A,'fontes_documentais',lambda kind,**kw:[('commons_video',commons),('figshare',alternate)])
    n=dict(id='n',necessidade='registro',evidencia_visual='movimento',pesquisa={'consultas_en':['water flow','water flow vertical footage']})
    r=A.pesquisar_cobertura(n,max_buscas=2,progressivo=True)
    assert calls==[('commons','water flow'),('alternate','water flow')]
    assert r['buscas'][1]['prioridade']=='DIVERSIDADE_LOTE_CURTO'
    assert not r['publicar'] and not r['pronto_para_render']

def test_empty_short_estuary_uses_affinity(monkeypatch):
    calls=[]
    def broad(q):calls.append('commons');return []
    def specific(q,transport):calls.append('noaa');return []
    monkeypatch.setattr(A,'fontes_documentais',lambda kind,**kw:[('commons_video',broad),('figshare',lambda q:[]),('noaa_pagina',RotaPublica('oceanexplorer.noaa.gov',specific))])
    n=dict(id='n',necessidade='registro',evidencia_visual='movimento',pesquisa={'consultas_en':['estuary tidal channel','estuary tidal channel vertical footage']})
    r=A.pesquisar_cobertura(n,max_buscas=2,progressivo=True)
    assert calls==['commons','noaa'] and r['buscas'][1]['prioridade']=='AFINIDADE_FONTE'


def test_pretriage_preserves_default_diversity(monkeypatch):
    routes=[];calls=[]
    def providers(kind,**kw):
        routes.append((kind,kw))
        return [('commons',lambda q:calls.append('commons') or []),('figshare',lambda q:calls.append('figshare') or [])] if kind=='foto' else [('commons_video',lambda q:calls.append('commons_video') or [])]
    monkeypatch.setattr(A,'fontes_documentais',providers)
    n=dict(id='n',necessidade='registro',evidencia_visual='estatica',preferir_imersao_vertical=True,pesquisa={'consultas_en':['river channel','tidal creek']})
    r=A.pesquisar_cobertura(n,max_buscas=2,progressivo=True,pretriagem=True)
    assert calls==['commons','figshare'] and len(r['buscas'])==2
    assert all(k['pretriagem'] and k['expandir'] and k['preferir_vertical'] for _,k in routes)
    routes.clear();calls.clear()
    A.pesquisar_cobertura(n,max_buscas=1,progressivo=True,somente_video=True)
    assert [k for k,_ in routes]==['video']

def test_explicit_biomedical_domain_skips_unrelated_known_catalogues(monkeypatch):
    from src.v4.prioridade_fontes_e369 import rota_pertinente
    calls=[]
    def fn(name):return lambda q:calls.append(name) or []
    monkeypatch.setattr(A,'fontes_documentais',lambda tipo,**kw:[('commons',fn('commons')),('nasa',fn('nasa')),('usgs_pagina',fn('usgs_pagina')),('figshare',fn('figshare')),('openverse',fn('openverse'))])
    n=dict(id='n',necessidade='registro',evidencia_visual='estatica',dominio_busca='biomedico',pesquisa={'consultas_en':['alveolar capillary network']})
    r=A.pesquisar_cobertura(n,max_buscas=8,progressivo=True)
    assert calls and set(calls)=={'commons','figshare','openverse'}
    assert rota_pertinente({},'nasa') and rota_pertinente(n,'unknown_new_provider')
