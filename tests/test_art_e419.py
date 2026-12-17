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
    assert A.recovery({'type':'animation_clip','animation_proof':{'renderer':'native_e405_test'}},['E414-VAZIO'])=='ACQUIRE_REVIEWED_EXISTING_ANIMATION'
    assert A.recovery({'type':'photo','documentary_tela_e414':{'natureza':'tecnica'}},['E414-VAZIO'])=='PRESERVE_FACTUAL_CONTENT_REPLAN'
    assert A.recovery({'type':'video'},['E414-VAZIO'])=='WAN_IF_ELIGIBLE_ELSE_REPLACE'
    assert A.recovery({'type':'video'},[])=='KEEP_VERIFIED'
    assert A.recovery({'type':'photo','documentary_reported_fact':{}},['E414-VAZIO'])=='SAFE_PHOTO_REFRAME_OR_REPLACE'

def test_gpu_coordination_all_branches():
    from scripts.e412_gpu_voice import gpu_workflow_active
    assert gpu_workflow_active([{'id':2,'status':'queued','name':'Wan GPU','head_branch':'claude-new'}],1)
    assert not gpu_workflow_active([{'id':1,'status':'in_progress','name':'GPU'},{'id':2,'status':'completed','name':'Wan GPU'},{'id':3,'status':'in_progress','name':'CPU media audit'}],1)


def test_e420_rejects_worse_center_even_with_less_empty():
    before={'empty':.443,'off_center':.109,'side_empty':.0}
    after={'empty':.361,'off_center':.1244,'side_empty':.0}
    r=A.variant_verdict(before,after,['empty','center'],['empty','center'])
    assert r['status']=='REJECTED_REGRESSION' and not r['improved']

def test_e420_checks_remaining_errors_and_lateral_regression():
    before={'empty':.4,'off_center':.12,'side_empty':.05}
    partial={'empty':.22,'off_center':.06,'side_empty':.05}
    assert A.variant_verdict(before,partial,['empty','center'],['empty'])['status']=='PARTIAL_IMPROVEMENT_REPLAN'
    clean={'empty':.03,'off_center':.01,'side_empty':.03}
    assert A.variant_verdict(before,clean,['empty','center'],[])['technical_pass']
    assert not A.variant_verdict(before,{**clean,'side_empty':.20},['empty'],[])['technical_pass']
    assert A.variant_verdict(before,clean,['empty'],['new'])['status']=='REJECTED_REGRESSION'

def test_e420_measures_side_padding_and_uses_correct_authority():
    import numpy as np
    from scripts import e414_inspetor_tela as I
    f=np.full((I.H,I.W,3),120,np.uint8);f[:,:18]=0
    assert I.laterais(f)==(.2,0.)
    shot={'id':'a','type':'photo','start':0,'end':3,
          'documentary_tela_e414':{'modo':'COBERTURA','dims':[1080,1920],'camera':[[0,.5,.5,1.]]},
          'documentary_reported_fact':{'title':'factual'}}
    assert not I.tela_ativa(shot)
    assert I.planejado(shot) is None
    assert I.caixa(shot,1)==(0.,1.)
    assert I.inspecionar({'shots':[shot]})['cenas'][0]['erros']==['E420-AUTORIDADE-COMPOSICAO']

def test_e420_camera_hold_is_counted():
    from scripts import e414_inspetor_tela as I
    shot={'id':'a','type':'photo','start':0,'end':3,
          'documentary_tela_e414':{'modo':'APROXIMACAO','dims':[1920,1080],'camera':[[0,.5,.5,.6],[.5,.5,.5,.6]]}}
    assert I.planejado(shot)['inteiro_s']==3.

