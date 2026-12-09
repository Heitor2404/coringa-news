import pytest
from src.v4.formatos.foco_explicativo_e407 import validate,pose
def plan():
    return {'publish':False,'source_sha256':'a'*64,'source_start':2.,'frames':180,'origin':'CURADORIA_HUMANA','timing':'EDITORIAL_QA_SEM_VOZ','cues':[{'start_frame':12,'end_frame':168,'bbox':[.25,.3,.45,.65],'label':'parte','mark':'ellipse','zoom':2.,'observation':'Objeto físico visível nos quadros da fonte revisada.'}]}
def test_context_and_focus_preserve_target():
    p=plan();c=validate(p,'a'*64,2.,180)
    assert pose(c,0,1080,606)[0]==(0.,0.,1080.,606.)
    x,y,w,h=pose(c,90,1080,606)[0]
    assert w<1080 and h<606
    assert x<=.25*1080<.45*1080<=x+w and y<=.3*606<.65*606<=y+h
    assert pose(c,179,1080,606)[0]==(0.,0.,1080.,606.)
def test_no_unbound_or_unobserved_crop():
    p=plan()
    with pytest.raises(ValueError):validate(p,'b'*64,2.,180)
    with pytest.raises(ValueError):validate(p,'a'*64,3.,180)
    p['cues'][0]['bbox']=[0,0,2,1]
    with pytest.raises(ValueError):validate(p,'a'*64,2.,180)
def test_preserve_general_relation_when_large():
    p=plan();p['cues'][0]['bbox']=[.05,.1,.95,.9]
    assert pose(validate(p,'a'*64,2.,180),90,1080,606)[0]==(0.,0.,1080.,606.)
