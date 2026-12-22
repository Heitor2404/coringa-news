import copy
import pytest
from src.v4.formatos import relation_camera_e446 as R,plano as A

def _plan():
    return {'duracao':5.,'palco':[{'t':0.,'tipo':'mapa','camera':{'foco':[242.8264,32.7142],'ancora':[710.,640.],'zoom':2.23},'inicio_deriva':1.8,'dur_deriva':2.6,'deriva':1.45/2.6,'zoom_teto':3.68}],
            'rotulos':[{'nome':'Hunga Tonga','lonlat':[184.6159,-20.5532],'t0':.1,'t1':1.85,'estilo':'ponto'},{'nome':'San Diego','lonlat':[242.8264,32.7142],'t0':.22,'t1':5.,'estilo':'ponto'}]}

def test_e445_bad_layout_replaced_by_stable_local_labels_and_hold():
    p=_plan();p['e446_relation']=R.choose(p)
    assert R.choose(p)=={'Hunga Tonga':'above','San Diego':'left'}
    assert A.camera_em(p['palco'],0)==A.camera_em(p['palco'],1.79)
    assert A.camera_em(p['palco'],4.5)==A.camera_em(p['palco'],4.9)
    q=copy.deepcopy(p)
    q['palco'][0]['camera']['ancora']=[780,920]
    with pytest.raises(ValueError,match='STABLE-LOCAL-LABEL'):
        R.choose(q)
    props={**p,'documentary_layout':True,'seguro':R.safe_area(),'e422_relation':{'names':['Hunga Tonga','San Diego']}}
    req=R.request(p,props,start=0,duration=5.)
    assert len(req['poses'])==150 and len(req['poses'][30]['labels'])==2
    assert req['poses'][-1]['zoom']-req['poses'][0]['zoom']>1.4
    assert all(R.legal(x['labels'],req['safe']) for x in req['poses'])
    rendered={'schema':'coringa.cartography.relation-render.e446.v1','publish':False,'human_approval':'PENDING',
              'semantic_approval':False,'props_sha256':'a','video_sha256':'b','mode':req['mode'],
              'frames':[{**f,'pitch':0,'bearing':0} for f in copy.deepcopy(req['poses'])]}
    assert R.validate_render(req,rendered,props_sha='a',video_sha='b',expected=150)
    rendered['frames'][30]['labels'][0]['box'][0]+=200
    with pytest.raises(ValueError,match='PROJECTION'):R.validate_render(req,rendered,props_sha='a',video_sha='b',expected=150)
    with pytest.raises(ValueError,match='BINDING'):R.validate_render(req,rendered,props_sha='a',video_sha='other',expected=150)

def test_e446_actual_registered_relation_preserves_original_fiscal():
    import json
    from scripts import qa_e409_native_commercial as M
    from src.v4.formatos import mapa_relacao_e415 as MR,ponte_mapa_atlas as B
    spec=next(x for x in json.loads(M.REG.read_text())["cases"] if x["id"]=="tonga_pacifico_registros")
    spec={**spec,"points":[spec["points"][0],next(x for x in spec["points"] if x["name"]=="San Diego")]}
    # This integration test intentionally needs committed raster assets; the
    # render command also exercises the full native fiscal independently.
    if not A.RASTER_DIR.is_dir():pytest.skip("native raster assets absent")
    ch,p,receipt=MR.planejar(spec,span=M.SPAN)
    assert receipt['mode']=='PLANAR_READABLE_RELATION'
    assert B.verificar_plano(p,0,M.SPAN)['rasters_ativos']
    assert ch['relation_context']['scope']=='GEOGRAPHIC_RELATION_NOT_MEASURED_PATH'
