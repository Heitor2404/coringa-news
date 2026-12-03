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
