import hashlib,json
from pathlib import Path
from src.v4.formatos import foco_postvoice_e407 as F

def test_focus_applies_only_to_reviewed_clip_and_measured_word(tmp_path,monkeypatch):
    audio=tmp_path/'e202';audio.mkdir();a=b'voice';ah=hashlib.sha256(a).hexdigest();(audio/(ah+'.wav')).write_bytes(a)
    media=tmp_path/'animation_e213';media.mkdir();b=b'clip';h=hashlib.sha256(b).hexdigest();(media/(h+'.mp4')).write_bytes(b)
    asset='animation_e213/'+h+'.mp4';key='external_e406_fixture'
    rect=[0,450,1080,1350]
    monkeypatch.setitem(F.PA.POLICY['external_candidates'],key,{'reference_sha256':h,'external_source_rect_1080':rect})
    s={'id':'n','type':'animation_clip','start':0,'end':6,'asset':asset,'animation_proof':{'renderer':key,'sha256':h}}
    samples=[{'time':t} for t in (.2,.9,1.8,2.8,3.7,4.7,5.8)]
    focus={'anchor_phrase':['a','turbina'],'anchor_word_index':1,'bbox':[.4,.36,.55,.46],'essential_bbox':[.3,.32,.65,.52],'mark':'ellipse','first_sample':0,'last_sample':6,'observation':'A região central permanece visível nas amostras consecutivas do clipe.'}
    review={'sha256':h,'need_id':'n','status':'PASS','publish':False,'samples':samples,'focus':focus}
    rid=hashlib.sha256(json.dumps(review,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    plan={'publicar':False,'shots':[{**s,'animation_review':{'sha256':h,'art_review':review,'fatos':['f'],'acao':'mostrar','revisao_id':rid}}],'necessidades_direcao':[{'id':'n','fatos':['f'],'mostrar':'mostrar'}]}
    props={'shots':[s],'documentary_contract_version':'coringa.aderencia.e405.v1','private_review_only':True,'preview':True,'documentary_caption_origin':'PALAVRAS_MEDIDAS','scene_narration_asset':'e202/'+ah+'.wav','documentary_captions':[{'start':1.3,'end':2.2,'words':[{'w':'a'},{'w':'turbina'}]}]}
    identity={'publish':False,'routes':[{'id':'n','route':'CLEAN_ANIMATION','sha256':h}]}
    words=[{'w':'a','s':1.3,'e':1.5},{'w':'turbina','s':1.5,'e':2.0}]
    p,m,r=F.prepare(plan,props,identity,words,{'ok':True},tmp_path)
    assert r['applied']==['n']
    v=p['shots'][0]['documentary_explanatory_focus']
    assert v['anchor']['word']=='turbina' and v==m['routes'][0]['explanatory_focus']
    assert v['start_frame']<45<v['end_frame'] and p['scene_narration_asset']==props['scene_narration_asset']
    assert 'documentary_explanatory_focus' not in props['shots'][0]
    assert F.prepare(plan,props,identity,[],{'ok':True},tmp_path)[2]['applied']==[]
    assert F.prepare(plan,props,identity,words,{'ok':False},tmp_path)[2]['applied']==[]
    # Same bytes, two distinct reviewed regions and measured words, no new
    # visual-provider call. Both windows have room for a return to context.
    import copy
    p2=copy.deepcopy(plan);q2=copy.deepcopy(props)
    p2['shots'][0]['end']=10;q2['shots'][0]['end']=10
    packet=p2['shots'][0]['animation_review'];rv=packet['art_review']
    second={**focus,'anchor_phrase':['o','gerador'],'bbox':[.56,.36,.62,.46],'mark':'pointer'}
    rv['samples']=[{'time':t} for t in (.2,1.5,3,4.5,6,7.5,9.8)]
    rv['focus']=[second,focus]
    packet['revisao_id']=hashlib.sha256(json.dumps(rv,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    q2['documentary_captions'].append({'start':5.3,'end':6.2,'words':[{'w':'o'},{'w':'gerador'}]})
    words2=words+[{'w':'o','s':5.3,'e':5.5},{'w':'gerador','s':5.5,'e':6}]
    pp,mm,rr=F.prepare(p2,q2,identity,words2,{'ok':True},tmp_path)
    assert rr['rows'][0]['focus_count']==2
    seq=F.focus_sequence(pp['shots'][0])
    assert [x['anchor']['word'] for x in seq]==['turbina','gerador']
    assert seq[0]['end_frame']+6<=seq[1]['start_frame']
    assert seq[1:]==mm['routes'][0]['additional_foci']
    assert pp['scene_narration_asset']==q2['scene_narration_asset']
    assert len(F.focus_sequence(F.prepare(p2,q2,identity,words,{'ok':True},tmp_path)[0]['shots'][0]))==1
    (media/(h+'.mp4')).write_bytes(b'changed')
    assert F.prepare(plan,props,identity,words,{'ok':True},tmp_path)[2]['applied']==[]

def test_bad_sample_and_essential_region_refused():
    assert F.validate_proposal(None,[]) is None
    f={'anchor_phrase':['a','b'],'anchor_word_index':1,'bbox':[.4,.4,.6,.6],'essential_bbox':[.45,.45,.5,.5],'mark':'ellipse','first_sample':0,'last_sample':3,'observation':'A região visual tem descrição suficiente mas não contém o alvo.'}
    assert F.validate_proposal(f,[{}, {}, {}, {}]) is None


def test_laboratory_receipt_never_enters_production(monkeypatch,tmp_path):
    import pytest
    monkeypatch.delenv('GITHUB_REF',raising=False)
    with pytest.raises(ValueError,match='FOCUS-LAB-SCOPE'):
        F.prepare({'focus_lab_only':True},{},{'focus_lab_only':True},[],{},tmp_path,lab_review=True)


def test_competing_or_duplicate_focus_is_not_forced():
    a={'bbox':[0,0,.4,.4],'anchor':{'at':1.5},'start_frame':33,'end_frame':105,'mark':'ellipse'}
    b={'bbox':[.5,.5,.8,.8],'anchor':{'at':2.5},'start_frame':63,'end_frame':135,'mark':'pointer'}
    assert F.nonoverlapping([b,a])==[a]
    c={**b,'anchor':{'at':4},'start_frame':108,'end_frame':180}
    s=F.nonoverlapping([c,a])
    assert len(s)==2 and s[0]['end_frame']==102 and a['end_frame']==105
    assert F.validate_proposals([None]*4,[])==[]


def test_observed_focus_uses_review_and_literal_measured_label(monkeypatch):
    from src.v4.formatos import aderencia_motor_e405 as A
    geometry={'rect':[100,700,500,900],'target':[600,760,730,850],'media':[0,450,1080,1057.5]}
    monkeypatch.setattr(A,'_supplement_geometry',lambda *a:geometry)
    monkeypatch.setattr(A,'supplement_window',lambda *a:{'from':.85,'until':5})
    s={'id':'n','type':'photo','asset':'film_editorial/test.jpg','start':0,'end':5}
    review={'label':'turbina','sha256':'h'}
    words=[{'w':'a','s':1.1,'e':1.4},{'w':'turbina','s':1.5,'e':2.0}]
    caps=[{'start':1.1,'end':2.1,'words':[{'w':'a'},{'w':'turbina'}]}]
    v=F.observed_mark(s,review,words,caps,'h')
    assert v['anchor']['word']=='turbina' and v['window']['until']==3.3 and v['geometry']==geometry
    assert F.observed_mark({**s,'type':'video'},review,words,caps,'h') is None
    assert F.observed_mark({**s,'type':'video'},{**review,'target_motion':'STATIC_SCREEN_TARGET_REVIEWED'},words,caps,'h')
    assert F.observed_mark(s,{**review,'label':'gerador'},words,caps,'h') is None
    assert F.observed_mark(s,review,words+[{**words[-1],'s':3,'e':3.4}],caps,'h') is None


def test_stable_window_rejects_word_before_reviewed_interval():
    shot={'start':0,'end':6}
    samples=[{'time':179/30*z} for z in (.03,.16,.30,.46,.62,.78,.96)]
    p={'first_sample':3,'last_sample':6}
    assert F.stable_window(shot,p,samples,{'at':2.7})==(None,'NO_STABLE_ANCHORED_WINDOW')
    assert F.stable_window(shot,p,samples,{'at':3.4})[0]==(90,162)
