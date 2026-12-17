import numpy as np
import pytest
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
    assert '[s0]trim=start_frame=0:end_frame=60,setpts=PTS-STARTPTS,setsar=1,format=yuv420p[o0]' in f
    assert 'crop=880:1000:100:400' in f and 'crop=1080:150:0:1770' in f

@pytest.mark.parametrize('lengths',[[4,4],[4,5,7,1,3,9,4,5,6,3,2,4,5,7,6,3,2,4,5]])
def test_real_ffmpeg_concat_with_rounding_sar(tmp_path,lengths):
    import subprocess,json
    # Reproduce the real failure: non-integral scaling of an even crop
    # changes sample aspect ratio unless EVERY branch is normalized.
    source=tmp_path/'src.mp4';out=tmp_path/'out.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=1080x1920:rate=30','-frames:v',str(sum(lengths)),'-c:v','libx264','-preset','ultrafast','-pix_fmt','yuv420p',str(source)],check=True,timeout=45)
    shots=[];cursor=0
    for i,n in enumerate(lengths):
        shots.append({'id':str(i),'start':cursor/30,'end':(cursor+n)/30});cursor+=n
    g={'crop':[18,552,1004,1608],'dest':[0,306,1080,1462]}
    fixes={str(i):g for i in (1,5,11,17) if i<len(lengths)}
    subprocess.run(['ffmpeg','-v','error','-threads','2','-i',str(source),'-filter_complex_threads','2','-filter_complex',R.filtergraph(shots,fixes),'-map','[out]','-an','-c:v','libx264','-preset','ultrafast','-pix_fmt','yuv420p','-r','30','-fps_mode','cfr',str(out)],check=True,timeout=45)
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_streams','-of','json',str(out)]))['streams'][0]
    assert (info['width'],info['height'],info['sample_aspect_ratio'],int(info['nb_read_frames']))==(1080,1920,'1:1',sum(lengths))
    assert info['avg_frame_rate']=='30/1'
