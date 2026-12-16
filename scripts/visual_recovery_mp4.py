"""Bounded MP4 adapter for VACE. No model invocation unless explicitly requested."""
import argparse,json,subprocess,tempfile
from fractions import Fraction
from pathlib import Path
from scripts.visual_recovery_executor import prepare_png_frames,restore_png_frames,run_model,digest

FPS=16
TARGET=(480,848) # aligned to 16; final normalized to exact 9:16
FINAL=(432,768)

def ff(*args):
    subprocess.run(["ffmpeg","-v","error","-nostdin","-y",*map(str,args)],check=True,timeout=120)

def probe(path):
    raw=subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-count_frames","-show_entries","stream=width,height,avg_frame_rate,nb_read_frames","-of","json",str(path)],timeout=60)
    s=json.loads(raw)["streams"][0]
    return int(s["width"]),int(s["height"]),Fraction(s["avg_frame_rate"]),int(s["nb_read_frames"])

def decode(path,out,count,normalize=False,start_s=0):
    out.mkdir()
    if not isinstance(start_s,(int,float)) or not 0<=start_s<86400:raise ValueError("invalid source start")
    args=(["-ss",str(start_s)] if start_s else [])+["-i",path]
    if normalize: args+=["-vf",f"fps={FPS}"]
    else: args+=["-fps_mode","passthrough"]
    ff(*args,"-frames:v",count,"-threads",1,out/"%05d.png")
    if len(list(out.glob("*.png")))!=count: raise ValueError("insufficient frames")

def encode(folder,out,lossless=False):
    args=["-framerate",FPS,"-start_number",0,"-i",folder/"%05d.png","-an"]
    if lossless: args+=["-c:v","libx264rgb","-crf",0,"-pix_fmt","rgb24"]
    else: args+=["-c:v","libx264","-crf",18,"-pix_fmt","yuv420p"]
    ff(*args,"-threads",2,out)

def prepare(source,work,count,start_s=0):
    if type(count) is not int or not 5<=count<=81 or count%4!=1: raise ValueError("invalid 4n+1 frame count")
    work=Path(work);work.mkdir(exist_ok=False)
    source=Path(source).resolve()
    decode(source,work/"source",count,True,start_s)
    prepare_png_frames(work/"source",work/"prep",FINAL)
    encode(work/"prep/conditioning",work/"conditioning.mp4",True)
    encode(work/"prep/mask",work/"mask.mp4",True)
    for name in ("conditioning.mp4","mask.mp4"):
        if probe(work/name)!=(*FINAL,Fraction(FPS),count): raise ValueError("bad conditioning media")
    return {"source_sha256":digest(source),"frames":count,"fps":FPS,"source_in_seconds":start_s,"conditioning_sha256":digest(work/"conditioning.mp4"),"mask_sha256":digest(work/"mask.mp4")}

def finalize(work,generated,output,count):
    work=Path(work);generated=Path(generated);output=Path(output)
    if output.exists(): raise FileExistsError(output)
    w,h,fps,n=probe(generated)
    if n!=count or fps!=FPS or abs(w/h-9/16)>.025: raise ValueError("generated time/aspect mismatch")
    # No temporal interpolation: source and output frame indices must agree.
    gen=work/"gen";gen.mkdir()
    ff("-i",generated,"-vf",f"scale={FINAL[0]}:{FINAL[1]}","-fps_mode","passthrough","-threads",1,gen/"%05d.png")
    qa=restore_png_frames(work/"source",gen,work/"restored")
    temp=work/"protected.mp4";encode(work/"restored",temp,True)
    if probe(temp)!=(*FINAL,Fraction(FPS),count):raise ValueError("protected output contract")
    # Verify encoded RGB pixels, not merely in-memory composition.
    from PIL import Image
    decoded=work/"check";decode(temp,decoded,count)
    for a,b in zip(sorted((work/"restored").glob("*.png")),sorted(decoded.glob("*.png"))):
        with Image.open(a) as x,Image.open(b) as y:
            if x.convert("RGB").tobytes()!=y.convert("RGB").tobytes():raise ValueError("encoded pixels differ")
    output.parent.mkdir(parents=True,exist_ok=True)
    import shutil
    with output.open("xb") as dst,temp.open("rb") as src: shutil.copyfileobj(src,dst)
    return dict(qa,sha256=digest(output),generated_sha256=digest(generated),fps=FPS,dimensions=list(FINAL),lossless_pixel_roundtrip=True)

def execute(source,output,config,prompt,count=49,start_s=0):
    output=Path(output).resolve()
    if output.exists():raise FileExistsError(output)
    with tempfile.TemporaryDirectory(prefix="coringa-vace-") as d:
        work=Path(d)/"work";meta=prepare(source,work,count,start_s)
        model_dir=work/"model";model_dir.mkdir()
        raw=model_dir/"generated.mp4"
        model=run_model("wan-vace-1.3b",config,raw,prompt,count,work/"conditioning.mp4",work/"mask.mp4")
        return dict(finalize(work,raw,output,count),input=meta,model=model,synthetic_fixture=False)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--source",required=True);p.add_argument("--output",required=True)
    p.add_argument("--config",required=True);p.add_argument("--prompt",required=True);p.add_argument("--frames",type=int,default=49);p.add_argument("--start",type=float,default=0)
    a=p.parse_args();print(json.dumps(execute(a.source,a.output,json.loads(Path(a.config).read_text()),a.prompt,a.frames,a.start)))
