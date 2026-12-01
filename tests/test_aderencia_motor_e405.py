from src.v4.formatos import aderencia_motor_e405 as A
import pytest
def test_default_identity_and_refusal():
    p=A.aplicar_plano_canonico({}, {})
    assert p['documentary_identity']==A.IDENTITY
    with pytest.raises(ValueError):A.aplicar_plano_canonico({}, {'documentary_identity':'OLD'})
    assert not A.validar_plano({'shots':[]})['ok']
def test_credit_default_and_exceptions():
    a={'license':'Public domain','page':'https://example.org','credit':'Author'}
    assert A.politica_credito(a)[0]=='POST_DESCRIPTION'
    assert A.politica_credito(a,'ON_SCREEN')[0]=='ON_SCREEN'
    assert A.politica_credito({**a,'license':'REVIEW_PENDING'})[1]=='ATTRIBUTION_REQUIREMENT_UNRESOLVED'
    assert A.politica_credito({'license':'CC0'})[0]=='ON_SCREEN'
def fixture():
    p={'preview':True,'private_review_only':True,'shots':[{'id':'p','type':'photo','start':0,'end':3,'source_dimensions':[1503,2098],'documentary_clean_credit':{'placement':'POST_DESCRIPTION'}}],'documentary_captions':[{'start':0,'end':3}]}
    i={'routes':[{'id':'p','type':'photo','route':'TAIWAN_MEDIA','placement':'POST_DESCRIPTION','credit':'Author','page':'https://example.org'}]}
    q=[{'shot':'p','role':'subtitle','safeTrialStatus':'E388_TAIWAN_OVERLAY_PENDING','media':[0,206,1080,1713],'fits':True,'font':60,'unknownEvidenceOverlay':True}]
    return p,i,q
def test_maximum_fill_and_roi_are_separate():
    p,i,q=fixture();a=A.fiscalizar_cenas(p,i,q)
    assert a['status']=='PENDING'
    assert a['scenes'][0]['rules']['PORTRAIT_FILL']['status']=='PASS'
    q[0]['media']=[218,450,862,1348]
    assert A.fiscalizar_cenas(p,i,q)['scenes'][0]['rules']['PORTRAIT_FILL']['status']=='FAIL'
def test_duplicated_credit_and_fallback_detected():
    p,i,q=fixture();q.append({**q[0],'role':'source'})
    assert A.fiscalizar_cenas(p,i,q)['scenes'][0]['rules']['CREDIT']['status']=='FAIL'
    q[0]['safeTrialStatus']=None
    assert A.fiscalizar_cenas(p,i,q)['scenes'][0]['rules']['TAIWAN']['status']=='FAIL'
def test_missing_probe_and_specialized_route_not_approved():
    p,i,q=fixture()
    assert A.fiscalizar_cenas(p,i,[])['status']=='FAIL'
    p['shots'][0]['type']='animation_clip';i['routes'][0].update(type='animation_clip',route='CLEAN_ANIMATION')
    assert A.fiscalizar_cenas(p,i,[])['status']=='PENDING'
def test_plan_refuses_unclean_animation():
    p={'documentary_identity':A.IDENTITY,'publicar':False,'tipo':'PROVA_VISUAL_PRIVADA','shots':[{'id':'a','type':'animation_clip'}]}
    assert 'ANIMATION_NOT_CLEAN:a' in A.validar_plano(p)['errors']
