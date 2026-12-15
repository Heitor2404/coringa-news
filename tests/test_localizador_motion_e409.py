from scripts.qa_e409_localizadores import unwrap,viewport
from scripts.qa_e409_localizador_motion import camera,FRAMES,CAMERA_END,ease
import pytest

def test_camera_is_continuous_and_keeps_points_on_real_raster():
    b=(60,-85,300,85)
    s={'points':[{'lon':-175.3841,'lat':-20.5532},{'lon':-152,'lat':63.8333}],'min_width_deg':85}
    boxes=[camera(s,(None,None,b),i)[0] for i in range(FRAMES)]
    ws=[v[2]-v[0] for v in boxes]
    assert ws[0]>ws[CAMERA_END]
    assert all(y<=x+1e-9 for x,y in zip(ws,ws[1:]))
    assert all(v[0]>=60/360-1e-9 and v[2]<=300/360+1e-9 for v in boxes)
    assert boxes[CAMERA_END]==boxes[-1]
    assert ease(-1)==0 and ease(2)==1
