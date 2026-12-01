"""Offline regression of explicit public download selection; no network."""
import pytest
from scripts import qa_e403_wind_coverage as W

PAGE=W.PAGES['pexels_aerial'][0]
LINK='https://www.pexels.com/download/video/34159260/'
CDN='https://videos.pexels.com/video-files/34159260/example.mp4'
HTML=b'<p>Matthias Groeneveld</p><a href="/license/">Free to use</a><a href="/download/video/34159260/">Free download</a>'
class FakeTransport:
    def __init__(self,html=HTML):self.html=html;self.calls=[]
    def get(self,url,hosts,lim,**kw):
        self.calls.append(url)
        if url==PAGE:return self.html
        assert url==LINK
        redirect=kw['redirect_policy']
        assert redirect(url,CDN)
        assert not redirect(url,CDN.replace('34159260','1'))
        assert not redirect(url,'https://untrusted.example/video-files/34159260/example.mp4')
        return b'fixture-not-a-real-video'

def test_public_link_only(tmp_path,monkeypatch):
    monkeypatch.setattr(W,'probe',lambda p:(1080,1920,29.))
    t=FakeTransport()
    p,r=W.pexels(PAGE,'1080x1920',t,tmp_path)
    assert t.calls==[PAGE,LINK] and p.is_file()
    assert r['rights_status']=='REVIEW_PENDING'
    assert r['dimensions']==[1080,1920]

@pytest.mark.parametrize('html',[
    HTML.replace(b'Free download',b'Preview'),
    HTML.replace(b'/download/video/34159260/',b'/download/video/1/'),
    HTML.replace(b'Free to use',b'Paid license'),
    HTML.replace(b'Matthias Groeneveld',b'Unknown creator'),
])
def test_no_download_when_public_link_or_license_unverified(tmp_path,html):
    t=FakeTransport(html)
    with pytest.raises(ValueError):W.pexels(PAGE,'1080x1920',t,tmp_path)
    assert t.calls==[PAGE]
    assert not (tmp_path/'original.mp4').exists()

def test_dispatch_uses_pexels(tmp_path,monkeypatch):
    monkeypatch.setenv('MEDIA_CASE','pexels_aerial')
    monkeypatch.setattr(W,'ROOT',tmp_path)
    calls=[]
    def stop(*args):
        calls.append('pexels')
        raise ValueError('OFFLINE_TEST')
    monkeypatch.setattr(W,'pexels',stop)
    with pytest.raises(SystemExit,match='OFFLINE_TEST'):W.main()
    assert calls==['pexels']
    assert (tmp_path/'acquisition.json').exists()
