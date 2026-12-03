"""Compare identical-frame renders; no artistic approval inferred from pixel similarity."""
import json,subprocess
from pathlib import Path
import numpy as np
ROOT=Path('qa_spatial_perf')
def read(p):
    a=subprocess.check_output(['ffmpeg','-v','error','-i',str(p),'-f','rawvideo','-pix_fmt','rgb24','-'])
    return np.frombuffer(a,np.uint8).reshape(-1,1280,720,3)
def main():
    a=read(ROOT/'reference1.mp4');assert len(a)==24
    timing=json.loads((ROOT/'timing.json').read_text())
    report={'publish':False,'resolution':[720,1280],'render_scale':1.5,'frames':24,'frame_range':[336,359],'timing_seconds':timing,'comparisons':{},'automatic_promotion':False}
    for v in ('optimized1','optimized2'):
        b=read(ROOT/(v+'.mp4'));assert b.shape==a.shape
        d=np.abs(a.astype(np.int16)-b.astype(np.int16))
        means=d.mean(axis=(1,2,3));fractions=(d.max(axis=3)>12).mean(axis=(1,2))
        report['comparisons'][v]={'speedup':timing['reference1']/timing[v],'max_frame_mean_delta':float(means.max()),'max_frame_fraction_gt12':float(fractions.max()),'worst_frame':int(np.argmax(means))+336,'pixel_gate':bool(means.max()<.75 and fractions.max()<.005)}
    (ROOT/'performance.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report))
if __name__=='__main__':main()
