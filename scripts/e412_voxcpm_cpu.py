"""Independent CPU VoxCPM2 voice design pilot. No production voice replacement."""
import hashlib,inspect,json,os,time
from pathlib import Path

TEXT="Você já se perguntou por que algumas máquinas conseguem mover toneladas com tanta precisão? O segredo não está apenas na força, mas na maneira como a energia é transferida."
STYLE="Adult male narrator, native Brazilian Portuguese, cinematic documentary, deep warm voice, natural rhythm, clear diction, no exaggerated drama"

def run(out):
    import torch,numpy as np,soundfile as sf
    from huggingface_hub import HfApi,snapshot_download
    from voxcpm import VoxCPM
    from importlib.metadata import version
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(min(4,os.cpu_count() or 2))
    model_id="openbmb/VoxCPM2"
    info=HfApi().model_info(model_id,token=False)
    if not info.sha or not info.card_data or info.card_data.get("license")!="apache-2.0":raise ValueError("MODEL_LICENSE_OR_REVISION")
    snapshot=snapshot_download(model_id,revision=info.sha,token=False,allow_patterns=["*.json","*.safetensors","*.model","*.txt","*.tiktoken"])
    # No remote inference; disable optional denoiser and optimization.
    start=time.monotonic()
    model=VoxCPM.from_pretrained(snapshot,device="cpu",optimize=False,load_denoiser=False,local_files_only=True)
    load=time.monotonic()-start
    torch.manual_seed(42);start=time.monotonic()
    wav=model.generate(text="("+STYLE+")"+TEXT,cfg_value=2.0,inference_timesteps=10)
    elapsed=time.monotonic()-start;sr=int(model.tts_model.sample_rate)
    wav=np.asarray(wav).reshape(-1)
    if not np.isfinite(wav).all() or not 3<=len(wav)/sr<=45 or np.max(np.abs(wav))<.01:raise ValueError("AUDIO_INVALID")
    path=out/"voxcpm2-ptbr.wav";sf.write(path,wav,sr,subtype="PCM_16")
    receipt={"model":model_id,"revision":info.sha,"package":version("voxcpm"),"device":"cpu","license":"Apache-2.0","duration_s":len(wav)/sr,"load_s":load,"inference_s":elapsed,"rtf":elapsed/(len(wav)/sr),"sample_rate":sr,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"text":TEXT,"style":STYLE,"production_authorized":False,"publish":False,"status":"PENDING_LISTENING_AND_ASR"}
    (out/"receipt.json").write_text(json.dumps(receipt,ensure_ascii=False,indent=2));print("E412_VOICE",json.dumps(receipt,ensure_ascii=False),flush=True)

if __name__=="__main__":
    import sys
    run(sys.argv[1])
