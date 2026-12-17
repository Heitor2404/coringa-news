import pytest
from src.v4.formatos import art_e419 as A,tela_e414 as T

def test_reviewed_still_uses_bounded_portrait_without_losing_roi():
    p=A.photo_cover((1024,768),[[.4,.12,.6,.88]],3.6)
    assert p and p['camera'][0][3]==2.5
    cam=p.pop('camera');q={'modo':'COBERTURA','natureza':'comum','dims':[1024,768],'camera':cam,'foto_roi_e419':p}
    assert A.check_photo(q)
    q['camera'][1][1]=.1
    assert not A.check_photo(q)

def test_unreviewed_or_too_wide_never_crops():
    assert A.photo_cover((1024,768),[],3.6) is None
    assert A.photo_cover((1024,768),[[0,0,1,1]],3.6) is None
    assert A.photo_cover((1322,743),[[.1,.1,.9,.9]],3.6) is None
    assert A.photo_cover((640,480),[[.4,.3,.6,.7]],3.6) is None
    assert A.photo_cover((1920,1519),[[.3,.1,.6,.9]],3.6,content=[.4,0,1,1]) is None

def test_integrated_planner_and_validator():
    e={'kind':'photo','cap':3.6,'candidate':{'aquisicao':{'width':1024,'height':768,'sha256':'a'*64}},'framing':{'pontos':[{'at':0,'area_essencial':[.4,.12,.6,.88]}]}}
    q=T.planejar(e,rapido=True)
    assert q['modo']=='COBERTURA' and q['preenchimento_medio']==1 and not q['vazio_evitavel']
    assert T.conferir(q,'a'*64,(1024,768))['foto_roi_e419']
    e['candidate']['titulo']='satellite map';q=T.planejar(e,rapido=True)
    assert 'foto_roi_e419' not in q

def test_route_protects_data_and_existing_review():
    assert A.recovery({'type':'animation_clip'},['E414-VAZIO'])=='RECOMPOSE_NATIVE_GRAPH_NEW_REVIEW'
    assert A.recovery({'type':'photo','documentary_tela_e414':{'natureza':'tecnica'}},['E414-VAZIO'])=='PRESERVE_FACTUAL_CONTENT_REPLAN'
    assert A.recovery({'type':'video'},['E414-VAZIO'])=='WAN_IF_ELIGIBLE_ELSE_REPLACE'
    assert A.recovery({'type':'video'},[])=='KEEP_VERIFIED'
    assert A.recovery({'type':'photo','documentary_reported_fact':{}},['E414-VAZIO'])=='SAFE_PHOTO_REFRAME_OR_REPLACE'

def test_gpu_coordination_all_branches():
    from scripts.e412_gpu_voice import gpu_workflow_active
    assert gpu_workflow_active([{'id':2,'status':'queued','name':'Wan GPU','head_branch':'claude-new'}],1)
    assert not gpu_workflow_active([{'id':1,'status':'in_progress','name':'GPU'},{'id':2,'status':'completed','name':'Wan GPU'},{'id':3,'status':'in_progress','name':'CPU media audit'}],1)
