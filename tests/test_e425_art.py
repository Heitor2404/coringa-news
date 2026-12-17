from src.v4.formatos.direcao_visual_e422 import arrival_event
from src.v4.formatos import plano as A

def test_arrival_is_not_an_arbitrary_progress_marker(monkeypatch):
    p={'formato':'atlas','duracao':5.,'palco':[{'t':0}],'beats':[],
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

def test_window_nomination_covers_temporal_regions_without_coverage():
    import numpy as np
    from src.v4.formatos.janelas_animacao_e425 import nominees
    a=np.full((126,90,160),95,np.uint8)
    a[18:26,:,30:50]=160
    a[90:98,:,80:120]=180
    r=nominees(a,63.)
    assert len(r)==5 and all(x['start']+x['duration']<=63 for x in r)
    assert r[0]['start']<12 and r[-1]['start']>=45
    assert all(x['semantic_approval'] is False for x in r)
