"""Local, explicitly authorized Wan execution. Outputs are private review candidates."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from scripts.visual_recovery_contract import Recovery, receipt, prepare_frame, composite_sequence

def digest(p):
    h=hashlib.sha256()
    with Path(p).open("rb") as f:
        for chunk in iter(lambda:f.read(1048576),b""): h.update(chunk)
    return h.hexdigest()

def command(profile, python, repo, weights, output, prompt, frames=49, source=None, mask=None):
    if type(frames) is not int or not 5<=frames<=81 or frames%4!=1 or not prompt.strip():
        raise ValueError("invalid bounded generation request")
    if profile=="wan-vace-1.3b":
        if source is None or mask is None: raise ValueError("VACE needs source and mask")
        return [str(python),str(repo/"vace/vace_wan_inference.py"),"--model_name","vace-1.3B","--size","480p","--ckpt_dir",str(weights),"--src_video",str(source),"--src_mask",str(mask),"--frame_num",str(frames),"--offload_model","True","--t5_cpu","--base_seed","42","--save_dir",str(output.parent),"--save_file",str(output),"--prompt",prompt]
    if profile=="wan-ti2v-5b":
        if mask is not None: raise ValueError("TI2V is not outpainting")
        args=[str(python),str(repo/"generate.py"),"--task","ti2v-5B","--size","704*1280","--ckpt_dir",str(weights),"--frame_num",str(frames),"--offload_model","True","--convert_model_dtype","--t5_cpu","--base_seed","42","--save_file",str(output),"--prompt",prompt]
        if source is not None: args+=["--image",str(source)]
        return args
    raise ValueError("unsupported executor")

def verify_weights(folder, manifest):
    if not isinstance(manifest,dict) or not manifest: raise ValueError("empty weight manifest")
    root=Path(folder).resolve()
    actual={str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    if actual!=set(manifest): raise ValueError("weight inventory mismatch")
    for name,expected in manifest.items():
        p=(root/name).resolve()
        if not p.is_relative_to(root) or digest(p)!=expected: raise ValueError("weight hash mismatch")

def run_model(profile, config, output, prompt, frames=49, source=None, mask=None):
    if profile=="ltx-video":
        if mask is not None:raise ValueError("LTX_NOT_OUTPAINT")
        from scripts.e412_ltx_runtime import run
        return run(config,output,prompt,source=source,frames=frames)
    if config.get("authorized_local") is not True or config.get("incremental_cost_usd")!=0:
        raise RuntimeError("GPU_NOT_AUTHORIZED")
    repo=Path(config["repo"]).resolve(); weights=Path(config["weights"]).resolve()
    py=Path(config["python"]).resolve()
    env={k:os.environ[k] for k in ("PATH","HOME","LANG","LD_LIBRARY_PATH","CUDA_VISIBLE_DEVICES","TMPDIR") if k in os.environ}
    env.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
    subprocess.run([str(py),"-c","import torch; assert torch.cuda.is_available()"],env=env,check=True,timeout=30)
    rev=subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD"],text=True,timeout=15).strip()
    if rev!=config["revision"] or subprocess.check_output(["git","-C",str(repo),"status","--porcelain","--untracked-files=no"],text=True,timeout=15).strip():
        raise ValueError("runtime revision mismatch")
    verify_weights(weights,config["weight_sha256"])
    output=Path(output).resolve()
    if output.exists(): raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    args=command(profile,py,repo,weights,output,prompt,frames,Path(source).resolve() if source else None,Path(mask).resolve() if mask else None)
    subprocess.run(args,cwd=repo,env=env,check=True,timeout=1800)
    if not output.is_file() or not output.stat().st_size: raise RuntimeError("NO_GENERATED_MEDIA")
    return {"path":str(output),"sha256":digest(output),"revision":rev,"review":"PENDING","publish":False,"coverage_credit":False}

def prepare_png_frames(source_dir, output_dir, target=(432,768)):
    from PIL import Image
    source=sorted(Path(source_dir).glob("*.png"))
    if not source: raise ValueError("missing source frames")
    out=Path(output_dir); out.mkdir(parents=True,exist_ok=False)
    for sub in ("conditioning","mask"): (out/sub).mkdir()
    for i,p in enumerate(source):
        with Image.open(p) as im: canvas,mask=prepare_frame(im.convert("RGB"),target)
        canvas.save(out/"conditioning"/f"{i:05}.png");mask.save(out/"mask"/f"{i:05}.png")
    return len(source)

def restore_png_frames(source_dir, generated_dir, output_dir):
    from PIL import Image
    def frames(folder):
        for p in sorted(Path(folder).glob("*.png")):
            with Image.open(p) as im: yield im.convert("RGB")
    out=Path(output_dir);out.mkdir(parents=True,exist_ok=False)
    n=0; prev=None; drift=[]
    for frame in composite_sequence(frames(source_dir),frames(generated_dir)):
        if frame.width*16!=frame.height*9: raise ValueError("not 9:16")
        if prev is not None:
            from PIL import ImageChops,ImageStat
            drift.append(sum(ImageStat.Stat(ImageChops.difference(prev,frame)).mean)/3)
        frame.save(out/f"{n:05}.png");prev=frame;n+=1
    if not n: raise ValueError("empty result")
    return {"frames":n,"mean_frame_delta":sum(drift)/max(1,len(drift)),"review":"PENDING","coverage_credit":False,"publish":False}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("profile",choices=["wan-vace-1.3b","wan-ti2v-5b","ltx-video"])
    p.add_argument("--config",required=True);p.add_argument("--output",required=True);p.add_argument("--prompt",required=True)
    p.add_argument("--frames",type=int,default=49);p.add_argument("--source");p.add_argument("--mask")
    a=p.parse_args()
    print(json.dumps(run_model(a.profile,json.loads(Path(a.config).read_text()),a.output,a.prompt,a.frames,a.source,a.mask)))
