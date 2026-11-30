"""Read-only audit of the exact E397L baseline, using the same temporal proxy as E397M."""
import os,json,hashlib,subprocess
from pathlib import Path
import numpy as np
from scripts.temporal_spatial_e397m import frames,temporal,control
ROOT=Path('qa_temporal_baseline')
PIN={'ship':'b23b09ffb33ac095ee0bb6f44647b893300da45075e9d485414a0f46b744976a','wind':'fb8456fb3aeef745070c36235d9486b5c57b28b74d63e75405076a5ecca8b75d','excavator':'1a5ef2eac64f2ea67c8301213d4effb8bbf2a349abd1d4aa0d9b40e23bad23da'}
def synthetic():
    a=np.full((8,640,360,3),100,dtype=np.uint8)
    assert control(a)['max_frame_mean']==0
    a[4,145:460,12:348]=160
    assert control(a)['fraction_pixels_delta_gt12']>.005
    scores=temporal(a)
    assert scores[0]['frame']==4 and scores[0]['fraction_gt20']>.9
def main():
    synthetic();kind=os.environ['MAP_CASE'];ROOT.mkdir(exist_ok=True)
    repo='Heitor2404/coringa-cofre'
    is_private=subprocess.check_output(['gh','api','repos/'+repo,'--jq','.private and (.id == 1454059520)'],text=True).strip()
    assert is_private=='true'
    subprocess.run(['gh','release','download',f'review-e397l-{kind}-46443628528-1','--repo',repo,'--pattern','portrait.mp4','--dir',str(ROOT)],check=True)
    f=ROOT/'portrait.mp4';assert hashlib.sha256(f.read_bytes()).hexdigest()==PIN[kind]
    a=frames(f);assert len(a)==360
    scores=temporal(a);v=np.array([s['fraction_gt20'] for s in scores])
    (ROOT/'baseline.json').write_text(json.dumps({'publish':False,'case':kind,'source_run':46443628528,'source_sha256':PIN[kind],'synthetic_control':'PASS','frames_reviewed':len(scores),'p95_fraction_gt20':float(np.quantile(v,.95)),'worst_transients':scores[:6],'limitation':'Not a direct flicker diagnosis; motion compensation can flag real changes.'},indent=2))
if __name__=='__main__':main()
