"""Approved original synthetic voice identity, local CPU only; no paid fallback."""
import hashlib,json,os,re,time,wave
from pathlib import Path

REFERENCE_SHA="441ffd4c2108321931eaf903dadd196c42a36a00b4a98799449fc8652acbe697"
REFERENCE_RATE=48000
MODEL_ID="openbmb/VoxCPM2"
REVISION="7936080b41163874f38610f46f438e2c0757f9fd"
STYLE="Adult male narrator, native Brazilian Portuguese, cinematic documentary, deep warm voice, natural rhythm, clear diction, no exaggerated drama"

def verify_reference(path):
    path=Path(path)
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=REFERENCE_SHA:
        raise ValueError("VOXCPM_REFERENCE_HASH")
    with wave.open(str(path),"rb") as f:
        if (f.getnchannels(),f.getsampwidth(),f.getframerate(),f.getnframes())!=(1,2,REFERENCE_RATE,453120):
            raise ValueError("VOXCPM_REFERENCE_PCM")
    return path.resolve()

def split_script(text,max_words=45):
    """Keep complete sentences together; never silently truncate a script."""
    parts=re.split(r"(?<=[.!?])\s+|\n\s*\n",text.strip())
    chunks=[];current=[]
    for part in parts:
        words=part.split()
        if not words:continue
        if len(words)>max_words:raise ValueError("VOXCPM_SENTENCE_TOO_LONG")
        if sum(len(x.split()) for x in current)+len(words)>max_words:
            chunks.append(" ".join(current));current=[]
        current.append(part.strip())
    if current:chunks.append(" ".join(current))
    if not chunks or sum(len(x.split()) for x in chunks)>360:raise ValueError("VOXCPM_SCRIPT_LENGTH")
    return chunks

def synthesize(text,output,reference,*,model=None):
    import numpy as np
    import torch
    reference=verify_reference(reference);output=Path(output)
    if output.exists() or output.with_suffix(".json").exists():raise FileExistsError(output)
    chunks=split_script(text);output.parent.mkdir(parents=True,exist_ok=True)
    if model is None:
        from scripts.e412_voxcpm_cpu import load_model
        model=load_model(output.parent/"voxcpm-inventory.json")
    if int(model.tts_model.sample_rate)!=REFERENCE_RATE:raise ValueError("VOXCPM_RATE")
    audio=[];timings=[]
    for i,chunk in enumerate(chunks):
        torch.manual_seed(42)
        t=time.monotonic()
        samples=model.generate(text="("+STYLE+")"+chunk,reference_wav_path=str(reference),cfg_value=2.0,inference_timesteps=10,max_len=1024,retry_badcase=False)
        a=np.asarray(samples).reshape(-1)
        dur=len(a)/REFERENCE_RATE
        if not np.isfinite(a).all() or not .8<=dur<=max(8,len(chunk.split())/.8) or np.max(np.abs(a))<.01:raise ValueError("VOXCPM_INVALID_CHUNK")
        timings.append({"index":i,"text":chunk,"duration_s":dur,"inference_s":time.monotonic()-t})
        if i:audio.append(np.zeros(round(.18*REFERENCE_RATE),dtype=np.float32))
        audio.append(a)
    samples=np.concatenate(audio)
    if np.max(np.abs(samples))>1.001:raise ValueError("VOXCPM_CLIPPING")
    tmp=output.with_suffix(".partial.wav")
    try:
        with wave.open(str(tmp),"wb") as f:
            f.setnchannels(1);f.setsampwidth(2);f.setframerate(REFERENCE_RATE)
            f.writeframes(np.round(np.clip(samples,-1,1)*32767).astype("<i2").tobytes())
        tmp.replace(output)
    finally:tmp.unlink(missing_ok=True)
    row={"model":MODEL_ID,"revision":REVISION,"reference_sha256":REFERENCE_SHA,"text":text,"text_sha256":hashlib.sha256(text.encode()).hexdigest(),"audio_sha256":hashlib.sha256(output.read_bytes()).hexdigest(),"duration_s":len(samples)/REFERENCE_RATE,"chunks":timings,"device":"cpu","rate":REFERENCE_RATE,"tempo_multiplier":1,"publish":False,"voice_identity":"CORINGA_VOXCPM2_PTBR_V1","status":"SYNTHESIZED_PENDING_TRANSCRIPTION"}
    output.with_suffix(".json").write_text(json.dumps(row,ensure_ascii=False,indent=2),encoding="utf8")
    return row
