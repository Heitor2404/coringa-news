import numpy as np
from scripts.e443_wan_review import pixel_metrics

def test_empty_edges_rejected_but_full_frame_motion_passes():
    rng=np.random.default_rng(42)
    f=rng.integers(50,240,(8,40,24,3),dtype=np.uint8)
    assert pixel_metrics(f)['errors']==[]
    f[:,:8]=0
    assert 'PERSISTENT_EDGE_VOID' in pixel_metrics(f)['errors']

def test_black_and_frozen_frames_rejected():
    f=np.full((8,40,24,3),100,dtype=np.uint8)
    assert 'FROZEN_SEQUENCE' in pixel_metrics(f)['errors']
    f[0]=0
    assert 'BLACK_FRAME' in pixel_metrics(f)['errors']
