import copy
from src.v4.formatos import sinalizacao_e444 as S

H='a'*64

def fixture(kind='circle',moving=False):
    shot={'id':'n','type':'video' if moving else 'photo','start':0,'end':5,
          'asset':'film_editorial/'+H+('.mp4' if moving else '.jpg'),
          'source_dimensions':[1080,1920],'documentary_cinema_style':True,
          'documentary_clean_credit':{'private_only':True},
          'documentary_tela_e414':{'schema':'coringa.tela.v1','sha256':H,
            'dims':[1080,1920],'modo':'COBERTURA','camera':[[0,.5,.5,1],[5,.56,.52,1.15]]}}
    target=[.40,.42,.51,.49];other=[.08,.57,.14,.65]
    review={'schema':'coringa.motion.attached.review.v1','publish':False,'sha256':H,
          'need_id':'n','fact_ids':['f'],'review_ref':'source-review-1',
          'source_dimensions':[1080,1920],'target':target,'protected':[target,other],
          'overlay_safe_regions':[[.65,.39,.95,.48]],'label':'turbina'}
    if kind!='circle' or moving:
        shape={'schema':'coringa.signal.geometry.review.private.v1','kind':kind,
               'publish':False,'review_ref':review['review_ref'],'fact_ids':['f'],
               'observation':'Fixture de teste de geometria, não é uma aprovação factual real.'}
        review['signal_e444']=shape
        if kind in S.PATHS:
            points=[[.42,.44],[.48,.44],[.49,.47]]
            shape['points']=points
        if kind in S.LABELS:
            if kind=='alert':review['label']='risco'
            if kind=='prohibition':review['label']='proibido'
            if kind=='measurement':review['label']='50 km';shape['quantity_review_id']='verified-q'
            shape.update(label=review['label'],label_slot=[.65,.39,.94,.48])
        if moving:
            review.update(target_motion='TRACKED_SOURCE_TARGET_REVIEWED',source_in=0,reviewed_span=5)
            pts=shape.pop('points',[])
            shape['keyframes']=[{'source_at':i*.25,'target':[target[0]+i*.002,target[1],target[2]+i*.002,target[3]],
                                  'protected':[[target[0]+i*.002,target[1],target[2]+i*.002,target[3]],other],
                                  'points':[[x+i*.002,y] for x,y in pts]} for i in range(21)]
    anchor={'schema':'coringa.motion.anchor.private.v1','publish':False,'at':1.5,'word':review['label'].split()[0]}
    return shot,review,anchor

def test_static_observation_on_moving_camera_matches_projected_source():
    s,r,a=fixture();v=S.source_receipt(s,r,a)
    assert v and v['publish'] is False and v['sha256']==H
    c=v['cues'][0];f,g=c['frames'][0],c['frames'][-1]
    assert f['target']!=g['target']
    x,y,w,h=S.camera(s['documentary_tela_e414'],f['frame']/30)
    assert f['target']==[round(x+r['target'][0]*w,3),round(y+r['target'][1]*h,3),round(x+r['target'][2]*w,3),round(y+r['target'][3]*h,3)]
    assert c['window']['from']<=1.5<c['window']['until'] and c['window']['until']-1.5>=1.4
    props={'documentary_caption_origin':'PALAVRAS_MEDIDAS','documentary_hide_closed_captions':True,
           'scene_narration_asset':'test','documentary_captions':[{'start':1.4,'end':2,'words':[{'w':'turbina'}]}]}
    assert S.valid_receipt(s,v,props)
    tampered=copy.deepcopy(v);tampered['cues'][0]['frames'][0]['target'][0]+=20
    assert not S.valid_receipt(s,tampered,props)

def test_explicit_shaped_receipts_only_when_bound_and_safe():
    for kind in S.KINDS:
        s,r,a=fixture(kind)
        v=S.source_receipt(s,r,a)
        assert v and v['cues'][0]['kind']==kind,kind
        if kind!='circle':
            bad=copy.deepcopy(r);bad['signal_e444']['fact_ids']=['invented']
            assert S.source_receipt(s,bad,a) is None

def test_tracked_motion_needs_samples_and_disallows_extrapolation():
    s,r,a=fixture('arrow',True)
    v=S.source_receipt(s,r,a)
    assert v
    c=v['cues'][0]
    assert c['frames'][0]['points']!=c['frames'][-1]['points']
    bad=copy.deepcopy(r);bad['signal_e444']['keyframes']=bad['signal_e444']['keyframes'][::4]
    assert not S.source_receipt(s,bad,a)
    bad=copy.deepcopy(r);bad['signal_e444']['keyframes']=bad['signal_e444']['keyframes'][:8]
    assert not S.source_receipt(s,bad,a)
    bad=copy.deepcopy(r);bad['target_motion']='STATIC_SCREEN_TARGET_REVIEWED'
    assert not S.source_receipt(s,bad,a)

def test_reject_text_collision_missing_source_and_unverified_quantity():
    s,r,a=fixture()
    bad=copy.deepcopy(r);bad['target']=[.2,.15,.5,.22]
    assert S.source_receipt(s,bad,a) is None
    assert S.source_receipt({**s,'asset':'film_editorial/'+'b'*64+'.jpg'},r,a) is None
    assert S.source_receipt({**s,'documentary_recovery_preview':True},r,a) is None
    s,r,a=fixture('measurement');del r['signal_e444']['quantity_review_id']
    assert S.source_receipt(s,r,a) is None

def test_no_generic_signal_without_reviewed_geometry():
    s,r,a=fixture('dotted_line');del r['signal_e444']['points']
    assert S.source_receipt(s,r,a) is None
    s,r,a=fixture('prohibition');r['signal_e444']['label']=r['label']='montanha'
    assert S.source_receipt(s,r,a) is None
    s,r,a=fixture('tracked_label');r['signal_e444']['label_slot']=[.41,.43,.51,.49]
    assert S.source_receipt(s,r,a) is None
