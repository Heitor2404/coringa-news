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

def synthesize(text,output,reference,*,model=None,device='cpu',experimental_steps=10,experimental_reference=True,chunk_cache=None):
    if device not in ('cpu','cuda') or experimental_steps not in (6,10):raise ValueError('VOXCPM_PROFILE')
    if device=='cuda' and os.getenv('CORINGA_FREE_GPU_AUTHORIZED')!='1':raise ValueError('VOXCPM_GPU_NOT_AUTHORIZED')
    import numpy as np
    reference=verify_reference(reference);output=Path(output)
    if output.exists() or output.with_suffix(".json").exists():raise FileExistsError(output)
    chunks=split_script(text);output.parent.mkdir(parents=True,exist_ok=True)
    if model is not None and int(model.tts_model.sample_rate)!=REFERENCE_RATE:raise ValueError("VOXCPM_RATE")
    audio=[];timings=[];session={}
    cache_dir=Path(chunk_cache) if chunk_cache else None
    if cache_dir:cache_dir.mkdir(parents=True,exist_ok=True)
    for i,chunk in enumerate(chunks):
        t=time.monotonic()
        key=hashlib.sha256(json.dumps([REVISION,REFERENCE_SHA,STYLE,chunk,device,experimental_steps,experimental_reference,42,"voxcpm-2.0.3"],ensure_ascii=False).encode()).hexdigest()
        cached=cache_dir/(key+".npy") if cache_dir else None
        checksum=cache_dir/(key+".sha256") if cache_dir else None
        hit=False
        if key in session:
            a=session[key];hit=True
        elif cached and cached.is_file() and checksum.is_file():
            if hashlib.sha256(cached.read_bytes()).hexdigest()!=checksum.read_text().strip():raise ValueError("VOXCPM_CHUNK_CACHE_HASH")
            a=np.load(cached,allow_pickle=False).reshape(-1);hit=True
        else:
            import torch
            if model is None:
                from scripts.e412_voxcpm_cpu import load_model
                model=load_model(output.parent/"voxcpm-inventory.json",device=device)
                if int(model.tts_model.sample_rate)!=REFERENCE_RATE:raise ValueError("VOXCPM_RATE")
            torch.manual_seed(42)
            kwargs={"reference_wav_path":str(reference)} if experimental_reference else {}
            samples=model.generate(text="("+STYLE+")"+chunk,cfg_value=2.0,inference_timesteps=experimental_steps,max_len=1024,retry_badcase=False,**kwargs)
            a=np.asarray(samples,dtype=np.float32).reshape(-1)
        dur=len(a)/REFERENCE_RATE
        if not np.isfinite(a).all() or not .8<=dur<=max(8,len(chunk.split())/.8) or np.max(np.abs(a))<.01:raise ValueError("VOXCPM_INVALID_CHUNK")
        if cached and not hit:
            tmp=cached.with_suffix(".partial.npy");np.save(tmp,a,allow_pickle=False);tmp.replace(cached)
            checksum.write_text(hashlib.sha256(cached.read_bytes()).hexdigest())
        session[key]=a
        timings.append({"index":i,"text":chunk,"duration_s":dur,"inference_s":time.monotonic()-t,"cache_hit":hit})
        print("VOXCPM_CHUNK",json.dumps(timings[-1],ensure_ascii=False),flush=True)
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
    row={"model":MODEL_ID,"revision":REVISION,"reference_sha256":REFERENCE_SHA,"text":text,"text_sha256":hashlib.sha256(text.encode()).hexdigest(),"audio_sha256":hashlib.sha256(output.read_bytes()).hexdigest(),"duration_s":len(samples)/REFERENCE_RATE,"chunks":timings,"device":device,"inference_steps":experimental_steps,"reference_conditioning":experimental_reference,"experimental_profile":experimental_steps!=10 or not experimental_reference,"rate":REFERENCE_RATE,"tempo_multiplier":1,"publish":False,"voice_identity":"CORINGA_VOXCPM2_PTBR_V1","status":"SYNTHESIZED_PENDING_TRANSCRIPTION"}
    row.update(reused_chunks=sum(r["cache_hit"] for r in timings),reused_audio_s=sum(r["duration_s"] for r in timings if r["cache_hit"]))
    output.with_suffix(".json").write_text(json.dumps(row,ensure_ascii=False,indent=2),encoding="utf8")
    return row


def import_verified_gpu_voice(text,root,destination):
    """Reuse exact private GPU output; never generate, overwrite or trust a different script."""
    import shutil
    root,destination=Path(root),Path(destination)
    wav=root/"voz.wav";receipt=json.loads((root/"voz.json").read_text())
    summary=json.loads((root/"summary.json").read_text())
    asr=json.loads((root/"asr"/"report.json").read_text())
    sha=hashlib.sha256(wav.read_bytes()).hexdigest()
    if (receipt.get("text")!=text or receipt.get("text_sha256")!=hashlib.sha256(text.encode()).hexdigest()
        or receipt.get("audio_sha256")!=sha or summary.get("audio_sha256")!=sha or asr.get("audio_sha256")!=sha
        or receipt.get("revision")!=REVISION or summary.get("revision")!=REVISION
        or receipt.get("reference_sha256")!=REFERENCE_SHA or summary.get("reference_sha256")!=REFERENCE_SHA
        or receipt.get("device")!="cuda" or receipt.get("reference_conditioning") is not True
        or receipt.get("inference_steps")!=10 or receipt.get("tempo_multiplier")!=1
        or summary.get("status")!="SYNTHESIS_COMPLETE_PENDING_ASR"
        or asr.get("status")!="ASR_PASS_PENDING_LISTENING" or asr.get("expected")!=text
        or not isinstance(asr.get("wer"),(int,float)) or not 0<=asr["wer"]<=.12
        or not asr.get("words")):raise ValueError("VOXCPM_GPU_IMPORT_BINDING")
    with wave.open(str(wav),"rb") as f:
        if (f.getnchannels(),f.getsampwidth(),f.getframerate())!=(1,2,REFERENCE_RATE):raise ValueError("VOXCPM_GPU_IMPORT_PCM")
        duration=f.getnframes()/REFERENCE_RATE
    if abs(duration-float(receipt["duration_s"]))>.001 or abs(duration-float(summary["duration_s"]))>.001:raise ValueError("VOXCPM_GPU_IMPORT_DURATION")
    target=destination.with_suffix(".json")
    if destination.exists() or target.exists():raise FileExistsError(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    with destination.open("xb") as d,wav.open("rb") as f:shutil.copyfileobj(f,d)
    if hashlib.sha256(destination.read_bytes()).hexdigest()!=sha:raise ValueError("VOXCPM_GPU_IMPORT_COPY")
    with target.open("x") as f:json.dump({**receipt,"imported_gpu":True,"independent_asr_wer":asr["wer"],"production_authorized":False,"status":"IMPORTED_PENDING_CANONICAL_MEASUREMENT"},f,ensure_ascii=False,indent=2)
    return destination
