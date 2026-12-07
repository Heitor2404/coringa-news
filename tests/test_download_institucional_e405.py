import pytest
from src.v4 import download_institucional_e405 as D
PAGE='https://videos.fisheries.noaa.gov/detail/video/123/b-roll:-whale-behavior'
POLICY='<p>B-roll packages are in the public domain</p>'
def test_only_explicit_official_controls():
    html=POLICY+'<a href="https://media.fisheries.noaa.gov/clip.mp4">Download video</a><a href="https://evil.example/clip.mp4">Download</a><a href="https://media.fisheries.noaa.gov/other.mp4">Watch</a>'
    assert D.eligible_downloads(PAGE,html)==['https://media.fisheries.noaa.gov/clip.mp4']
def test_no_narrative_or_missing_policy():
    with pytest.raises(ValueError):D.eligible_downloads(PAGE.replace('b-roll:','story-'),POLICY)
    with pytest.raises(ValueError):D.eligible_downloads(PAGE,'<a href="x.mp4">Download</a>')
def test_resolve_dynamic_only_after_policy():
    class T:
        def get(self,*a,**kw):return POLICY.encode()
    calls=[]
    def browser(p):
        calls.append(p)
        return ['https://media.fisheries.noaa.gov/video.mp4','https://invalid.example/video.mp4']
    r=D.resolve(PAGE,T(),browser=browser)
    assert calls==[PAGE] and r['mode']=='CONTROLE_PUBLICO_RENDERIZADO'
    assert len(r['variants'])==1 and not r['coverage_credit'] and not r['publish']

@pytest.mark.parametrize('label',['Download video','Download this video','Download original video','download'])
def test_explicit_public_control(label):
    assert D.explicit_download_label(label)
@pytest.mark.parametrize('label',['Watch video','Download transcript','Download image','Share',''])
def test_other_controls_are_not_video_downloads(label):
    assert not D.explicit_download_label(label)

def test_collection_receipt_only_individual_license_and_bound_file(monkeypatch):
    import json,time
    from scripts.qa_download_institucional_e405 import scientific_candidates
    monkeypatch.setattr(time,'sleep',lambda _:None)
    item={'id':7,'license':{'url':'https://creativecommons.org/licenses/by/4.0/'},'authors':[{'full_name':'Author'}],'doi':'10.1234/test','files':[{'id':8,'name':'clip.mp4','size':123,'download_url':'https://ndownloader.figshare.com/files/8','computed_md5':'a'*32},{'id':9,'name':'wrong.mp4','size':123,'download_url':'https://ndownloader.figshare.com/files/8','computed_md5':'a'*32}]}
    class T:
        def get(self,url,*args):
            return json.dumps([{'id':7}] if '/collections/' in url else item).encode()
    rows=list(scientific_candidates(123,T()))
    assert len(rows)==1 and rows[0]['file_id']==8 and rows[0]['coverage_credit'] is False
    item['license']['url']='https://creativecommons.org/licenses/by-nc/4.0/'
    assert list(scientific_candidates(123,T()))==[]

def test_scientific_redirect_is_bound_to_file():
    from scripts.qa_download_institucional_e405 import scientific_redirect
    assert scientific_redirect(8,'https://s3-eu-west-1.amazonaws.com/pfigshare-u-files/8/clip.mp4?token=x')
    assert not scientific_redirect(8,'https://s3-eu-west-1.amazonaws.com/pfigshare-u-files/9/clip.mp4')
    assert not scientific_redirect(8,'https://evil.example/files/8')
    assert not scientific_redirect(8,'https://ndownloader.figshare.com/files/9')

def test_scientific_download_rejects_wrong_checksum(tmp_path):
    from scripts.qa_download_institucional_e405 import scientific_download
    target=tmp_path/'clip.mp4'
    class T:
        def get_file(self,url,hosts,lim,dest,**kwargs):
            dest.write_bytes(b'bad')
            return {'bytes':3,'md5':'b'*32}
    receipt={'file_id':8,'url':'https://ndownloader.figshare.com/files/8','bytes':3,'md5':'a'*32,'license_url':'https://creativecommons.org/licenses/by/4.0','rights':'INDIVIDUAL_REVIEW_REQUIRED','publish':False,'coverage_credit':False}
    with pytest.raises(ValueError,match='SCIENTIFIC_CHECKSUM'):scientific_download(receipt,T(),target)
    assert not target.exists()
