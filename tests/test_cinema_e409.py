import pytest
from src.v4.formatos.legenda_cinematografica_e409 import anexar_tempos
from src.v4.formatos.portao_visual_e408 import avaliar

def test_measured_words_keep_anchors_and_phrase():
    words=[{'w':'O','s':.1,'e':.22},{'w':'TIBETE','s':.3,'e':.62},{'w':'MUDA','s':.7,'e':1.0}]
    group={'start':.04,'end':1.12,'words':[{'w':w['w'],'hl':i==1} for i,w in enumerate(words)]}
    out=anexar_tempos([group],words,2,{'titulo':'O Tibete','narracao':{'fatos':[{'texto':'O Tibete é alto.'}]}})
    assert [w['w'] for w in out[0]['words']]==['O','TIBETE','MUDA']
    assert [w['display'] for w in out[0]['words']]==['O','Tibete','muda']
    assert [(w['s'],w['e']) for w in out[0]['words']]==[(.1,.22),(.3,.62),(.7,1.)]
    assert out[0]['words'][1]['hl'] is True
    assert 's' not in group['words'][0]

def test_reject_unbound_transcript():
    with pytest.raises(ValueError,match='VINCULO'):
        anexar_tempos([{'start':0,'end':1,'words':[{'w':'A'}]}],[{'w':'B','s':.1,'e':.9}],1)

def test_replan_instead_of_fake_fill():
    p={'shots':[{'id':'x','type':'video','asset':'test'}]}
    i={'routes':[{'id':'x','type':'video','route':'TAIWAN_MEDIA'}]}
    r=avaliar(p,i,[{'shot':'x','media':[0,450,1080,1057.5],'fits':True}],[{'shot':'x','near_black_fraction':.67}])
    assert not r['ok']
    assert r['repair_requests'][0]['no_unverified_crop']
    assert 'SUBSTITUIR_POR_MIDIA_PERTINENTE' in r['repair_requests'][0]['alternatives']
    assert r['repair_requests'][0]['reuse_first']


def test_local_facility_needs_real_detail_not_regional_pin():
    from src.v4.formatos.escala_cartografica_e409 import detalhe,validar_camera
    from scripts.qa_atlas_multiscale import escalas
    m={'objective':'localizacao','title':'Aeroporto de Lhasa','atlas':{'label':'Aeroporto de Lhasa','lonlat':[90.911951,29.298001],'roi':[90,28,92,31]}}
    d=detalhe(m);r=d['atlas']['roi']
    assert r[2]-r[0]<.08 and r[3]-r[1]<.05
    assert d['atlas']['lonlat']==m['atlas']['lonlat']
    assert m['atlas']['roi']==[90,28,92,31]
    specs=escalas(r,d['delta'],fonte_continua=True,max_tile_zoom=14)
    assert specs[-1]['zoom']>=12 and all(x['dataset']=='s2_2016' and x['tiles']<=100 for x in specs)
    with pytest.raises(ValueError,match='ZOOM-INSUFICIENTE'):
        validar_camera(d,{'zoom_fim':7},[])
    with pytest.raises(ValueError,match='SEM-BASE-NATIVA'):
        validar_camera(d,{'zoom_fim':12.2},[])
    validar_camera(d,{'zoom_fim':12.2},[{'dataset':'s2_2016','fonte':{'zoom_tiles':13}}])

def test_country_does_not_inherit_installation_zoom():
    from src.v4.formatos.escala_cartografica_e409 import detalhe
    m={'objective':'localizacao','title':'Tibete','atlas':{'label':'Tibete','lonlat':[90,30],'roi':[80,26,100,38]}}
    assert detalhe(m)==m

def test_early_geometry_rejects_wide_integral_but_keeps_portrait():
    from src.v4.formatos.ponte_cobertura_filme import ocupacao_cinematografica
    def entry(w,h):
        return {'kind':'video','candidate':{'aquisicao':{'width':w,'height':h}},'framing':None}
    assert ocupacao_cinematografica(entry(1920,1080))<.45
    assert ocupacao_cinematografica(entry(1080,1920))==1.

