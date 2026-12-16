"""Independent CPU VoxCPM2 voice design pilot. No production voice replacement."""
import hashlib,json,os,time
from pathlib import Path

TEXT="Você já se perguntou por que algumas máquinas conseguem mover toneladas com tanta precisão? O segredo não está apenas na força, mas na maneira como a energia é transferida."
STYLE="Adult male narrator, native Brazilian Portuguese, cinematic documentary, deep warm voice, natural rhythm, clear diction, no exaggerated drama"

MODEL_ID="openbmb/VoxCPM2"
REVISION="7936080b41163874f38610f46f438e2c0757f9fd"

def model_inventory(names):
    names=set(names)
    required={"config.json","tokenizer.json","model.safetensors"}
    if not required<=names:raise ValueError("VOICE_REQUIRED_FILES_MISSING:"+",".join(sorted(required-names)))
    vae=next((n for n in ("audiovae.safetensors","audiovae.pth") if n in names),None)
    if not vae:raise ValueError("VOICE_AUDIOVAE_MISSING_FROM_REPOSITORY")
    return sorted(required|{vae}|{n for n in names if "/" not in n and n.endswith((".json",".model",".txt",".tiktoken"))})

def load_model(inventory_path,*,device='cpu'):
    if device not in ('cpu','cuda'):raise ValueError('VOXCPM_DEVICE')
    if device=='cuda' and os.getenv('CORINGA_FREE_GPU_AUTHORIZED')!='1':raise ValueError('VOXCPM_GPU_NOT_AUTHORIZED')
    import torch,numpy as np,soundfile as sf
    from huggingface_hub import HfApi,snapshot_download
    from voxcpm import VoxCPM
    from importlib.metadata import version
    torch.set_num_threads(min(4,os.cpu_count() or 2))
    if device=="cuda" and (not torch.cuda.is_available() or torch.cuda.get_device_properties(0).total_memory<12*1024**3):raise ValueError("VOXCPM_GPU_UNAVAILABLE")
    model_id=MODEL_ID
    info=HfApi().model_info(model_id,revision=REVISION,token=False,files_metadata=True)
    if not info.sha or not info.card_data or info.card_data.get("license")!="apache-2.0":raise ValueError("MODEL_LICENSE_OR_REVISION")
    if info.sha!=REVISION:raise ValueError("VOICE_REVISION_MISMATCH")
    selected=model_inventory([s.rfilename for s in info.siblings])
    snapshot=snapshot_download(model_id,revision=info.sha,token=False,allow_patterns=selected)
    for name in selected:
        f=Path(snapshot)/name
        remote=next(s for s in info.siblings if s.rfilename==name)
        if not f.is_file() or (remote.size is not None and f.stat().st_size!=remote.size):raise ValueError("VOICE_FILE_INCOMPLETE:"+name)
        if remote.lfs and remote.lfs.sha256:
            with f.open("rb") as stream:actual=hashlib.file_digest(stream,"sha256").hexdigest()
            if actual!=remote.lfs.sha256:raise ValueError("VOICE_FILE_HASH:"+name)
    Path(inventory_path).write_text(json.dumps({"revision":info.sha,"files":selected,"status":"VERIFIED_BEFORE_MODEL_LOAD"},indent=2))
    # No remote inference; disable optional denoiser and optimization.
    model=VoxCPM.from_pretrained(snapshot,device=device,optimize=False,load_denoiser=False,local_files_only=True)

    return model

def run(out):
    import torch,numpy as np,soundfile as sf
    from importlib.metadata import version
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    model=load_model(out/"inventory.json")
    info=type("Revision",(),{"sha":REVISION})()
    model_id=MODEL_ID
    load=time.monotonic()-start
    torch.manual_seed(42);start=time.monotonic()
    wav=model.generate(text="("+STYLE+")"+TEXT,cfg_value=2.0,inference_timesteps=10,max_len=768,retry_badcase=False)
    elapsed=time.monotonic()-start;sr=int(model.tts_model.sample_rate)
    wav=np.asarray(wav).reshape(-1)
    if not np.isfinite(wav).all() or not 3<=len(wav)/sr<=45 or np.max(np.abs(wav))<.01:raise ValueError("AUDIO_INVALID")
    path=out/"voxcpm2-ptbr.wav";sf.write(path,wav,sr,subtype="PCM_16")
    receipt={"model":model_id,"revision":info.sha,"package":version("voxcpm"),"device":"cpu","license":"Apache-2.0","duration_s":len(wav)/sr,"load_s":load,"inference_s":elapsed,"rtf":elapsed/(len(wav)/sr),"sample_rate":sr,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"text":TEXT,"style":STYLE,"production_authorized":False,"publish":False,"status":"PENDING_LISTENING_AND_ASR"}
    (out/"receipt.json").write_text(json.dumps(receipt,ensure_ascii=False,indent=2));print("E412_VOICE",json.dumps(receipt,ensure_ascii=False),flush=True)

if __name__=="__main__":
    import sys
    run(sys.argv[1])
