"""CPU-only LTX provenance/compatibility report: never download model weights."""
import json,re,subprocess,sys
from pathlib import Path
from scripts.e412_ltx_runtime import REPO,REVISION,PROFILE

def run(out):
    import yaml
    from huggingface_hub import HfApi
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    repo=out/"upstream";subprocess.run(["git","init","-q",str(repo)],check=True,timeout=15)
    subprocess.run(["git","-C",str(repo),"fetch","--depth=1",REPO,REVISION],check=True,timeout=90)
    subprocess.run(["git","-C",str(repo),"checkout","--detach","FETCH_HEAD"],check=True,timeout=30)
    if subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD"],text=True).strip()!=REVISION:raise ValueError("LTX_REVISION")
    cfg=yaml.safe_load((repo/"configs"/(PROFILE+".yaml")).read_text())
    if cfg["precision"]!="bfloat16" or cfg["pipeline_type"]!="multi-scale":raise ValueError("LTX_PROFILE_CHANGED")
    api=HfApi();models=[]
    requests=[("Lightricks/LTX-Video",[cfg["checkpoint_path"],cfg["spatial_upscaler_model_path"]]),(cfg["text_encoder_model_name_or_path"],None)]
    for model_id,names in requests:
        info=api.model_info(model_id,files_metadata=True,token=False)
        if info.private or info.gated or not re.fullmatch(r"[a-f0-9]{40}",info.sha or ""):raise ValueError("LTX_PUBLIC_REVISION")
        if names is None:
            files=[x for x in info.siblings if x.rfilename.startswith(("text_encoder/","tokenizer/"))]
            # Prefer safetensors when both variants exist.
            if any(x.rfilename.startswith("text_encoder/") and x.rfilename.endswith(".safetensors") for x in files):
                files=[x for x in files if not x.rfilename.endswith((".bin",".bin.index.json"))]
        else:
            files=[x for x in info.siblings if x.rfilename in names]
            if {x.rfilename for x in files}!=set(names):raise ValueError("LTX_MISSING_WEIGHT")
        if not files or any(x.size is None for x in files):raise ValueError("LTX_FILE_SIZE_UNKNOWN")
        rows=[{"file":x.rfilename,"bytes":x.size,"lfs_sha256":x.lfs.sha256 if x.lfs else None,"blob_id":x.blob_id} for x in files]
        if not any(x["lfs_sha256"] for x in rows):raise ValueError("LTX_WEIGHT_HASH_MISSING")
        models.append({"repo":model_id,"revision":info.sha,"license_declared":info.card_data.get("license") if info.card_data else None,"bytes":sum(x["bytes"] for x in rows),"files":rows})
    row={"status":"WEIGHTS_DISCOVERED_NATIVE_BF16_REQUIRED","runtime_revision":REVISION,"profile":PROFILE,"models":models,"total_bytes":sum(x["bytes"] for x in models),"hardware":{"T4_native_bf16":False,"L4_candidate_not_verified":True},"license_review_complete":False,"cost_usd":0,"production_authorized":False,"publish":False,"coverage_credit":False}
    (out/"report.json").write_text(json.dumps(row,indent=2));print("E412_LTX_PREFLIGHT",json.dumps({**row,"models":[{k:v for k,v in m.items() if k!="files"} for m in models]}),flush=True)

if __name__=="__main__":run(sys.argv[1])