def test_e420_maps_preserve_small_relations_and_edge_pins():
    from src.v4.formatos.escala_cartografica_e409 import aproximar
    from tests.test_e413_estrutura import _mapa
    m=_mapa([55.,40.,65.,49.],[59.6,45.],'Mar de Aral')
    related={**m,'mostrar':'Mostrar a relação entre o lago e a cidade'}
    assert aproximar(related) is related
    edge=_mapa([55.,40.,65.,49.],[55.02,40.02],'Local')
    assert aproximar(edge) is edge

def test_e420_expansion_generalized_but_never_protected():
    from src.v4.formatos import expansao_e413 as X
    from tests.test_e413_estrutura import video
    square=video(wh=(1080,1080))
    assert X.elegivel(square)
    assert not X.elegivel(video(wh=(1080,1920)))
    square['candidate']['protect_source_text']=True
    assert not X.elegivel(square)
    assert not X.elegivel(video(titulo='Comparação antes depois'))


def test_e421_native_history_uses_exact_review_and_original_bytes_identity():
    from scripts import e419_source_art as S
    from src.v4.reuso_nativos_e406 import RULES
    from copy import deepcopy
    h='a'*64;renderer='native_e405_'+h[:24]
    shot={'id':'n3_2','animation_proof':{'sha256':h,'renderer':renderer},'start':0,'end':3}
    d={'publish':False,'packet':{'necessidade_id':'n3_2','sha256':h,'renderer':renderer,'acao':'acao','referencia':'https://example.org'},
       'entry':{'reference_sha256':h,'status':'CANDIDATO','allowed_actions':['acao'],'frames':90},
       'visual_review':{'publish':False,'status':'PASS','rules':dict.fromkeys(RULES,'PASS'),'sha256':h,'need_id':'n3_2'}}
    p={'source':'https://example.org','frames':90,'graph':{'publish':False}}
    assert S.native_binding(d,p,shot)
    for bad in ('fact','labels','composition'):
        q=deepcopy(d);q['visual_review']['rules'][bad]='FAIL'
        assert not S.native_binding(q,p,shot)
    assert not S.native_binding(d,{**p,'frames':89},shot)
    assert not S.native_binding(d,p,{**shot,'id':'another'})
    assert not S.native_binding(d,p,{**shot,'animation_proof':{'sha256':'b'*64,'renderer':renderer}})

def test_e421_one_native_index_includes_older_and_exact_runs():
    from scripts import e419_source_art as S
    class C:
        def get(self,p):
            assert 'page=1' in p
            def row(need,run,draft=True):return {'tag_name':f'review-e405-native-hidro-reversivel-{need}-{run}-1','draft':draft}
            return [row('n3-2',S.RUN-1),row('n3-2',S.RUN),row('n3-2',S.RUN+1,False),row('other',S.RUN)]
    rows=S.native_releases(C(),['n3_2'])['n3-2']
    assert len(rows)==2 and str(S.RUN) in rows[0]['tag_name']

def test_e421_real_photo_compositor_preserves_identity_and_rejects_overlays_with_other_authority():
    from scripts import e419_source_art as S
    props={'preview':True,'private_review_only':True,'documentary_media_preview':True,'documentary_hide_closed_captions':True}
    shot={'id':'x','type':'photo','start':3.,'end':6.,'asset':'film_editorial/x.jpg','headline':'IDENTIDADE','documentary_opening_title':True}
    p={'frames':90,'asset':shot['asset'],'tela':{'camera':[[0,.5,.5,1]]}}
    result=S.canonical_photo_props(props,shot,p)
    assert result['shots'][0]['headline']=='IDENTIDADE' and result['shots'][0]['documentary_opening_title']
    assert result['shots'][0]['start']==0 and result['duracao']==3
    assert shot['start']==3 and 'documentary_tela_e414' not in shot
    with pytest.raises(ValueError):S.canonical_photo_props(props,{**shot,'documentary_static_reveal':{'label':'x'}},p)
    with pytest.raises(ValueError):S.canonical_photo_props({**props,'scene_narration_asset':'voice.wav'},shot,p)
