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
