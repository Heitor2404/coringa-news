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
    monkeypatch.setattr(W,'SOURCE_EXCLUSIONS',{})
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


@pytest.mark.parametrize('case',['pexels_aerial','vertical','usgs'])
def test_excluded_source_never_contacts_provider_and_preserves_report(case,tmp_path,monkeypatch):
    import json
    monkeypatch.setenv('MEDIA_CASE',case)
    monkeypatch.setattr(W,'ROOT',tmp_path)
    def forbidden(*args,**kwargs):pytest.fail('Excluded provider contacted')
    monkeypatch.setattr(W.Transporte,'get',forbidden)
    W.main()
    r=json.loads((tmp_path/'acquisition.json').read_text())
    assert r['review']=='SOURCE_EXCLUDED' and r['network']['http']==0
    assert r['source_exclusion']==W.SOURCE_EXCLUSIONS[case]
    assert not (tmp_path/'original.mp4').exists()

def test_review_identifier_compatible_with_both_private_storage_contracts():
    import re
    i=W.review_id('pexels_aerial','46569900397','1')
    assert i=='e403-wind-pexels-aerial-46569900397-1'
    assert re.fullmatch(r'[a-z0-9-]{1,100}',i)
    assert re.fullmatch(r'review-[a-z0-9-]+','review-'+i)
    with pytest.raises(ValueError):W.review_id('../bad','123','1')
    with pytest.raises(ValueError):W.review_id('pexels','12/3','1')

@pytest.mark.parametrize('status,expected',[(403,'ACCESS_DENIED'),(401,'ACCESS_DENIED'),(429,'RATE_LIMITED'),(500,'ACQUISITION_ERROR')])
def test_source_failure_classification(status,expected):
    assert W.classify_failure([{'status':status}],'HTTP '+str(status))==expected


def test_new_official_candidate_uses_existing_usgs_contract(tmp_path,monkeypatch):
    monkeypatch.setenv('MEDIA_CASE','usgs_kilauea_fountain')
    monkeypatch.setattr(W,'ROOT',tmp_path)
    seen=[]
    def stop(c,out,t,**kwargs):
        seen.append(c)
        assert c['fonte']=='usgs_pagina' and c['pagina']==c['source_id']==c['url']
        assert c['credito'].endswith('M. Zoeller')
        assert kwargs['max_variantes']==1
        assert 'max_video_bytes' not in kwargs and t.max_bytes==306_000_000
        raise ValueError('OFFLINE_TEST')
    monkeypatch.setattr(W,'sample',stop)
    with pytest.raises(SystemExit,match='OFFLINE_TEST'):W.main()
    assert len(seen)==1
    assert W.review_id('usgs_kilauea_fountain','123','1')=='e403-media-usgs-kilauea-fountain-123-1'


def test_size_limit_classified_separately():
    assert W.classify_failure([{'status':200,'resultado':'LIMITE_CONTENT_LENGTH'}],"SEM_VARIANTE ['LIMITE_CONTENT_LENGTH']")=='FILE_SIZE_LIMIT'

def test_extended_file_cap_not_generalized(tmp_path):
    from scripts.qa_pesquisa_documental_e246 import sample
    for c,kwargs in [({'tipo':'video','fonte':'commons'},{'max_variantes':1,'max_video_bytes':260_000_000}),
                     ({'tipo':'video','fonte':'usgs_pagina'},{'max_video_bytes':260_000_000}),
                     ({'tipo':'video','fonte':'usgs_pagina'},{'max_variantes':1,'max_video_bytes':300_000_000})]:
        with pytest.raises(ValueError,match='VIDEO_LIMITE'):sample(c,tmp_path,None,**kwargs)

