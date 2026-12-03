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


def test_required_visual_attribution_overrides_explicit_description():
    s={'license':'CC BY 4.0','credit':'Author','page':'https://example.org','attribution_on_screen_required':True}
    assert A.politica_credito(s,'POST_DESCRIPTION')==('ON_SCREEN','SOURCE_REQUIRES_VISIBLE_ATTRIBUTION')
def test_old_map_blocked_before_voice(tmp_path):
    f=tmp_path/'proof.json';f.write_text('{"documentary_layout":false}')
    p={'documentary_identity':A.IDENTITY,'publicar':False,'tipo':'PROVA_VISUAL_PRIVADA','shots':[{'id':'m','type':'atlas_map','asset':'m'}],'media':{'m':{'atlas_proof':str(f)}}}
    assert 'ATLAS_NOT_DOCUMENTARY:m' in A.validar_plano(p)['errors']
    f.write_text('{"documentary_layout":true}')
    assert A.validar_plano(p)['ok']
def test_unbound_probe_rejected():
    p,i,q=fixture();q.append({**q[0],'shot':'unknown'})
    assert A.fiscalizar_cenas(p,i,q)['status']=='FAIL'


def test_specialized_map_and_animation_have_real_fiscal_obligations():
    h='a'*64
    p={'preview':True,'private_review_only':True,'documentary_contract_version':A.VERSION,'shots':[{'id':'m','type':'atlas_map','start':0,'end':3,'asset':'film_editorial/'+h+'.mp4','documentary_atlas_layout':True,'documentary_atlas_taiwan':True}],'documentary_captions':[{'start':0,'end':3}]}
    identity={'routes':[{'id':'m','type':'atlas_map','route':'NATIVE_ATLAS','sha256':h,'placement':'BAKED_REQUIRED_ATTRIBUTION'}]}
    q=[{'shot':'m','role':'subtitle','safeTrialStatus':'E405_ATLAS_TAIWAN_PENDING','fits':True,'font':60,'evidenceCollision':False}]
    assert A.fiscalizar_cenas(p,identity,q)['status']=='PENDING'
    assert A.fiscalizar_cenas(p,identity,[])['status']=='FAIL'
    p['shots'][0]['documentary_atlas_taiwan']=False
    assert A.fiscalizar_cenas(p,identity,q)['status']=='FAIL'
    from src.v4.formatos import politica_animacao as PA
    key='reference_science_dna_e402';entry=PA.POLICY['external_candidates'][key];h=entry['reference_sha256'];action=entry['routing_actions'][0]
    p['shots'][0].update(type='animation_clip',end=8,asset='animation_e213/'+h+'.mp4',animation_proof={'sha256':h,'clean_layout':entry['clean_layout'],'renderer':key,'acao':action,'run':entry['reference_run']})
    identity['routes'][0].update(type='animation_clip',route='CLEAN_ANIMATION',placement='POST_DESCRIPTION',sha256=h,animation_renderer=key,animation_action=action,explanatory_evidence=None,phase_evidence=PA.evidencia_fases_registrada(p['shots'][0]['animation_proof']))
    q[0]['safeTrialStatus']='E402_REFERENCE_NATIVE_PRIVATE'
    assert A.fiscalizar_cenas(p,identity,q)['status']=='PENDING'
    q.append({**q[0],'role':'source'})
    assert A.fiscalizar_cenas(p,identity,q)['status']=='FAIL'



def test_static_reveal_requires_source_bound_renderer_measurement():
    p,i,q=fixture()
    h='a'*64
    reveal={'at':1.,'label':'Observed region','bbox':[.2,.2,.4,.4],
            'sha256':h,'revisao_id':'review','status':'PRIVATE_STATIC_REVEAL_PENDING'}
    p['shots'][0].update(asset='film_editorial/'+h+'.jpg',photo_framing='integral',documentary_static_reveal=reveal)
    i['routes'][0]['static_reveal']=dict(reveal)
    def check(rows):
        return A.fiscalizar_cenas(p,i,q,rows)['scenes'][0]['rules']['STATIC_REVEAL']
    assert check([])['status']=='FAIL'
    row={'shot':'p','at':1.5,'opacity':1,'box':[202,493.4,446,822.8],
         'media':q[0]['media'],'sha256':h,'revisao_id':'review','label':'Observed region'}
    assert check([row])['status']=='PENDING'
    for change in ({'sha256':'b'*64},{'at':.9},{'opacity':0.1},{'box':[0,0,50,50]},{'media':[0,0,1080,1920]}):
        assert check([{**row,**change}])['status']=='FAIL'
    assert A.fiscalizar_cenas(p,i,q,[{**row,'shot':'unknown'}])['status']=='FAIL'
    del p['shots'][0]['documentary_static_reveal']
    assert check([row])['status']=='FAIL'


