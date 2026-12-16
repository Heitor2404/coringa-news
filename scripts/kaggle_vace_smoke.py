"""Standalone GPU smoke for Kaggle or a user-owned CUDA machine.
Only synthetic input. No project/cofre credentials, no external inference.
Run in an authorized free session; never treated as production attestation.
"""
import hashlib,json,os,shutil,subprocess,sys,time
from pathlib import Path

MODEL="Wan-AI/Wan2.1-VACE-1.3B-diffusers"
REVISION="ec4d2cb062b548996b179d493fdd05340de702a1"
DIFFUSERS="0.35.1"
W,H,N,FPS=432,768,9,16

def sha(path):
    with Path(path).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def fixture():
    from PIL import Image,ImageDraw
    video=[];mask=[];original=[]
    for i in range(N):
        im=Image.new("RGB",(W,243),"#91b6d0");d=ImageDraw.Draw(im)
        d.rectangle((0,155,W,242),fill="#416c59")
        d.rectangle((40+i*12,118,100+i*12,163),fill="#b99542")
        canvas=Image.new("RGB",(W,H));y=(H-im.height)//2
        canvas.paste(im,(0,y));m=Image.new("L",(W,H),255);m.paste(0,(0,y,W,y+im.height))
        video.append(canvas);mask.append(m);original.append(im)
    return video,mask,original

def main(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    result={"provider":"kaggle_or_owned_cuda","model":MODEL,"revision":REVISION,"publish":False,
            "coverage_credit":False,"synthetic_input":True,"status":"STARTED","cost_usd_attested":False}
    def save():
        (out/"summary.json").write_text(json.dumps(result,indent=2))
    save();started=time.monotonic()
    try:
        import torch
        if os.getenv("CORINGA_FREE_GPU_AUTHORIZED")!="1":raise RuntimeError("FREE_GPU_AUTHORIZATION_REQUIRED")
        if not torch.cuda.is_available():raise RuntimeError("NO_CUDA")
        prop=torch.cuda.get_device_properties(0)
        result["gpu"]={"name":prop.name,"vram_bytes":prop.total_memory,"count":torch.cuda.device_count(),"torch":torch.__version__}
        if prop.total_memory<12*1024**3:raise RuntimeError("INSUFFICIENT_VRAM_FOR_PROFILE")
        if not shutil.which("ffmpeg"):raise RuntimeError("NO_FFMPEG")
        from importlib.metadata import version
        if version("diffusers")!=DIFFUSERS:raise RuntimeError("DIFFUSERS_VERSION_MISMATCH")
        from huggingface_hub import snapshot_download
        from diffusers import WanVACEPipeline
        from PIL import Image
        video,mask,original=fixture()
        # Only a pinned public model snapshot; no access token passed.
        folder=snapshot_download(MODEL,revision=REVISION,token=False,allow_patterns=["*.json","*.safetensors","*.model","*.txt"])
        result["snapshot"]=Path(folder).name
        dtype=torch.bfloat16 if torch.cuda.is_bf16_supported(including_emulation=False) else torch.float16
        result["dtype"]=str(dtype);result["memory_profile"]="sequential_cpu_offload";result["guidance_scale"]=1.0;save()
        pipe=WanVACEPipeline.from_pretrained(folder,torch_dtype=dtype,local_files_only=True)
        # T4 has only ~14.56 GiB usable VRAM. Offload submodules, not entire models.
        pipe.enable_sequential_cpu_offload(gpu_id=0)
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        t=time.monotonic()
        frames=pipe(video=video,mask=mask,prompt="Extend the same sky and grassy landscape vertically, stable background, consistent lighting, no text",height=H,width=W,num_frames=N,num_inference_steps=8,guidance_scale=1.0,generator=torch.Generator().manual_seed(42),output_type="pil").frames[0]
        result["inference_s"]=round(time.monotonic()-t,2)
        result["peak_gpu_allocated_bytes"]=torch.cuda.max_memory_allocated()
        if len(frames)!=N:raise RuntimeError("FRAME_COUNT_MISMATCH")
        raw=out/"raw";restored=out/"restored";raw.mkdir();restored.mkdir()
        for i,(frame,im) in enumerate(zip(frames,original)):
            frame=frame.convert("RGB")
            if frame.size!=(W,H):raise RuntimeError("SIZE_MISMATCH")
            frame.save(raw/f"{i:05}.png")
            y=(H-im.height)//2;frame.paste(im,(0,y))
            if frame.crop((0,y,W,y+im.height)).tobytes()!=im.tobytes():raise RuntimeError("PIXEL_MISMATCH")
            frame.save(restored/f"{i:05}.png")
        output=out/"protected.mp4"
        subprocess.run(["ffmpeg","-v","error","-nostdin","-framerate",str(FPS),"-i",str(restored/"%05d.png"),"-an","-c:v","libx264rgb","-crf","0","-pix_fmt","rgb24",str(output)],check=True,timeout=120)
        check=out/"decoded";check.mkdir()
        subprocess.run(["ffmpeg","-v","error","-nostdin","-i",str(output),"-fps_mode","passthrough",str(check/"%05d.png")],check=True,timeout=120)
        a=sorted(restored.glob("*.png"));b=sorted(check.glob("*.png"))
        if len(a)!=N or len(b)!=N:raise RuntimeError("DECODE_COUNT_MISMATCH")
        for x,y in zip(a,b):
            with Image.open(x) as im,Image.open(y) as decoded:
                if im.convert("RGB").tobytes()!=decoded.convert("RGB").tobytes():raise RuntimeError("ROUNDTRIP_MISMATCH")
        result.update(status="SMOKE_INFERENCE_COMPLETE_PENDING_ART_REVIEW",frames=N,fps=FPS,duration_s=N/FPS,
                      output_sha256=sha(output),protected_pixels=True,production_authorized=False)
    except Exception as exc:
        result.update(status="BLOCKED_OR_FAILED",reason=type(exc).__name__+":"+str(exc)[:300])
        raise
    finally:
        result["elapsed_s"]=round(time.monotonic()-started,2);save()
        print("CORINGA GPU SMOKE",json.dumps(result),flush=True)

if __name__=="__main__":
    main(sys.argv[1] if len(sys.argv)>1 else "/kaggle/working/coringa-vace-smoke")