def test_scoped_usgs_cap_reaches_transport(tmp_path,monkeypatch):
    from scripts import qa_pesquisa_documental_e246 as Q
    c={'tipo':'video','fonte':'usgs_pagina'}
    class Transport:
        max_bytes=262_000_000
        bytes=0
        http=0
        max_http=4
        blocked=set()
        def get(self,url,hosts,lim):
            assert lim==260_000_000
            return b'fixture'
    monkeypatch.setattr(Q,'usgs_receipt',lambda c,t:([{'url':'https://example.org/original.mp4'}],{'example.org'}))
    monkeypatch.setattr(Q,'progressive_stop',lambda t:False)
    monkeypatch.setattr(Q,'verificar_dependencias_video',lambda:None)
    monkeypatch.setattr(Q.E,'probe',lambda p:(1920,1080,30.))
    monkeypatch.setattr(Q.E,'frame',lambda *a,**kw:None)
    a,_,p=Q.sample(c,tmp_path,Transport(),progressivo=True,max_variantes=1,max_video_bytes=260_000_000)
    assert p.is_file() and a['bytes']==7 and a['status']=='BYTES_VERIFIED_SEMANTICS_PENDING'


def test_default_variant_filter_remains_bounded():
    from scripts.qa_pesquisa_documental_e246 import variants
    c={'tipo':'video','url':'https://example.org/a.mp4','tamanho_declarado':1_000_000_001,
       'variantes':[{'url':'https://example.org/b.mp4','size':80_000_000}]}
    assert [v['url'] for v in variants(c)]==['https://example.org/b.mp4']
    c={'tipo':'foto','url':'https://example.org/a.jpg','tamanho_declarado':50_000_001,
       'variantes':[{'url':'https://example.org/b.jpg','size':26_000_000}]}
    assert [v['url'] for v in variants(c)]==['https://example.org/b.jpg']


@pytest.mark.parametrize('case,need',[('usgs_kilauea_caldera','aereo'),('usgs_kilauea_tephra','deposito'),('usgs_kilauea_solidified','retorno'),('usgs_kilauea_thermal_pair','comparacao_termica')])
def test_photo_uses_bounded_official_intake_and_actual_decode(case,need,tmp_path,monkeypatch):
    import json
    from PIL import Image
    monkeypatch.setenv('MEDIA_CASE',case)
    monkeypatch.setattr(W,'ROOT',tmp_path)
    def fake(c,out,t,**kwargs):
        assert c['tipo']=='foto' and c['fonte']=='usgs_pagina' and c['pagina']==c['source_id']
        assert t.max_bytes==56_000_000 and kwargs['max_variantes']==1
        p=out/'fixture.jpg';Image.new('RGB',(1000,800)).save(p)
        c['recibo_usgs']={'licenca_declarada':'Public Domain'}
        return {'width':1000,'height':800,'bytes':p.stat().st_size,'sha256':W.sha(p.read_bytes()),'duration_s':None},None,p
    monkeypatch.setattr(W,'sample',fake)
    W.main()
    r=json.loads((tmp_path/'acquisition.json').read_text())
    assert r['decode'] and r['media_type']=='photo' and r['need_id']==need and r['rights_status']=='REVIEW_PENDING'
    assert (tmp_path/'original.jpg').is_file() and (tmp_path/'contact.jpg').is_file()


def test_new_flow_candidate_respects_receipt_bound_cap(tmp_path,monkeypatch):
    monkeypatch.setenv('MEDIA_CASE','usgs_kilauea_flow')
    monkeypatch.setattr(W,'ROOT',tmp_path)
    def stop(c,out,t,**kwargs):
        assert c['fonte']=='usgs_pagina' and c['credito'].endswith('M. Patrick')
        assert 'max_video_bytes' not in kwargs and t.max_bytes==306_000_000
        assert kwargs['max_variantes']==1
        raise ValueError('OFFLINE_TEST')
    monkeypatch.setattr(W,'sample',stop)
    with pytest.raises(SystemExit,match='OFFLINE_TEST'):W.main()


def test_timelapse_does_not_claim_direct_floor_motion(tmp_path,monkeypatch):
    monkeypatch.setenv('MEDIA_CASE','usgs_kilauea_timelapse')
    monkeypatch.setattr(W,'ROOT',tmp_path)
    def stop(c,out,t,**kwargs):
        assert c['fonte']=='usgs_pagina' and c['pagina'].endswith('timelapse-video-episode-16-lava-fountaining')
        assert t.max_bytes==306_000_000 and kwargs['max_variantes']==1
        raise ValueError('OFFLINE_TEST')
    monkeypatch.setattr(W,'sample',stop)
    with pytest.raises(SystemExit,match='OFFLINE_TEST'):W.main()
    assert 'not direct proof' in W.PAGES['usgs_kilauea_timelapse'][2]
