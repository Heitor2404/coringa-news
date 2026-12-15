from src.v4 import descoberta_universal_e407 as U, descoberta_web_aberta_e410 as W
from src.v4.paginas_publicas_e410 import public_address
import socket,pytest
def test_unrestricted_index_and_embed():
    a=W.searx_rows({'results':[{'url':'https://newsource.example/a','title':'clip','img_src':'https://cdn.example/a.jpg'}]},'image')
    assert len(a)==1 and a[0]['rights']=='UNVERIFIED' and a[0]['download_authorized'] is False
    rows=U.page_media('https://newsource.example/a','<img src="/a.jpg"><img data-src="/b.png"><iframe src="https://player.example/watch"></iframe><a href="/clip.m3u8">video</a>')
    assert sum(x['kind']=='image' for x in rows)==2
    assert sum(x['kind']=='video' for x in rows)==2
    assert all(U.valid(x) and not x['coverage_credit'] for x in rows)
def test_no_private_network(monkeypatch):
    monkeypatch.setattr(socket,'getaddrinfo',lambda *a,**kw:[(2,1,6,'',('127.0.0.1',443))])
    with pytest.raises(ValueError,match='PRIVATE-DNS'):public_address('evil.example')
def test_searx_failure_distinct():
    with pytest.raises(ValueError):W.searx_rows({'results':[],'unresponsive_engines':[['engine','blocked']]},'web')

def test_default_router_explores_other_domains(tmp_path,monkeypatch):
    from src.v4 import descoberta_universal_rotas_e407 as DU
    from src.v4 import paginas_publicas_e410 as PP
    monkeypatch.delenv('CORINGA_CI_OFFLINE',raising=False)
    monkeypatch.setattr(DU,'PROVEDORES',{})
    monkeypatch.setattr(W,'providers',lambda:{'searxng':lambda t,k,q:[U.lead('https://outside.example/page','web','Topic',provider='searxng')]})
    calls=[]
    def expansion(leads,subject,path):
        calls.append(subject)
        return [U.lead('https://outside.example/page','video','Topic',media='https://cdn.example/video.mp4')],{'pages':1,'errors':[],'media_leads':1}
    monkeypatch.setattr(PP,'expand',expansion)
    rows,summary=DU.descobrir('Topic',None,tmp_path/'cache.json')
    assert calls==['Topic'] and len(rows)==2 and summary['public_page_expansion']['media_leads']==1
    assert all(not x['coverage_credit'] and not x['download_authorized'] for x in rows)

def test_metasearch_failure_does_not_erase_other_verticals(tmp_path):
    p=U.Portfolio(tmp_path/'cache.json')
    def search(kind,q):
        if kind=='web':raise ValueError('E410-UPSTREAM')
        return [U.lead('https://example.org/'+kind,kind,'Aral')]
    rows=p.discover('Aral Sea',search,provider='searxng',continue_on_error=True)
    assert {x['kind'] for x in rows}=={'video','image','animation'}
    assert len(p.errors)==2 and len(p.cache)==3 and p.calls==5
