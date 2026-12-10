import pytest
from src.v4 import descoberta_universal_e407 as U

def test_discovery_unrestricted_rights_but_never_coverage():
    x=U.lead('https://example.org/video?utm_source=x','animation','Pumped storage animation',license_hint='All rights reserved')
    y=U.lead('https://example.net/video','animation','Pumped storage animation',license_hint='CC BY')
    assert U.valid(x) and U.valid(y)
    assert len(U.rank([x,y],'pumped storage'))==2
    assert U.summary([x,y])['approved_for_use']==0
    assert not U.valid({**x,'download_authorized':True})
    assert not U.valid({**y,'coverage_credit':True})

def test_unsafe_urls_never_fetchable():
    for url in ('http://example.org','https://localhost/a','https://127.0.0.1/a','https://example.org@evil.example/a','https://example.org:444/a'):
        assert U.lead(url,'video') is None

def test_generic_page_extraction_keeps_embeds_separate_from_permissions():
    rows=U.page_media('https://example.org/watch','''<html><title>Wetland</title><meta property="og:image" content="/cover.jpg">
    <video poster="/poster.jpg"><source src="/clip.mp4"></video><a href="/demo.svg">download</a>
    <a href="https://third.example/model.glb">model</a><a rel="license" href="https://creativecommons.org/licenses/by/4.0/">license</a>
    <script type="application/ld+json">{"@type":"VideoObject","embedUrl":"https://third.example/embed"}</script></html>''')
    assert {r['kind'] for r in rows}=={'image','video','vector','model3d'}
    assert all(U.valid(r) and not r['download_authorized'] for r in rows)
    assert U.summary(rows)['coverage_s']==0

def test_query_cache_and_error_not_negative(tmp_path):
    p=U.Portfolio(tmp_path/'cache.json');calls=[]
    def search(k,q):
        calls.append((k,q))
        return [U.lead('https://example.org/'+k,k,'Estuary')]
    x=p.discover('estuary',search,provider='test')
    assert len(x)==4 and len(calls)==5
    q=U.Portfolio(tmp_path/'cache.json')
    assert q.discover('estuary',search,provider='test')==x
    assert q.hits==5 and q.calls==0
    def bad(*a):raise RuntimeError('unavailable')
    q.discover('another subject',bad,provider='test')
    assert q.calls==1 and len(q.errors)==1 and len(q.cache)==5

def test_official_api_metadata_only():
    a=U.from_brave({'results':[{'url':'https://unlicensed.example/a','title':'animal','properties':{'url':'https://unlicensed.example/a.jpg'},'thumbnail':{'src':'https://thumb.example/a.jpg'}}]},'image')
    b=U.from_youtube({'items':[{'id':{'videoId':'abcdefghijk'},'snippet':{'title':'animation'}}]})
    assert len(a)==len(b)==1 and a[0]['media_hint'].endswith('.jpg') and b[0]['media_hint'] is None
    assert all(U.valid(x) for x in a+b)


def test_descobrir_varios_junta_assuntos_sem_duplicar(tmp_path, monkeypatch):
    from src.v4 import descoberta_universal_rotas_e407 as DU
    def fake(a, t, c, provedores=None):
        base = {'id': 'x1', 'provider': 'commons', 'kind': 'image', 'page': 'https://commons.wikimedia.org/wiki/File:A.jpg'}
        extra = {'id': 'x2' if a == 'b' else 'x1', 'provider': 'nasa', 'kind': 'video', 'page': 'https://images.nasa.gov/details/b'}
        return [base, extra], {'provedores': {'commons': 1}, 'licencas': {'aberta_pendente_recibo': 2}, 'consultas': 5}
    monkeypatch.setattr(DU, 'descobrir', fake)
    monkeypatch.setattr(DU.U, 'dedupe', lambda xs: list({x['id']: x for x in xs}.values()))
    monkeypatch.setattr(DU.U, 'summary', lambda xs: {'leads': len(xs)})
    leads, r = DU.descobrir_varios(['a', 'b'], None, tmp_path / 'c.json')
    assert len(leads) == 2 and r['consultas'] == 10 and r['provedores'] == {'commons': 2} and r['assunto'] == ['a', 'b']
