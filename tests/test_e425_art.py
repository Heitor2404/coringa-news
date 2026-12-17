from src.v4.formatos.direcao_visual_e422 import arrival_event
from src.v4.formatos import plano as A

def test_arrival_is_not_an_arbitrary_progress_marker(monkeypatch):
    p={'formato':'atlas','duracao':5.,'palco':[{'t':0}],
       'rotulos':[{'nome':'A','lonlat':[0,0],'t0':.35,'t1':2.3},{'nome':'B','lonlat':[1,1],'t0':.55,'t1':5.}],
       'e425_arrival':{'origin':'A','nome':'B','lonlat':[1,1],'t':2.8}}
    monkeypatch.setattr(A,'camera_em',lambda k,t:{'zoom':2+t/3})
    monkeypatch.setattr(A,'projetar',lambda *args:(540,900))
    assert arrival_event(p)==2.8
    assert 2.8 in A.eventos(p)
    p['e425_arrival']['lonlat']=[2,2]
    assert arrival_event(p) is None
    p['e425_arrival']['lonlat']=[1,1]
    monkeypatch.setattr(A,'camera_em',lambda k,t:{'zoom':2.})
    assert arrival_event(p) is None