def test_integrated_review_receipt_rejects_mismatched_original(tmp_path,monkeypatch):
    from scripts import qa_e409_laboratorio_integrado as L
    import json,hashlib
    stage=tmp_path/'stage';stage.mkdir()
    inp=tmp_path/'inputs';inp.mkdir()
    monkeypatch.setattr(L,'INPUT',inp)
    old=stage/'revisao.json';old.write_text('original')
    revised=inp/'revisao.json';revised.write_text('recovered')
    h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    receipt={'source_run':L.M.RUN,'recovery_run':48867792174,'publish':False,
             'changed_candidates':15,'original_sha256':'wrong','report_sha256':h(revised)}
    (inp/'receipt.json').write_text(json.dumps(receipt))
    with pytest.raises(ValueError,match='RECEIPT'):
        L.apply_restored_reviews(stage)
    assert old.read_text()=='original'
    receipt['original_sha256']=h(old)
    (inp/'receipt.json').write_text(json.dumps(receipt))
    assert L.apply_restored_reviews(stage)['changed_candidates']==15
    assert old.read_text()=='recovered'


def test_local_facility_clean_map_preserves_mandatory_attribution_and_source_plan():
    from src.v4.formatos.ponte_mapa_atlas import layout_documental_privado
    props={'palco':[{'tipo':'mapa'}], 'camadas':[],
           'rotulos':[{'estilo':'ponto','nome':'Instalação','lonlat':[90,29]}],
           'rotas':[],'destaques':[],
           'creditos':{'datasets':{'s2_2016':'EOX attribution','ne_vetor':'Courtesy'},
                       'obrigatorias':['s2_2016']}}
    facility={'schema':'coringa.e409.facility_detail.v1','publish':False}
    original=layout_documental_privado(props)
    assert original['rotulos']==props['rotulos']
    clean=layout_documental_privado(props,facility_detail=facility)
    assert clean['facility_clean_layout'] and not clean['rotulos']
    assert clean['facility_locator']['nome']=='Instalação' and clean['facility_locator']['lonlat']==[90,29]
    assert clean['creditos']['datasets']=={'s2_2016':'EOX attribution'}
    assert props['rotulos'] and 'ne_vetor' in props['creditos']['datasets']
    with pytest.raises(ValueError,match='SCOPE'):
        layout_documental_privado({**props,'rotas':[{}]},facility_detail=facility)


def test_clean_map_rebinding_rejects_wrong_need_or_camera():
    from scripts.qa_e409_laboratorio_integrado import bind_clean_map,M
    from copy import deepcopy
    sha='a'*64
    old={'need_id':'n10_1'}
    d={'necessidade_id':'n10_1','fatos':['f10'],'mostrar':'localizar'}
    f={'min_final_zoom':12}
    r={'publish':False,'case_id':M.CASE,'need_id':'n10_1','fatos':['f10'],'mostrar':'localizar','facility_detail':f}
    p={'publish':False,'review':r,'camera':{'zoom_fim':12.763},'rasters':[{'dataset':'s2_2016','fonte':{'zoom_tiles':13}}]}
    q={'video_sha256':sha,'facility_clean_layout':True,'editorial_title_baked':False,'facility_detail':{**f,'camera_final_zoom':12.763}}
    s={'source_run':M.RUN,'publish':False,'authorizes_production':False,'status':'RENDERED_DIAGNOSTIC_ONLY',
       'facility_clean_layout':True,'need_id':'n10_1','video_sha256':sha,'camera_zoom':12.763}
    assert bind_clean_map(old,d,p,s,q,p,sha)=={**d,'expected_sha256':sha}
    with pytest.raises(ValueError,match='BINDING'):
        bind_clean_map(old,d,p,{**s,'need_id':'different'},q,p,sha)
    with pytest.raises(ValueError,match='OBLIGATION'):
        bind_clean_map(old,d,p,s,q,{**p,'camera':{'zoom_fim':13}},sha)
    with pytest.raises(ValueError,match='BINDING'):
        bind_clean_map(old,d,p,s,{**q,'facility_clean_layout':False},p,sha)


def test_facility_locator_checks_entire_camera_motion_and_rejects_overlap():
    from src.v4.formatos.ponte_mapa_atlas import validar_localizador_instalacao
    from src.v4.formatos import plano as A
    roi=[90.88,29.27,90.94,29.32]
    camera=A.camera_roi(roi,[100,620,880,600],14)
    p={'palco':[{'t':0,'camera':camera,'deriva':0}],
       'facility_locator':{'nome':'Aeroporto','lonlat':[90.91,29.298],'box':[150,400,770,466]}}
    q=validar_localizador_instalacao(p,0,5,roi)
    assert q['frames_checked']==150 and q['min_gap_to_roi_px']>=20
    p['facility_locator']['box']=[150,780,770,846]
    with pytest.raises(ValueError,match='OVERLAP'):
        validar_localizador_instalacao(p,0,5,roi)
