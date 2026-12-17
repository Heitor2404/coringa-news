"""Reconstruct original PCM chunks exactly from an ASR-checked narration.
Only whole unchanged chunks are reusable. No voice speed changes or padding.
"""
import hashlib,json,math,sys,wave,zipfile
from pathlib import Path
from src.voz_voxcpm_e412 import REFERENCE_RATE,REFERENCE_SHA,REVISION,STYLE,split_script

def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(Path(p).read_text())
def extract(root,out):
    root,out=Path(root),Path(out);out.mkdir(parents=True,exist_ok=False)
    r,s,a=(read(root/n) for n in ("voz.json","summary.json","asr/report.json"))
    data=(root/"voz.wav").read_bytes();h=sha(data)
    if (any(x.get("audio_sha256")!=h for x in (r,s,a)) or r.get("text_sha256")!=sha(r["text"].encode()) or a.get("expected")!=r["text"] or a.get("status")!="ASR_PASS_PENDING_LISTENING" or not 0<=a["wer"]<=.12
        or r.get("revision")!=REVISION or r.get("reference_sha256")!=REFERENCE_SHA or r.get("inference_steps")!=10 or r.get("device")!="cuda" or r.get("reference_conditioning") is not True or r.get("tempo_multiplier")!=1):raise ValueError("CHUNKS_VOICE_BINDING")
    with wave.open(str(root/"voz.wav"),"rb") as f:
        if (f.getnchannels(),f.getsampwidth(),f.getframerate())!=(1,2,REFERENCE_RATE):raise ValueError("CHUNKS_PCM")
        pcm=f.readframes(f.getnframes())
    expected=split_script(r["text"])
    if expected!=[c["text"] for c in r["chunks"]]:raise ValueError("CHUNKS_SCRIPT")
    silence=b"\0"*(2*round(.18*REFERENCE_RATE));offset=0;rows=[];parts=[]
    for i,c in enumerate(r["chunks"]):
        if c["index"]!=i:raise ValueError("CHUNKS_ORDER")
        if i:
            if pcm[offset:offset+len(silence)]!=silence:raise ValueError("CHUNKS_BOUNDARY")
            offset+=len(silence)
        n=round(c["duration_s"]*REFERENCE_RATE)*2
        if n<=0 or offset+n>len(pcm):raise ValueError("CHUNKS_LENGTH")
        b=pcm[offset:offset+n];offset+=n
        key=sha(json.dumps([REVISION,REFERENCE_SHA,STYLE,c["text"],"cuda",10,True,42,"voxcpm-2.0.3"],ensure_ascii=False).encode())
        rows.append({"index":i,"text":c["text"],"key":key,"pcm_sha256":sha(b),"frames":n//2})
        parts.append(b)
    if offset!=len(pcm) or silence.join(parts)!=pcm:raise ValueError("CHUNKS_REASSEMBLY")
    m={"publish":False,"audio_sha256":h,"pcm_sha256":sha(pcm),"sample_rate":REFERENCE_RATE,"source_text_sha256":r["text_sha256"],"rows":rows}
    with zipfile.ZipFile(out/"chunks.zip","w",compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json",json.dumps(m,ensure_ascii=False))
        for row,b in zip(rows,parts,strict=True):z.writestr(row["key"]+".pcm",b)
    st={"status":"EXACT_PCM_CHUNKS_VERIFIED","chunks":len(rows),"duration_s":len(pcm)/2/REFERENCE_RATE,"wer":a["wer"],"audio_sha256":h,"publish":False,"new_synthesis":False}
    (out/"status.json").write_text(json.dumps(st));print("E412_VOICE_CHUNKS",json.dumps(st),flush=True)

if __name__=="__main__":extract(*sys.argv[1:])
