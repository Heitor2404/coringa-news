"""Check every decoded frame in reserved lanes, not just CSS promises."""
import json,hashlib,subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageStat
import numpy as np
from scripts import qa_exatas_e4013 as prior
ROOT=Path('qa_clean_e402')
def main():
    prior.ROOT=ROOT;prior.main()
    f=ROOT/'portrait.mp4';q=json.loads((ROOT/'qa.json').read_text())
    # Downsample by exact factor 2, stage y315..785, leave 4 px codec margin.
    cmd=['ffmpeg','-v','error','-i',str(f),'-vf','scale=360:640','-pix_fmt','rgb24','-f','rawvideo','-']
    proc=subprocess.Popen(cmd,stdout=subprocess.PIPE);n=360*640*3;count=0;worst=0;min_stage_std=1000
    while True:
        block=proc.stdout.read(n)
        if not block:break
        if len(block)!=n:raise ValueError('TRUNCATED_FRAME')
        a=np.frombuffer(block,np.uint8).reshape(640,360,3)
        worst=max(worst,int(a[:150].max()),int(a[400:].max()))
        min_stage_std=min(min_stage_std,float(a[163:388].std()))
        count+=1
    assert proc.wait()==0
    ok=count==240 and worst<=8 and min_stage_std>6
    report={'schema':'coringa.clean.visual.private.v1','publish':False,'sha256':q['sha256'],'frames':count,'fps':30,'dimensions':[720,1280],'stage':[0,315,720,785],'reserved_lanes_max_rgb':worst,'minimum_stage_std':min_stage_std,'editorial_text_baked':False,'technical_gate':ok,'visual_approval':'PENDING','source':json.loads((ROOT/'evidence.json').read_text())}
    (ROOT/'clean-proof.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    assert ok,report
if __name__=='__main__':main()
