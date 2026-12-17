"""Shared frame-exact video contract. CPU, no credentials, no external requests.
Never repair time by duplicating or dropping frames. Reject before publication.
"""
import argparse,hashlib,json,math,os,shutil,subprocess
from fractions import Fraction
from pathlib import Path

FPS=30
NORMALIZE='setsar=1,format=yuv420p'
# FFprobe calls full-range 8-bit 4:2:0 yuvj420p on some H.264 encoders.
# This is the same chroma sampling and bit depth, not a timing or size error.
PIXEL_FORMATS=frozenset(('yuv420p','yuvj420p'))

def binaries():
    out={}
    for name in ('ffmpeg','ffprobe'):
        path=shutil.which(name)
        if not path:raise RuntimeError('E418_MEDIA_BINARY_MISSING:'+name)
        version=subprocess.check_output([path,'-version'],timeout=15,text=True).splitlines()[0]
        out[name]={'version':version,'path':path}
    return out

def frame_number(seconds):
    if type(seconds) not in (int,float) or not math.isfinite(seconds) or seconds<0:raise ValueError('E418_TIME')
    n=round(seconds*FPS)
    if abs(seconds*FPS-n)>.05:raise ValueError('E418_OFF_FRAME_GRID')
    return n

def timeline(shots,duration=None):
    if not shots:raise ValueError('E418_EMPTY_TIMELINE')
    seen=set();cursor=0;out=[]
    for s in shots:
        key=s['id'];a,b=frame_number(s['start']),frame_number(s['end'])
        if not isinstance(key,str) or not key or key in seen or a!=cursor or b<=a:raise ValueError('E418_TIMELINE_GAP_OVERLAP_OR_ID')
        seen.add(key);out.append((key,a,b));cursor=b
    if duration is not None and frame_number(duration)!=cursor:raise ValueError('E418_TIMELINE_DURATION')
    return out

def concat_tail(labels):
    if not labels:raise ValueError('E418_EMPTY_CONCAT')
    return ''.join(labels)+f'concat=n={len(labels)}:v=1:a=0,settb=1/{FPS},setpts=N[out]'

def digest(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def verify(video,frames,*,width=1080,height=1920,audio='forbid',strict_sar=True,archive_only=False):
    """Check actual decoded frames and presentation times, not container estimates.
    Allow unspecified SAR only for preexisting renderers where display is square;
    a known nonsquare ratio is never accepted.
    """
    if type(frames) is not int or frames<=0 or audio not in ('forbid','require','optional'):raise ValueError('E418_VERIFY_ARGUMENT')
    vpath=Path(video)
    if not vpath.is_file() or not vpath.stat().st_size:raise ValueError('E418_VIDEO_MISSING')
    q=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(vpath)],timeout=60))
    vs=[x for x in q['streams'] if x['codec_type']=='video' and not x.get('disposition',{}).get('attached_pic')]
    ac=sum(x['codec_type']=='audio' for x in q['streams'])
    if len(vs)!=1 or (audio=='require' and ac!=1) or (audio=='forbid' and ac):raise ValueError('E418_STREAM_CONTRACT')
    v=vs[0];sar=v.get('sample_aspect_ratio');pixel=v.get('pix_fmt');color_range=v.get('color_range')
    metadata={k:v.get(k) for k in ('width','height','avg_frame_rate','pix_fmt','color_range','sample_aspect_ratio','display_aspect_ratio','time_base','codec_name')}
    if (v['width'],v['height'])!=(width,height) or Fraction(v['avg_frame_rate'])!=FPS:
        raise ValueError('E418_FORMAT_CONTRACT:'+json.dumps(metadata,sort_keys=True))
    compatible=pixel in PIXEL_FORMATS
    if not compatible and (not archive_only or not isinstance(pixel,str) or pixel in ('','unknown','none')):
        raise ValueError('E418_FORMAT_CONTRACT:'+json.dumps(metadata,sort_keys=True))
    if sar!='1:1' and (strict_sar or sar not in (None,'N/A','0:1')):raise ValueError('E418_SAR_CONTRACT')
    if sar!='1:1' and v.get('display_aspect_ratio') not in (None,'N/A',f'{Fraction(width,height).numerator}:{Fraction(width,height).denominator}'):raise ValueError('E418_DAR_CONTRACT')
    decoded=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_frames','-show_entries','frame=best_effort_timestamp','-of','json',str(vpath)],timeout=600))['frames']
    if len(decoded)!=frames:raise ValueError(f'E418_DECODED_FRAME_COUNT:{len(decoded)}!={frames}')
    tb=Fraction(v['time_base']);prev=None
    if tb<=0 or tb>Fraction(1,FPS):raise ValueError('E418_TIME_BASE')
    for i,row in enumerate(decoded):
        pts=int(row['best_effort_timestamp'])
        if (prev is not None and pts<=prev) or abs(pts*tb-Fraction(i,FPS))>tb:raise ValueError(f'E418_PTS_DISCONTINUITY:{i}')
        prev=pts
    if abs(float(q['format']['duration'])-frames/FPS)>(.15 if ac else .1):raise ValueError('E418_DURATION_CONTRACT')
    return {'schema':'coringa.media.frame-contract.v1','publish':False,'status':'PASS' if compatible else 'PASS_TEMPORAL_ONLY_LEGACY_FORMAT','video_sha256':digest(vpath),
            'format_status':'COMPATIBLE_8BIT_420' if compatible else 'LEGACY_NOT_CANONICAL','pixel_format':pixel,'color_range':color_range,'archive_only':archive_only,
            'frames':frames,'fps':FPS,'width':width,'height':height,'sar':sar,'audio_streams':ac,'pts_contiguous':True,
            'duration_s':frames/FPS,'time_base':str(tb)}

def encode_atomic(command,temporary,destination,frames,*,timeout=1500,**kw):
    if kw.get('archive_only'):raise ValueError('E418_ARCHIVE_ONLY_NOT_AN_ENCODER_CONTRACT')
    tmp,dest=Path(temporary),Path(destination)
    if tmp.parent.resolve()!=dest.parent.resolve() or tmp.resolve()==dest.resolve() or tmp.exists() or dest.exists():raise ValueError('E418_ATOMIC_PATH')
    if str(command[-1])!=str(tmp):raise ValueError('E418_ATOMIC_COMMAND')
    try:
        subprocess.run(command,check=True,timeout=timeout)
        receipt=verify(tmp,frames,**kw)
        os.replace(tmp,dest)
        return receipt
    finally:
        tmp.unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=('binaries','verify'));p.add_argument('video',nargs='?');p.add_argument('props',nargs='?');p.add_argument('output',nargs='?');p.add_argument('--width',type=int,default=1080);p.add_argument('--height',type=int,default=1920);p.add_argument('--audio',choices=('require','forbid','optional'),default='forbid');p.add_argument('--allow-unspecified-sar',action='store_true')
    a=p.parse_args()
    if a.mode=='binaries':print('E418_MEDIA_TOOLS',json.dumps(binaries()));return
    doc=json.loads(Path(a.props).read_text());rows=timeline(doc['shots'],doc['duracao'])
    r=verify(a.video,rows[-1][2],width=a.width,height=a.height,audio=a.audio,strict_sar=not a.allow_unspecified_sar)
    Path(a.output).write_text(json.dumps(r,indent=2));print('E418_MEDIA_CONTRACT',json.dumps(r),flush=True)

if __name__=='__main__':main()
