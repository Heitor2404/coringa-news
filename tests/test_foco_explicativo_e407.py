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


def test_real_encode_both_annotations(tmp_path):
    import subprocess,json,hashlib
    from src.v4.formatos.foco_explicativo_e407 import render
    src=tmp_path/'source.mp4';dst=tmp_path/'focused.mp4'
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=640x360:rate=30:duration=4','-c:v','libx264','-pix_fmt','yuv420p',str(src)],check=True,timeout=60)
    digest=hashlib.sha256(src.read_bytes()).hexdigest()
    p=plan();p.update(source_sha256=digest,source_start=0.,frames=120)
    c=p['cues'][0];c.update(start_frame=12,end_frame=55)
    p['cues'].append({**c,'start_frame':60,'end_frame':108,'mark':'pointer'})
    render(src,dst,0.,120,[0,456,1080,1062],p,digest)
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_streams','-of','json',str(dst)]))
    v=info['streams'][0]
    assert (v['width'],v['height'],int(v['nb_read_frames']))==(1080,1920,120)
    # Decode the actual marked frames, not merely camera pose math.
    import numpy as np
    for frame in (32,83):
        raw=subprocess.check_output(['ffmpeg','-v','error','-ss',str(frame/30),'-i',str(dst),'-frames:v','1','-f','rawvideo','-pix_fmt','rgb24','-'])
        a=np.frombuffer(raw,np.uint8).reshape(1920,1080,3)
        assert a[:440].max()<16 and a[1080:].max()<16
        gold=(a[:,:,0]>220)&(a[:,:,1]>160)&(a[:,:,1]<235)&(a[:,:,2]<90)
        assert gold.sum()>100
