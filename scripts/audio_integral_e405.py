"""Reuse the channel master, before measured caption alignment. Verify final AAC separately."""
import hashlib,json,math,subprocess,sys,wave
from pathlib import Path
from src.fiscal import medir_audio
def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def errors(m):
    values=[m.get('lufs'),m.get('pico')]
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in values):return ['UNMEASURED_AUDIO']
    out=[]
    if abs(m['lufs']+14)>1.5:out.append('LOUDNESS')
    if m['pico']>-1:out.append('TRUE_PEAK')
    if m.get('taxa_hz')!=48000 or m.get('canais') not in (1,2):out.append('FORMAT')
    return out
def write(path,report):Path(path).write_text(json.dumps(report,indent=2),encoding='utf8')
def master(source,dest,report):
    from src.v4.som import master_canal
    source=Path(source);dest=Path(dest);work=dest.parent/'master-work';work.mkdir(exist_ok=True)
    result=master_canal(source,dest,work,{'lufs':-14,'true_peak':-1})
    with wave.open(str(source)) as a,wave.open(str(dest)) as b:
        drift=abs(a.getnframes()/a.getframerate()-b.getnframes()/b.getframerate())
    m=medir_audio(dest);e=errors(m)
    if drift>.035:e.append('DURATION_DRIFT')
    write(report,{'publish':False,'source_sha256':sha(source),'audio_sha256':sha(dest),'duration_drift_s':drift,'measured':m,'errors':e,'ok':not e,'voice_approval':'PENDING'})
    if e:raise ValueError('E405-MASTER-'+','.join(e))
def final(video,report):
    e=[];m={}
    try:
        subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(video),'-f','null','-'],check=True,timeout=300)
        m=medir_audio(Path(video));e=errors(m)
    except Exception as exc:e=['DECODE_OR_MEASURE_'+type(exc).__name__]
    result={'publish':False,'video_sha256':sha(video),'measured':m,'errors':e,'ok':not e,'voice_approval':'PENDING'}
    write(report,result);return result
if __name__=='__main__':final(sys.argv[1],sys.argv[2])
