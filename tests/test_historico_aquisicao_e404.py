import copy,pytest
from src.v4.historico_aquisicao import summarize

H='a'*64
J='b'*64

def receipt(sha=H,size=100,case='video',ok=True):
    return {'publish':False,'case':case,'network':{'bytes':size+10,'http':2},'decode':ok,'errors':[] if ok else ['LIMIT'],'sha256':sha,'bytes':size}

def coverage():
    return {'publicar':False,'diagnostico_direcao':{'acquisition_efficiency':{'basis':'SELECTED_PRIVATE_CAPACITY_NOT_FINAL_RENDER','originals':[{'sha256':H,'bytes':100,'useful_seconds':7.2}]}}}

def test_attempt_cost_and_original_dedup():
    r=receipt()
    a=summarize([('run-1',r),('run-1',r),('run-2',r),('run-3',receipt(J,30,'photo')),('run-4',receipt(J,10,'photo',False))],coverage(),500)
    assert a['attempts']==4 and a['failed_attempts']==1 and a['network_bytes']==280
    assert a['unique_original_bytes']==130 and a['selected_private_seconds']==7.2
    assert a['observed_remaining_bytes']==220 and not a['enforces_budget']
    assert a['unique_originals'][J]['selection_status']=='NOT_SELECTED_IN_SNAPSHOT'

def test_reject_conflicting_receipt_or_missing_original():
    with pytest.raises(ValueError,match='CONFLICT'):
        summarize([('run-1',receipt()),('run-1',receipt(J))],coverage(),500)
    with pytest.raises(ValueError,match='MISSING-RECEIPT'):
        summarize([('run-1',receipt(J))],coverage(),500)

def test_coverage_not_counted_twice_and_public_rejected():
    c=coverage()
    c['diagnostico_direcao']['acquisition_efficiency']['originals']*=2
    with pytest.raises(ValueError,match='CAPACITY'):summarize([('run-1',receipt())],c,500)
    c=coverage();c['publicar']=True
    with pytest.raises(ValueError,match='SCOPE'):summarize([('run-1',receipt())],c,500)
