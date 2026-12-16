"""LTX 2B bounded offline runtime adapter; no automatic paid or GPU submission."""
import os,subprocess
from pathlib import Path
from scripts.visual_recovery_executor import digest,verify_weights
REPO="https://github.com/Lightricks/LTX-Video"
REVISION="50f0aef1297574a4b29acbdb874e3a363a6d5f2e"
PROFILE="ltxv-2b-0.9.8-distilled"
def command(python,repo,config,output,prompt,source=None,frames=33):
    if not 9<=frames<=49 or frames%8!=1 or not 120<=len(prompt.strip())<=1000:raise ValueError("LTX_BOUNDED_PROMPT_OR_FRAMES")
    args=[str(python),str(Path(repo)/"inference.py"),"--pipeline_config",str(config),"--output_path",str(output),"--prompt",prompt,"--height","768","--width","448","--num_frames",str(frames),"--frame_rate","16","--seed","42","--offload_to_cpu","true"]
    if source:args+=["--conditioning_media_paths",str(source),"--conditioning_start_frames","0","--conditioning_strengths","1"]
    return args

def run(cfg,output,prompt,source=None,frames=33):
    if cfg.get("authorized_local") is not True or cfg.get("incremental_cost_usd")!=0 or cfg.get("weights_license_reviewed") is not True or os.getenv("CORINGA_FREE_GPU_AUTHORIZED")!="1":raise ValueError("LTX_RUNTIME_NOT_AUTHORIZED")
    repo,weights=Path(cfg["repo"]).resolve(),Path(cfg["weights"]).resolve()
    if subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD"],text=True).strip()!=REVISION or subprocess.check_output(["git","-C",str(repo),"status","--porcelain","--untracked-files=no"],text=True).strip():raise ValueError("LTX_RUNTIME_REVISION")
    verify_weights(weights,cfg["weight_sha256"])
    import yaml
    profile=yaml.safe_load((repo/"configs"/(PROFILE+".yaml")).read_text())
    for key in ("checkpoint_path","spatial_upscaler_model_path","text_encoder_model_name_or_path"):
        path=(weights/cfg["paths"][key]).resolve()
        if not path.is_relative_to(weights) or not path.exists():raise ValueError("LTX_MODEL_PATH")
        profile[key]=str(path)
    profile["prompt_enhancement_words_threshold"]=0
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=False)
    conf=output/"offline-config.yaml";conf.write_text(yaml.safe_dump(profile))
    py=Path(cfg["python"]).resolve()
    env={k:os.environ[k] for k in ("PATH","HOME","LANG","CUDA_VISIBLE_DEVICES","LD_LIBRARY_PATH","TMPDIR") if k in os.environ};env.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
    subprocess.run([str(py),"-c","import torch; assert torch.cuda.is_available() and torch.cuda.get_device_properties(0).total_memory >= 12*1024**3; assert torch.cuda.is_bf16_supported(including_emulation=False), 'LTX_NATIVE_BF16_REQUIRED'"],env=env,check=True,timeout=30)
    source=Path(source).resolve() if source else None
    if source and not source.is_file():raise ValueError("LTX_SOURCE_MISSING")
    subprocess.run(command(py,repo,conf,output,prompt,source,frames),cwd=repo,env=env,check=True,timeout=1800)
    files=list(output.glob("*.mp4"))
    if len(files)!=1:raise ValueError("LTX_OUTPUT")
    from scripts.visual_recovery_mp4 import probe
    w,h,fps,n=probe(files[0])
    if (w,h,fps,n)!=(448,768,16,frames):raise ValueError("LTX_OUTPUT_CONTRACT")
    return {"status":"ILLUSTRATIVE_PENDING_REVIEW","path":str(files[0]),"dimensions":[w,h],"frames":n,"fps":16,"sha256":digest(files[0]),"source_sha256":digest(source) if source else None,"profile":PROFILE,"revision":REVISION,"publish":False,"coverage_credit":False}