def test_plan_requires_registered_action_before_staging():
    p={'documentary_identity':A.IDENTITY,'publicar':False,'tipo':'PROVA_VISUAL_PRIVADA','shots':[{'id':'a','type':'animation_clip','animation_proof':{'renderer':'reference_science_dna_e402','clean_layout':'E402_REFERENCE_NATIVE_PRIVATE','acao':'Explicar replicação'}}]}
    assert 'ANIMATION_ACTION_NOT_REGISTERED:a' in A.validar_plano(p)['errors']
    p['shots'][0]['animation_proof']['acao']='Visualizar duas fitas e pares de bases'
    assert A.validar_plano(p)['ok']


def test_archived_spatial_overlay_is_bound_but_never_approved():
    from src.v4.formatos import politica_animacao as PA
    key='clean_spatial_wind_e403';entry=PA.POLICY['external_candidates'][key];h=entry['reference_sha256'];action=entry['allowed_actions'][0]
    proof={'sha256':h,'clean_layout':entry['clean_layout'],'renderer':key,'acao':action,'run':entry['reference_run']}
    p={'preview':True,'private_review_only':True,'documentary_contract_version':A.VERSION,'shots':[{'id':'s','type':'animation_clip','start':0,'end':8,'asset':'animation_e213/'+h+'.mp4','animation_proof':proof}]}
    r={'id':'s','type':'animation_clip','route':'CLEAN_ANIMATION','sha256':h,'placement':'POST_DESCRIPTION','animation_renderer':key,'animation_action':action,'explanatory_evidence':PA.evidencia_explicativa_registrada(proof)}
    q=[{'shot':'s','role':'subtitle','safeTrialStatus':entry['clean_layout'],'fits':True,'font':60}]
    assert A.fiscalizar_cenas(p,{'routes':[r]},q)['scenes'][0]['rules']['EXPLANATORY_OVERLAY']['status']=='PENDING'
    for bad in ({**r,'explanatory_evidence':None},{**r,'animation_action':'interior do gerador'}):
        assert A.fiscalizar_cenas(p,{'routes':[bad]},q)['status']=='FAIL'
    proof['acao']='interior do gerador'
    assert A.fiscalizar_cenas(p,{'routes':[r]},q)['status']=='FAIL'


def test_landscape_integral_fiscal_rejects_old_miniature_even_when_text_fits():
    p,i,q=fixture();p['documentary_contract_version']=A.VERSION
    p['shots'][0].update(source_dimensions=[3300,2550],photo_framing='integral')
    q[0].update(media=A.maximum_integral_rect([3300,2550]),safeTrialStatus='E403_TAIWAN_PROTECTED_PENDING')
    assert A.fiscalizar_cenas(p,i,q)['scenes'][0]['rules']['INTEGRAL_FILL']['status']=='PASS'
    q[0]['media']=[110,505,970,1170]
    assert A.fiscalizar_cenas(p,i,q)['scenes'][0]['rules']['INTEGRAL_FILL']['status']=='FAIL'


@pytest.mark.parametrize('key',['reference_science_dna_e402','reference_science_waves_e402','clean_shield_layers_e403'])
def test_archived_phases_bound_to_manifest_and_duration(key):
    from src.v4.formatos import politica_animacao as PA
    entry=PA.POLICY['external_candidates'][key];h=entry['reference_sha256'];action=(entry.get('routing_actions') or entry['allowed_actions'])[0]
    proof={'sha256':h,'clean_layout':entry['clean_layout'],'renderer':key,'acao':action,'run':entry['reference_run']}
    duration=entry['frames']/entry['fps']
    p={'preview':True,'private_review_only':True,'documentary_contract_version':A.VERSION,'shots':[{'id':'s','type':'animation_clip','start':0,'end':duration,'asset':'animation_e213/'+h+'.mp4','animation_proof':proof}]}
    placement='POST_DESCRIPTION' if entry['clean_layout']=='E402_REFERENCE_NATIVE_PRIVATE' else 'ON_SCREEN'
    r={'id':'s','type':'animation_clip','route':'CLEAN_ANIMATION','sha256':h,'placement':placement,'animation_renderer':key,'animation_action':action,'explanatory_evidence':None,'phase_evidence':PA.evidencia_fases_registrada(proof)}
    q=[{'shot':'s','role':'subtitle','safeTrialStatus':entry['clean_layout'],'fits':True,'font':60}]
    if placement=='ON_SCREEN':q.append({**q[0],'role':'source'})
    def rule():return A.fiscalizar_cenas(p,{'routes':[r]},q)['scenes'][0]['rules']['ACTION_PHASES']
    assert rule()['status']=='PENDING' and rule()['archived_reference']
    good=r['phase_evidence'];r['phase_evidence']=None
    assert rule()['status']=='FAIL'
    r['phase_evidence']=good;p['shots'][0]['end']-=.5
    assert rule()['status']=='FAIL'


def test_unregistered_scene_graph_is_canonical_identity_failure():
    p,i,q=fixture()
    p['documentary_contract_version']=A.VERSION
    p['shots'][0]['type']='scene_graph'
    i['routes'][0].update(type='scene_graph',route='LAB')
    a=A.fiscalizar_cenas(p,i,q)
    assert a['status']=='FAIL' and a['scenes'][0]['rules']['TAIWAN']['status']=='FAIL'
