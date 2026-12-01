import json
from src.v4.formatos.direcao_short_e306 import diagnosticar
from scripts.qa_documentario_integral_e254 import gate_direcao_short

def film(kind='photo'):
    return {'media':{'m':{'width':1920,'height':1080}},'shots':[
        {'id':str(i),'type':kind,'asset':'m','start':i*3.5,'end':(i+1)*3.5,
         'cues':[{'at':1,'label':'TITLE'}],'video_zoom':1.4} for i in range(18)]}

def test_slideshow_is_not_approved_by_camera_or_text_and_stops_before_tts(tmp_path):
    p=film();r=diagnosticar(p)
    assert r['status']=='REPLANEJAR' and r['passive_photo_s']==63
    assert r['longest_passive_s']==63 and r['shots'][0]['integral_canvas_fraction']==.3164
    (tmp_path/'props.json').write_text('{}')
    assert not gate_direcao_short(tmp_path,{'pronto_para_tts':True},p,phase='preflight')
    assert not (tmp_path/'props.json').exists()
    assert json.loads((tmp_path/'integral.json').read_text())['pronto_para_render_privado'] is False

def test_no_video_quota_and_no_automatic_approval():
    p=film();p['shots'][3]['type']='comparison'
    r=diagnosticar(p)
    assert r['pronto_para_analise_visual'] and not r['editorial_approval']
    assert 'SEQUENCIA_FOTOGRAFICA_LONGA_REVISAR' in r['issues']
    p=film('video');assert diagnosticar(p)['status']=='REVISAR'

def test_full_vertical_crop_candidate_is_grounded_and_not_a_passive_photo_exemption():
    from src.v4.formatos.filme_editorial import propor_recorte_foto
    h='a'*64;media={'width':1920,'height':1080,'expected_sha256':h}
    p=film();p['media']['m']=media
    p['shots'][0]['photo_roi_candidate']={'sha256':h,'revisao_id':'r','escala_origem':'xy_0_1','bbox':[.47,.44,.53,.49]}
    crop=propor_recorte_foto(p['shots'][0],media,(1920,1080))
    assert crop and crop['height']==1920
    r=diagnosticar(p);assert r['shots'][0]['observed_photo_crop_candidate'] and r['status']=='REPLANEJAR'


def test_integral_slideshow_is_blocked_in_plan_and_final_even_with_graphic_flags():
    from src.v4.formatos import aderencia_motor_e405 as A
    from src.v4.formatos.direcao_short_e306 import direcao_integral
    p=film();p.update(documentary_identity=A.IDENTITY,publicar=False,tipo='PROVA_VISUAL_PRIVADA',duracao=63)
    p['media']['m']['original_graphic']=True
    for s in p['shots']:s['graphic_original']=True
    assert 'SLIDESHOW_PASSIVO_INTEGRAL' in A.validar_plano(p)['errors']
    identity={'routes':[{'id':s['id'],'type':'photo','route':'TAIWAN_MEDIA'} for s in p['shots']]}
    p.update(preview=True,private_review_only=True,documentary_contract_version=A.VERSION)
    assert 'SLIDESHOW_PASSIVO_INTEGRAL' in A.fiscalizar_cenas(p,identity,[])['errors']
    assert direcao_integral(p)['quota'] is None

def test_integral_dynamic_candidate_is_not_an_editorial_approval_and_fragment_is_not_full():
    from src.v4.formatos.direcao_short_e306 import direcao_integral
    p=film()
    p['shots'][0].update(type='video',asset='v')
    p['media']['v']={'media_type':'photo','expected_sha256':'a'*64}
    assert direcao_integral(p)['status']=='FAIL'
    p['media']['v']['media_type']='video'
    r=direcao_integral(p);assert r['status']=='PENDING' and not r['editorial_approval']
    assert len(r['dynamic_candidates'])==1 and r['quota'] is None
    assert direcao_integral({'shots':film()['shots'][:1]})['status']=='NA'

def test_chart_requires_rendered_progress_to_count_not_a_static_svg():
    from src.v4.formatos.direcao_short_e306 import direcao_integral
    p=film();s=p['shots'][0];s.update(graphic_original=True,documentary_chart_trial={'kind':'area'})
    identity={'routes':[{'id':s['id'],'type':'photo','route':'NATIVE_CHART_ALTERNATIVE'}]}
    assert direcao_integral(p,identity=identity)['status']=='FAIL'
    q=[{'shot':s['id'],'progress':1}]
    assert direcao_integral(p,identity=identity,chart_probes=q)['status']=='FAIL'
    q.append({'shot':s['id'],'progress':.1})
    assert direcao_integral(p,identity=identity,chart_probes=q)['status']=='PENDING'
