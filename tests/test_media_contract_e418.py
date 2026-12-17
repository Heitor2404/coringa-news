import json,subprocess
from pathlib import Path
import pytest
from scripts import media_contract_e418 as M
from scripts import e417_reflow as R

def test_timeline_rejects_gaps_overlaps_duplicates_and_fractional_frames():
    a={'id':'a','start':0,'end':4/30};b={'id':'b','start':4/30,'end':8/30}
    assert M.timeline([a,b],8/30)==[('a',0,4),('b',4,8)]
    for bad in ([a,{**b,'start':5/30}],[a,{**b,'start':3/30}],[a,{**b,'id':'a'}],[a,{**b,'end':8.5/30}], [{**a,'start':1/30},b]):
        with pytest.raises(ValueError):M.timeline(bad)
    with pytest.raises(ValueError):M.timeline([a,b],9/30)

@pytest.fixture(scope='module')
def film(tmp_path_factory):
    p=tmp_path_factory.mktemp('media')/'src.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=1080x1920:rate=30','-frames:v','8','-c:v','libx264','-preset','ultrafast','-pix_fmt','yuv420p','-vf','setsar=1',str(p)],check=True,timeout=45)
    return p

def test_decoded_contract(film):
    q=M.verify(film,8)
    assert q['frames']==8 and q['pts_contiguous'] and q['sar']=='1:1'
    with pytest.raises(ValueError,match='FRAME_COUNT'):M.verify(film,7)
    with pytest.raises(ValueError,match='STREAM_CONTRACT'):M.verify(film,8,audio='require')

def test_atomic_output_and_error_cleanup(film,tmp_path):
    out=tmp_path/'out.mp4';tmp=tmp_path/'out.part.mp4'
    cmd=['ffmpeg','-v','error','-i',str(film),'-c','copy',str(tmp)]
    with pytest.raises(ValueError,match='FRAME_COUNT'):M.encode_atomic(cmd,tmp,out,9)
    assert not tmp.exists() and not out.exists()
    q=M.encode_atomic(cmd,tmp,out,8)
    assert not tmp.exists() and M.digest(out)==q['video_sha256']
    with pytest.raises(ValueError,match='ATOMIC_PATH'):M.encode_atomic(cmd,tmp,out,8)

def test_sar_and_rate_are_not_silently_repaired(film,tmp_path):
    out=tmp_path/'bad.mp4'
    subprocess.run(['ffmpeg','-v','error','-i',str(film),'-vf','setsar=4/3','-an','-c:v','libx264','-preset','ultrafast',str(out)],check=True,timeout=45)
    with pytest.raises(ValueError,match='SAR_CONTRACT'):M.verify(out,8)
    rate=tmp_path/'rate.mp4'
    subprocess.run(['ffmpeg','-v','error','-i',str(film),'-r','25','-an','-c:v','libx264','-preset','ultrafast',str(rate)],check=True,timeout=45)
    with pytest.raises(ValueError,match='FORMAT_CONTRACT'):M.verify(rate,8)

def test_exact_frame_order_across_cut_boundaries(tmp_path):
    # Lossless encoding makes decoded pixel identity a stronger check than count.
    p=tmp_path/'src.mp4';out=tmp_path/'joined.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=1080x1920:rate=30','-frames:v','9','-c:v','libx264','-crf','0','-preset','ultrafast','-vf','setsar=1',str(p)],check=True,timeout=45)
    shots=[{'id':str(i),'start':a/30,'end':b/30} for i,(a,b) in enumerate([(0,1),(1,5),(5,9)])]
    subprocess.run(['ffmpeg','-v','error','-threads','2','-i',str(p),'-filter_complex_threads','2','-filter_complex',R.filtergraph(shots,{}),'-map','[out]','-c:v','libx264','-crf','0','-preset','ultrafast','-r','30','-fps_mode','cfr',str(out)],check=True,timeout=45)
    def hashes(f):
        x=subprocess.check_output(['ffmpeg','-v','error','-i',str(f),'-an','-f','framemd5','-'],text=True,timeout=45)
        return [l.split(',')[-1].strip() for l in x.splitlines() if l and not l.startswith('#')]
    assert len(hashes(p))==9 and hashes(p)==hashes(out)
    assert M.verify(out,9)['pts_contiguous']

def test_full_range_420_is_not_a_format_failure(film,tmp_path):
    out=tmp_path/'full-range.mp4'
    subprocess.run(['ffmpeg','-v','error','-i',str(film),'-vf','scale=in_range=tv:out_range=pc,format=yuv420p','-color_range','pc','-an','-c:v','libx264','-preset','ultrafast',str(out)],check=True,timeout=45)
    receipt=M.verify(out,8)
    assert receipt['pixel_format'] in M.PIXEL_FORMATS and receipt['color_range']=='pc'
    assert receipt['status']=='PASS' and receipt['frames']==8 and receipt['pts_contiguous']

def test_legacy_archive_format_never_becomes_output_permission(film,tmp_path):
    out=tmp_path/'legacy444.mp4'
    subprocess.run(['ffmpeg','-v','error','-i',str(film),'-vf','format=yuv444p','-an','-c:v','libx264','-preset','ultrafast','-pix_fmt','yuv444p',str(out)],check=True,timeout=45)
    with pytest.raises(ValueError,match='E418_FORMAT_CONTRACT.*yuv444p'):M.verify(out,8)
    receipt=M.verify(out,8,archive_only=True)
    assert receipt['status']=='PASS_TEMPORAL_ONLY_LEGACY_FORMAT' and receipt['format_status']=='LEGACY_NOT_CANONICAL'
    assert receipt['frames']==8 and receipt['pts_contiguous']
    with pytest.raises(ValueError,match='FRAME_COUNT'):M.verify(out,7,archive_only=True)
    tmp=tmp_path/'copy.part.mp4';dest=tmp_path/'copy.mp4'
    with pytest.raises(ValueError,match='ARCHIVE_ONLY_NOT_AN_ENCODER_CONTRACT'):
        M.encode_atomic(['ffmpeg','-v','error','-i',str(out),'-c','copy',str(tmp)],tmp,dest,8,archive_only=True)
    assert not tmp.exists() and not dest.exists()
