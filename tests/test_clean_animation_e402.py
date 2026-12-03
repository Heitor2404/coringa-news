import pytest
from src.v4.formatos.clean_animation_e402 import validate_export
def test_clean_export():
    sha='a'*64
    p={'schema':'coringa.clean.visual.private.v1','publish':False,'technical_gate':True,'editorial_text_baked':False,'sha256':sha,'dimensions':[720,1280],'fps':30,'frames':240,'stage':[0,315,720,785],'reserved_lanes_max_rgb':3,'visual_approval':'PENDING'}
    assert validate_export(p,sha)['caption_lane']==[66,1190,905,1340]
    for changes in ({'editorial_text_baked':True},{'sha256':'b'*64},{'reserved_lanes_max_rgb':9},{'stage':[0,315,720,900]},{'publish':True}):
        with pytest.raises(ValueError,match='CLEAN-PROOF'):validate_export({**p,**changes},sha)


def test_external_window_plan_preserves_source_and_requires_review():
    from src.v4.formatos.clean_animation_e402 import external_window_plan
    sha='a'*64
    review={'publish':False,'origin':'INSPECAO_ASSISTIDA_PRIVADA','decision':'EXPORTAR_CANDIDATO_PRIVADO',
        'source_sha256':sha,'literal_identity':False,'preserve_full_source':True,
        'rights_review':'CC0_VERIFICADO','action':'Demonstrar movimento de um componente',
        'inspection':'Fixture de revisão com observação de uma janela temporal definida.',
        'source_credit':'Example CC0 source','start_s':2,'end_s':10}
    p=external_window_plan(review,sha,1920,1080,15)
    assert p['source_rect']==[0,398,720,404]
    assert p['frames']==240 and not p['registered_candidate'] and not p['publish']
    for patch in ({'decision':'DOWNLOAD_OK'},{'source_sha256':'b'*64},{'rights_review':'PENDENTE'},
                  {'literal_identity':True},{'preserve_full_source':False},{'end_s':16}):
        with pytest.raises(ValueError):external_window_plan({**review,**patch},sha,1920,1080,15)
    with pytest.raises(ValueError,match='NATIVE-REVIEW'):external_window_plan(review,sha,1080,1920,15)
