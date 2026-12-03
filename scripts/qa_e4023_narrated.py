"""E402.3: measured local laboratory speech over authenticated clean animation.
No paid service, no fabricated word timings, no production voice approval."""
import json,hashlib,subprocess,wave,os
import numpy as np
from scripts import qa_clean_compositor_e4022 as Q
from src.v4.formatos import diretor_visual_e202 as D
from src.v4.formatos.narracao_cad_e47 import pcm,SR,GAP

def main():
    Q.main()
    root=Q.ROOT; public=Q.PUBLIC
    p=json.loads((root/'props.json').read_text())
    case=os.environ['MAP_CASE']
    phrases=([('O DNA tem duas fitas.','duas',0,80),('Uma dupla hélice.','hélice.',80,144),('As bases formam pares complementares.','complementares.',144,240)] if case=='dna' else [('Pulsos de mesmo sinal se somam.','somam.',0,120),('Sinais opostos podem se cancelar.','cancelar.',120,240)])
    audio=np.zeros(round(p['duracao']*SR),dtype='<i2')
    groups=[]; rows=[]
    for i,(txt,hl,lo,hi) in enumerate(phrases):
        wav=root/f'phrase-{i}.wav'
        subprocess.run(['espeak-ng','-v','pt-br','-s','185','-w',str(wav),txt],check=True)
        data,a,b=pcm(wav)
        pos=round(lo*SR/30)+round((.48 if os.environ.get('E402_EXPANDED')=='1' and case=='waves' else .08)*SR)
        assert pos+len(data)<=round(hi*SR/30),('E4023-FALA-NAO-CABE',txt)
        audio[pos:pos+len(data)]=data
        start,end=(pos+a)/SR,(pos+b)/SR
        groups.append({'start':round(start,5),'end':round(end,5),'words':[{'w':w,'hl':w==hl} for w in txt.split()]})
        rows.append({'text':txt,'start':start,'end':end,'window_frames':[lo,hi],'wav_sha256':hashlib.sha256(wav.read_bytes()).hexdigest()})
    wav=root/'voice.wav'
    with wave.open(str(wav),'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(SR);f.writeframes(audio.tobytes())
    digest=hashlib.sha256(wav.read_bytes()).hexdigest()
    asset='e202/'+digest+'.wav'
    (public/'e202').mkdir(parents=True,exist_ok=True)
    (public/asset).write_bytes(wav.read_bytes())
    p=D.anexar_audio_documental(p,asset,groups,public,'FRASES_MEDIDAS_LAB')
    (root/'props.json').write_text(json.dumps(p,ensure_ascii=False,indent=2))
    bridge=json.loads((root/'bridge.json').read_text())
    bridge.update(caption_mode='FRASES_MEDIDAS_LAB',limitations='Local laboratory voice, phrase boundaries measured; no word alignment or production voice approval.')
    (root/'bridge.json').write_text(json.dumps(bridge,ensure_ascii=False,indent=2))
    (root/'sync.json').write_text(json.dumps({'publish':False,'voice_sha256':digest,'method':'espeak-ng phrase energy','word_alignment':False,'phrases':rows},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
