import copy,hashlib,hmac,json,zipfile
from pathlib import Path
import pytest
from scripts import geo_temporal_e448 as G,geo_temporal_catalog_e448 as C,geo_temporal_review_e448 as V
BENCH=G.ROOT/'benchmarks/e448'
def spec(name='ian'):return G.read(BENCH/(name+'.json'))
def request(name='ian'):
    s=spec(name);return {'schema':'coringa.geo.temporal.request.e448.v1','publish':False,'coverage_credit':False,
        'id':'new-'+name,'product':'precipitation_rate' if name=='ian' else 'thermal_detections','required_kind':s['kind'],
        'title':s['title'],'bbox':s['bbox'],'duration_s':s['duration_s'],'times':[f['time'] for f in s['assets']]}
def test_catalog_compiles_two_real_product_requests_without_topic_logic():
    for name in ('ian','california'):
        s=spec(name);q=C.compile_request(request(name))
        assert q['kind']==s['kind'] and [a['url'] for a in q['assets']]==[a['url'] for a in s['assets']]
        assert q['scope']!=q['title']
    q=request('california');q['required_kind']='OBSERVED_FIELD'
    with pytest.raises(ValueError,match='PRODUCT_SCOPE'):C.compile_request(q)
    q=request();q['times']=list(reversed(q['times']))
    with pytest.raises(ValueError,match='TIMES'):C.compile_request(q)
    q=request();q['bbox']=[0,0,1,1]
    with pytest.raises(ValueError,match='BOUNDS'):C.compile_request(q)
def test_exact_real_source_bytes_and_temporal_order(tmp_path):
    for name in ('ian','california'):
        root=tmp_path/name;root.mkdir();s=spec(name)
        with zipfile.ZipFile(BENCH/'source_fixtures.zip') as z:
            for a in s['assets']+([s['legend_asset']] if s.get('legend_asset') else []):
                p=root/a['path'];p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(a['fixture']))
        assert G.validate_source(root,s)==s
        tl=G.timeline(s,'a'*64)
        assert tl['sampling']=='DISCRETE_SOURCE_INSTANTS_NO_INTERPOLATION'
        assert len(tl['frames'])==len(s['assets']) and tl['frames'][0]['first_frame']==0
        broken=copy.deepcopy(s);broken['assets'][0]['url']=broken['assets'][1]['url']
        with pytest.raises(ValueError,match='WMS_REQUEST'):G.validate_source(root,broken)
        p=root/s['assets'][0]['path'];p.write_bytes(b'forged')
        with pytest.raises(ValueError,match='HASH'):G.validate_source(root,s)
def test_cache_reuses_exact_bytes(tmp_path):
    s=spec();a=s['assets'][0];url=a['url']
    with zipfile.ZipFile(BENCH/'source_fixtures.zip') as z:b=z.read(a['fixture'])
    calls=[]
    def get(u):calls.append(u);return b
    assert C.cache_get(url,tmp_path,get)==b
    assert C.cache_get(url,tmp_path,lambda u:pytest.fail('redundant request'))==b
    (tmp_path/(hashlib.sha256(b).hexdigest()+'.png')).write_bytes(b'bad')
    assert C.cache_get(url,tmp_path,get)==b and calls==[url,url]
def test_assisted_review_signature_exact_and_store_required(tmp_path,monkeypatch):
    monkeypatch.setenv('CORINGA_RECUPERACAO_STORE',str(tmp_path))
    fixture={'origin':'INSPECAO_ASSISTIDA_PRIVADA','model_sha256':list(V.MODEL),'output_sha256':'a'*64,'decision':'PASS'}
    fixture['signature']=hmac.new(V.key(create=True),G.raw(fixture),hashlib.sha256).hexdigest()
    assert V.verify_signature(fixture)
    assert not V.verify_signature({**fixture,'output_sha256':'b'*64})
    monkeypatch.delenv('CORINGA_RECUPERACAO_STORE')
    assert not V.verify_signature(fixture)
def test_no_request_is_zero_work(tmp_path):
    assert C.process_requests(tmp_path,{'id':'none'})==[]
