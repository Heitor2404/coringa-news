import pytest
from src.v4.formatos.clean_animation_e402 import validate_export
def test_clean_export():
    sha='a'*64
    p={'schema':'coringa.clean.visual.private.v1','publish':False,'technical_gate':True,'editorial_text_baked':False,'sha256':sha,'dimensions':[720,1280],'fps':30,'frames':240,'stage':[0,315,720,785],'reserved_lanes_max_rgb':3,'visual_approval':'PENDING'}
    assert validate_export(p,sha)['caption_lane']==[66,1190,905,1340]
    for changes in ({'editorial_text_baked':True},{'sha256':'b'*64},{'reserved_lanes_max_rgb':9},{'stage':[0,315,720,900]},{'publish':True}):
        with pytest.raises(ValueError,match='CLEAN-PROOF'):validate_export({**p,**changes},sha)
