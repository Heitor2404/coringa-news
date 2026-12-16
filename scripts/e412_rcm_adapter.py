"""Local four-step rCM route using Claude's demonstrated runtime.
No automatic download, no cloud submission, no paid fallback.
"""
import json, os, subprocess, sys
from pathlib import Path
from scripts.visual_recovery_executor import verify_weights,digest

PINNED=[["Wan-AI/Wan2.1-VACE-1.3B-diffusers","ec4d2cb062b548996b179d493fdd05340de702a1","text_encoder/model-00001-of-00003.safetensors","a8e861969c7433e707cc5a74065d795d36cca07ec96eb6763eb4083df7248f58"],["Wan-AI/Wan2.1-VACE-1.3B-diffusers","ec4d2cb062b548996b179d493fdd05340de702a1","text_encoder/model-00002-of-00003.safetensors","d57d948ece4837d850b7a859a4415121d57cacf8b9ee1d4db200c67f592902d7"],["Wan-AI/Wan2.1-VACE-1.3B-diffusers","ec4d2cb062b548996b179d493fdd05340de702a1","text_encoder/model-00003-of-00003.safetensors","0da9ee284e21d1406df708788db1d502d95d75f69faa25cd26151bf8829b7c5f"],["Wan-AI/Wan2.1-VACE-1.3B-diffusers","ec4d2cb062b548996b179d493fdd05340de702a1","transformer/diffusion_pytorch_model-00001-of-00002.safetensors","192804a4e10b5bb0a13f5c224bc4ec9707b3b8cc0def8eea005dbce7c9d6752a"],["Wan-AI/Wan2.1-VACE-1.3B-diffusers","ec4d2cb062b548996b179d493fdd05340de702a1","transformer/diffusion_pytorch_model-00002-of-00002.safetensors","dadaf1d5e9ccf826e2c497aa9fc2756a044f606d0aa919e5405a734a121bcf7e"],["Wan-AI/Wan2.1-VACE-1.3B-diffusers","ec4d2cb062b548996b179d493fdd05340de702a1","vae/diffusion_pytorch_model.safetensors","d6e524b3fffede1787a74e81b30976dce5400c4439ba64222168e607ed19e793"],["worstcoder/rcm-Wan","142d77a331f1516fea772607c1bf25a2785a2505","rCM_Wan2.1_T2V_1.3B_480p.pt","3baa20e8e64c7f1ee6e4a377f5a04b8e4d193e0a1a1241814879a004fd77370a"]]
RUNTIME=Path(__file__).with_name("visual_recovery_wan_runtime.py").resolve()

def run_rcm(config, work, raw, prompt, count):
    from scripts.visual_recovery_mp4 import encode,probe,FINAL,FPS
    if config.get("authorized_local") is not True or config.get("incremental_cost_usd")!=0:
        raise RuntimeError("RCM_NOT_AUTHORIZED")
    device=config.get("device")
    if device not in ("cpu","cuda") or not 5<=count<=81 or count%4!=1 or not prompt.strip():
        raise ValueError("RCM_REQUEST")
    work,raw=Path(work).resolve(),Path(raw).resolve()
    base=Path(config["base_model"]).resolve()
    distilled=Path(config["distilled"]).resolve()
    verify_weights(base,config["weight_sha256"])
    for repo,revision,name,sha in PINNED:
        path=distilled if repo=="worstcoder/rcm-Wan" else base/name
        if not path.is_file() or digest(path)!=sha:raise ValueError("RCM_PINNED_WEIGHT_MISMATCH:"+name)
    stage=work/"rcm";stage.mkdir(exist_ok=False)
    prompt_file=stage/"prompt.txt";prompt_file.write_text(prompt)
    py=Path(config.get("python",sys.executable)).resolve()
    env={k:os.environ[k] for k in ("PATH","HOME","LANG","LD_LIBRARY_PATH","CUDA_VISIBLE_DEVICES","TMPDIR") if k in os.environ}
    env.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
    for phase,extra in (("text",["--prompt-file",prompt_file]),("condition",["--prep",work/"prep"]),("denoise",["--distilled",distilled,"--steps","4","--seed","42"]),("decode",[])):
        subprocess.run([str(x) for x in [py,RUNTIME,phase,"--work",stage,"--repo",base,"--device",device,*extra]],env=env,check=True,timeout=7200 if device=="cpu" else 1800)
    if len(list((stage/"generated").glob("*.png")))!=count:raise ValueError("RCM_OUTPUT_COUNT")
    encode(stage/"generated",raw,True)
    if probe(raw)!=(*FINAL,FPS,count):raise ValueError("RCM_OUTPUT_CONTRACT")
    return {"path":str(raw),"sha256":digest(raw),"runtime":"wan-vace-rcm-4","steps":4,"device":device,"review":"PENDING","coverage_credit":False,"publish":False}
