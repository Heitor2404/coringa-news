import pytest
from scripts.qa_cartographic_intake_e403 import nps_asset
C={'page':'https://www.nps.gov/havo/recovery.htm','asset':'https://www.nps.gov/havo/images/map.jpg?maxwidth=1300','license_reference':'https://home.nps.gov/aboutus/disclaimer.htm'}
class Fake:
    def __init__(self,html):self.html=html;self.calls=[]
    def get(self,url,hosts,cap):
        self.calls.append(url)
        return self.html if url==C['page'] else b'image-fixture'
def test_link_and_credit_required():
    t=Fake(b'<a href="/havo/images/map.jpg?maxwidth=1300">Kilauea map</a> NPS Map')
    raw,r=nps_asset(C,t)
    assert raw==b'image-fixture' and t.calls==[C['page'],C['asset']] and r['credit_evidence']=='NPS Map'
@pytest.mark.parametrize('html',[b'<a href="/havo/images/map.jpg">map</a>',b'NPS Map <a href="https://example.com/havo/images/map.jpg">map</a>',b'NPS Map <a href="/havo/images/other.jpg">map</a>'])
def test_bad_source_not_downloaded(html):
    t=Fake(html)
    with pytest.raises(ValueError):nps_asset(C,t)
    assert t.calls==[C['page']]
