import copy,pytest
from scripts import qa_pixels_finais_e405 as Q

def test_actual_frame_gate_and_hash_binding():
    p={'shots':[{'id':'a','type':'video','start':0,'end':4},{'id':'b','type':'photo','start':4,'end':7}]}
    seen=[]
    def frame(path,t):seen.append(t);return b'\xff\xd8'+str(t).encode()
    def ask(prompt,images):
        assert len(images)==6
        return {'scenes':[{'id':s['id'],**{k:'PASS' for k in Q.RULES},'observation':'O referente está visível, marca e legenda sem colisões.'} for s in p['shots']]}
    r=Q.assess(p,{},'video',ask,frame)
    r.update(video_sha256='v',props_sha256='p')
    assert seen==Q.sample_times(p['shots'][0])+Q.sample_times(p['shots'][1])
    assert Q.validate(r,p,'v','p')
    with pytest.raises(ValueError):Q.validate(r,p,'other','p')
    broken=copy.deepcopy(r);broken['scenes'][1]['rules']['quality']='FAIL'
    with pytest.raises(ValueError):Q.validate(broken,p,'v','p')
    broken=copy.deepcopy(r);broken['scenes'][1]['samples']=[]
    with pytest.raises(ValueError):Q.validate(broken,p,'v','p')

def test_unverified_or_partial_response_fails_closed():
    p={'shots':[{'id':'a','type':'animation_clip','start':0,'end':4}]}
    with pytest.raises(ValueError):Q.assess(p,{},'video',lambda *a:{'scenes':[]},lambda *a:b'\xff\xd8fake')


def test_canonical_art_review_receives_decoded_metrics_and_context():
    import cv2,numpy as np
    p={'documentary_contract_version':'coringa.aderencia.e405.v1','shots':[
        {'id':'a','type':'animation_clip','start':0,'end':4,'asset':'same','animation_proof':{'renderer':'native_e405_test','clean_layout':'E402_EXPANDED_TAIWAN_PRIVATE'}},
        {'id':'b','type':'video','start':4,'end':8,'asset':'same','source_in_seconds':8}]}
    plan={'titulo':'Como funciona um processo?','necessidades_direcao':[{'id':'a','mostrar':'demonstrar mecanismo','papel_visual':'mecanismo'}]}
    im=np.zeros((480,270,3),np.uint8);im[180:240,110:160]=180
    ok,encoded=cv2.imencode('.jpg',im);assert ok
    metrics=Q.visual_metrics(encoded.tobytes(),p['shots'][0])
    assert metrics['near_black_fraction']>.9
    assert 0<metrics['native_stage']['visible_ink_fraction']<.1
    assert Q.editorial_context(p,plan,p['shots'][0])['same_asset_scenes'][0]['id']=='b'
    def ask(prompt,images):
        assert 'native_stage' in prompt and 'CRITÉRIO EDITORIAL' in prompt
        assert 'Como funciona um processo?' in prompt and 'demonstrar mecanismo' in prompt
        assert 'same_asset_scenes' in prompt and 'não garantem variedade' in prompt
        return {'scenes':[{'id':s['id'],**{k:('FAIL' if s['id']=='a' and k=='quality' else 'PASS') for k in Q.RULES},
                           'observation':'O esquema tem apenas um bloco sem mecanismo visível.'} for s in p['shots']]}
    r=Q.assess(p,plan,'video',ask,lambda *a:encoded.tobytes())
    assert r['status']=='FAIL' and r['scenes'][0]['rules']['quality']=='FAIL'
    assert 'visual_metrics' in r['scenes'][0]['samples'][0]

def test_dark_real_footage_is_diagnostic_not_an_automatic_rejection():
    import cv2,numpy as np
    ok,b=cv2.imencode('.jpg',np.zeros((480,270,3),np.uint8));assert ok
    m=Q.visual_metrics(b.tobytes(),{'type':'video'})
    assert m['near_black_fraction']==1.0 and 'native_stage' not in m
    with pytest.raises(ValueError):Q.visual_metrics(b'not a jpeg',{'type':'video'})


def test_focus_adds_actual_word_and_middle_samples():
    s={'id':'a','type':'animation_clip','start':10,'end':16,'documentary_explanatory_focus':{'anchor':{'at':1.25},'start_frame':24,'end_frame':96}}
    assert Q.sample_times(s)==[10.9,11.25,11.983333,13.0,15.1]
    p={'shots':[s]}
    seen=[]
    def frame(path,t):
        seen.append(t)
        return b'\xff\xd8'+str(t).encode()
    def ask(prompt,images):
        assert len(images)==5
        assert 'explanatory_focus' in prompt
        return {'scenes':[{'id':'a',**{k:'PASS' for k in Q.RULES},'observation':'Alvo em região marcada e legível nos instantes amostrados.'}]}
    r=Q.assess(p,{},'video',ask,frame)
    r.update(video_sha256='v',props_sha256='p')
    assert seen==Q.sample_times(s) and Q.validate(r,p,'v','p')
    r['scenes'][0]['samples'].pop(1)
    with pytest.raises(ValueError):Q.validate(r,p,'v','p')


def test_context_carries_measured_dialogue_and_visual_obligation():
    p={'shots':[{'id':'a','type':'video','start':0,'end':2},{'id':'b','type':'video','start':2,'end':4}],
       'documentary_captions':[{'start':.2,'end':1.7,'words':[{'w':'Primeira'},{'w':'etapa'}]},{'start':2.1,'end':3.7,'words':[{'w':'Consequência'}]}]}
    plan={'necessidades_direcao':[{'id':'a','fatos':['f1'],'mostrar':'primeira etapa'},{'id':'b','fatos':['f2'],'mostrar':'consequência'}]}
    c=Q.editorial_context(p,plan,p['shots'][1])
    assert c['scene']['measured_caption_text']=='Consequência'
    assert c['previous']['measured_caption_text']=='Primeira etapa'
    assert c['previous']['factual_ids']==['f1'] and c['scene']['visual_obligation']=='consequência'


def test_all_sequential_focus_anchors_are_sampled():
    a={'anchor':{'at':1.25},'start_frame':24,'end_frame':96}
    b={'anchor':{'at':5.5},'start_frame':150,'end_frame':225}
    s={'id':'a','type':'animation_clip','start':10,'end':19,'documentary_explanatory_focus':a,'documentary_additional_foci':[b]}
    assert 11.25 in Q.sample_times(s) and 15.5 in Q.sample_times(s)
    assert 11.983333 in Q.sample_times(s) and 16.233333 in Q.sample_times(s)
