"""Replay only the failed DNA encode; keep the already rendered stage pixel-exact.
The stage was clipped by CSS, but H264 leaked near-black pixels into reserved lanes.
Do not change the threshold or render the 3D scene again."""
import hashlib,json,subprocess
from pathlib import Path
import numpy as np
from scripts import qa_clean_compositor_e4022 as C,qa_e402_expanded as Q
ROOT=Q.ROOT
FOLDER='e402expanded-dna-46511107298-1'
ORIGINAL='fb6e2edbeea683271ec1760e6bbc05bb5dd75a5e78e2d24f8097e0ee51911664'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    ROOT.mkdir(exist_ok=True)
    assert C.gh('api','repos/'+C.COFRE,'--jq','.private and (.id == 1454059520)')=='true'
    index=C.read(FOLDER,'index.json')
    prior=C.read(FOLDER,'expanded-proof.json')
    assert prior['sha256']==ORIGINAL and prior['errors']==['STAGE_OR_RESERVED_LANES'] and prior['frames']==240
    assert prior['detail']['minimum_pair_span_px']>=250
    for name in ('props.json','projection.json','evidence.json'):
        import base64
        raw=json.loads(C.gh('api',f'repos/{C.COFRE}/contents/revisoes/{FOLDER}/{name}?ref=revisao-privada'))
        data=base64.b64decode(raw['content'])
        expected=next(x['sha256'] for x in index['arquivos'] if x['arquivo']==name)
        assert hashlib.sha256(data).hexdigest()==expected
        (ROOT/name).write_bytes(data)
    tag='review-'+FOLDER
    assert json.loads(C.gh('release','view',tag,'--repo',C.COFRE,'--json','isDraft'))['isDraft'] is True
    src=ROOT/'original';src.mkdir(exist_ok=True)
    subprocess.run(['gh','release','download',tag,'--repo',C.COFRE,'--pattern','portrait.mp4','--dir',str(src)],check=True)
    old=src/'portrait.mp4';new=ROOT/'portrait.mp4';assert sha(old)==ORIGINAL
    # Crop ONLY the contractual stage and reconstruct black lanes losslessly.
    # Pixel comparison below prevents accidental scaling or loss of interior detail.
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(old),'-vf','crop=720:600:0:300,pad=720:1280:0:300:black','-an','-c:v','libx264','-preset','fast','-crf','0','-pix_fmt','yuv420p','-movflags','+faststart',str(new)],check=True)
    def pixels(path):
        return subprocess.Popen(['ffmpeg','-v','error','-i',str(path),'-vf','crop=720:600:0:300','-pix_fmt','yuv420p','-f','rawvideo','-'],stdout=subprocess.PIPE)
    a,b=pixels(old),pixels(new);size=720*600*3//2;count=0
    try:
        while True:
            x=a.stdout.read(size);y=b.stdout.read(size)
            if not x and not y:break
            assert len(x)==len(y)==size and x==y,'E402-STAGE-PIXELS-CHANGED'
            count+=1
    finally:
        for proc in (a,b):
            if proc.poll() is None and count!=240:proc.kill()
    assert a.wait()==b.wait()==0 and count==240
    (ROOT/'repair.json').write_text(json.dumps({'publish':False,'original_sha256':ORIGINAL,'repaired_sha256':sha(new),'stage_pixel_exact':True,'frames_compared':count,'method':'lossless crop/pad of reserved lanes; no geometry change or new render'},indent=2))
    Q.main()
if __name__=='__main__':main()
