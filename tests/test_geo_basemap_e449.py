import copy, zipfile
from pathlib import Path
import pytest
from scripts import geo_basemap_e449 as B, geo_context_labels_e449 as L, geo_temporal_e448 as G
FIX=G.ROOT/'benchmarks/e449'
@pytest.mark.parametrize('name',['ian','california'])
def test_original_nasa_background_is_bound_to_field_and_cache(name,tmp_path):
    src=G.read(FIX/(name+'.json'));b=src['background'];calls=[]
    def original(url):
        calls.append(url)
        with zipfile.ZipFile(FIX/'source_fixtures.zip') as z:return z.read(b['fixture'])
    out=tmp_path/'out';out.mkdir();cache=tmp_path/'cache'
    B.obtain(src,out,fixtures=FIX/'source_fixtures.zip')
    assert B.validate(out,src).is_file()
    im,digest=B.load(out,src);assert im.size==(1080,1920) and digest==b['sha256']
    for k,v in [('bbox',[0,0,900,1600]),('crs','EPSG:4326'),('license','unknown'),('url',b['url'].replace('1620','810'))]:
        bad=copy.deepcopy(src);bad['background'][k]=v
        with pytest.raises(ValueError,match='E449_BASEMAP_REGISTRATION'):B.validate(out,bad)
    q=copy.deepcopy(src);q.pop('background')
    B.prepare_background(q,out,cache,fetch=original);B.prepare_background(q,out,cache,fetch=lambda _:pytest.fail('cache missed'))
    assert calls==[b['url']] and q['background']['sha256']==b['sha256']
    (out/'raw/background.jpg').write_bytes(b'corrupt')
    with pytest.raises(ValueError,match='E448_HASH'):B.validate(out,q)
@pytest.mark.parametrize('name',['ian','california'])
def test_reference_places_exact_data_and_in_bounds(name):
    src=G.read(FIX/(name+'.json'));labels=L.select(src)
    assert labels==src['context_labels'] and 1<=len(labels)<=4
    L.validate_reference_labels(src)
    bad=copy.deepcopy(src);bad['context_labels'][0]['lonlat'][0]+=1
    with pytest.raises(ValueError,match='E449_PLACES_BINDING'):L.validate_reference_labels(bad)
    assert all(x['role']=='REFERENCE_ONLY' and x['source_sha256']==L.HASH for x in labels)
    assert L.select(src,0)==[]

def test_background_optional_and_never_silent_fake():
    assert B.validate(Path('.'),{}) is None
    with pytest.raises(ValueError,match='E449_BASEMAP_RESPONSE'):B._check_bytes(b'not an image')
