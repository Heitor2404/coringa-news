"""Verify actual encoded speech against measured source, plus existing visual gate."""
import json,subprocess
import numpy as np
from scripts import qa_e4022_integrity as V
from src.v4.formatos.narracao_cad_e47 import SR

def main():
    V.main()
    root=V.ROOT
    s=json.loads((root/'sync.json').read_text())
    p=json.loads((root/'props.json').read_text())
    f=root/'portrait.mp4'
    def pcm(path):
        return np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-map','0:a:0','-ac','1','-ar',str(SR),'-f','s16le','-']),dtype='<i2').astype(float)
    expected=pcm(root/'voice.wav'); actual=pcm(f)
    assert abs(len(actual)-len(expected))<=SR*.08
    checks=[]
    for row,g in zip(s['phrases'],p['documentary_captions'],strict=True):
        a,b=round(row['start']*SR),round(row['end']*SR)
        assert abs(g['start']-row['start'])<.001 and abs(g['end']-row['end'])<.001
        x=expected[a:b];y=actual[a:b]
        assert len(x)==len(y) and len(x)>0
        # AAC changes samples; allow a small codec offset but reject missing or unrelated speech.
        scores=[]
        for lag in range(-960,961,48):
            if a+lag<0 or b+lag>len(actual):continue
            yy=actual[a+lag:b+lag]
            den=np.linalg.norm(x)*np.linalg.norm(yy)
            if den:scores.append((float(np.dot(x,yy)/den),lag))
        assert scores and max(scores)[0]>.65,('E4023-AUDIO-MISMATCH',row['text'])
        corr,lag=max(scores)
        checks.append({'text':row['text'],'correlation':corr,'offset_ms':lag/SR*1000})
    q=json.loads((root/'qa.json').read_text())
    q.update(audio_checks=checks,caption_origin='FRASES_MEDIDAS_LAB',limitations='Measured phrase boundaries and encoded waveform comparison; not word alignment or production voice approval.')
    (root/'qa.json').write_text(json.dumps(q,indent=2,ensure_ascii=False))
if __name__=='__main__':main()
