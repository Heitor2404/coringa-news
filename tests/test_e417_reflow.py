import numpy as np
from scripts import e417_reflow as R

def test_native_center_and_crop_all_content():
    a=np.zeros((R.H,R.W),np.uint8);a[450:1200,200:880]=200
    a[1150:1190,180:900]=200
    g,why=R.safe_geometry(a,native=True)
    assert why=='SAFE_BLANK_BORDER_ONLY'
    l,t,r,b=g['crop'];assert l<=180 and t<=450 and r>=900 and b>=1200
    assert abs(g['center_after_px']-R.USE/2)<=2
    assert g['height_gain_px']>60

def test_no_cut_through_labels_or_full_source():
    a=np.zeros((R.H,R.W),np.uint8);a[100:1800,100:980]=120
    assert R.safe_geometry(a)[0] is None
    a[:]=0;a[100:1700,:]=120
    assert R.safe_geometry(a)[0] is None

def test_filter_only_changes_failed_shot():
    shots=[{'id':'a','start':0,'end':2},{'id':'b','start':2,'end':5}]
    g={'crop':[100,400,980,1400],'dest':[0,280,1080,1500]}
    f=R.filtergraph(shots,{'b':g})
    assert '[s0]trim=start_frame=0:end_frame=60,setpts=PTS-STARTPTS[o0]' in f
    assert 'crop=880:1000:100:400' in f and 'crop=1080:150:0:1770' in f
