from src.v4.formatos import superficie_divisivel_e409 as S
from src.v4.formatos.filme_editorial import propor_recorte_foto,resolver_video_documental_e409

def test_surface_presentation_keeps_real_square_and_source_binding():
    sha='a'*64
    roi={'bbox':[.1,0,.9,1],'sha256':sha,'revisao_id':'review','escala_origem':'xy_0_1','superficie_divisivel':True,'apresentacao_e410':True}
    q=propor_recorte_foto({'photo_roi_candidate':roi},{'expected_sha256':sha},(5184,3456))
    assert q['height']==1080 and q['surface_roi']==roi['bbox'] and q['surface_sha256']==sha
    assert propor_recorte_foto({'photo_roi_candidate':roi},{'expected_sha256':'b'*64},(5184,3456)) is None
    contract={'modo':'relacao_observada','sha256_origem':sha,'inspecao':'Revisao real de uma superficie vista nos dois quadros.',
        'pontos':[{'at':at,'fonte_s':at,'elementos':[{'nome':'terreno','bbox':[.1,0,.9,1]}]} for at in (0.,1.9)]}
    shot={'type':'video','start':0,'end':2.,'source_in_seconds':0.,'video_zoom':1,'video_framing':contract}
    q=resolver_video_documental_e409(shot,{'expected_sha256':sha},(3840,2160),necessidade={'mostrar':'Mostrar terreno','necessidade':'registro'},adaptativo=True,apresentacao_e410=True)
    assert q['documentary_viewport']=='1:1' and q['roi_contida']==[.1,0,.9,1]
    assert q['ampliacao']<=1.25

def test_no_square_when_not_contained():
    assert S.recorte_contido({'bbox':[0,0,.1,1]},(3840,2160),alturas=(1080,)) is None
