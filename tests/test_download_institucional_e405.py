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
