import copy,json,hashlib
from pathlib import Path
import pytest
from scripts import e447_phenomenon_preview as P

def test_source_bound_scope_and_measurement():
    q=P.manifest()
    assert q['license']=='PD-USGov-NOAA'
    assert q['measurement']['value']==60
    assert 'crista a vale' in q['measurement']['kind']
    assert 'não inclui componente' in q['scope']
    assert P.sha(P.ROOT/q['context_image'])==q['context_image_sha256']

def test_source_wrong_bytes_fail_closed(tmp_path):
    p=tmp_path/'source.webm';p.write_bytes(b'not the NOAA model')
    with pytest.raises(ValueError,match='E447_SOURCE_HASH'):P.source(P.manifest(),p)

def test_diagnostic_receipt_exact_hash_and_time_contract(tmp_path):
    q=P.manifest();video=tmp_path/'phenomenon.mp4';video.write_bytes(b'synthetic fixture; never render or deliver')
    r={'schema':'coringa.geo.phenomenon-preview.e447.v1','publish':False,'coverage_credit':False,'human_approval':'PENDING',
       'semantic_approval':False,'not_measured_path':True,'time_basis':'SOURCE_MODEL_TIME_NOT_EVENT_VIDEO',
       'video_sha256':P.sha(video),'frames':360,'dimensions':[1080,1920],'wave_model_until_s':9.7,
       **{k:q[k] for k in ('source','source_media_sha256','model','scope','license','license_source','measurement',
                           'measurement_source','duration_s','fps','source_window_s','context_image_sha256','context_parent_sha256','context_scope')},
       'actual_temporal_samples':[{'frame':i,'video_s':i/30,'source_s':11.8+i/10,
           'source_frame_sha256':hashlib.sha256(str(i).encode()).hexdigest()} for i in (0,45,90,135,180,225,290)]}
    proof=tmp_path/'phenomenon-proof.json';P.write(proof,r)
    assert P.verify(tmp_path,q)==r
    for key,value in [('coverage_credit',True),('publish',True),('human_approval','APPROVED'),('source_media_sha256','a'*64),('wave_model_until_s',12)]:
        P.write(proof,{**r,key:value})
        with pytest.raises(ValueError,match='E447_PREVIEW_RECEIPT'):P.verify(tmp_path,q)
    wrong=copy.deepcopy(r);wrong['actual_temporal_samples'][1]['source_s']=0
    P.write(proof,wrong)
    with pytest.raises(ValueError,match='E447_SAMPLE_TIME'):P.verify(tmp_path,q)
