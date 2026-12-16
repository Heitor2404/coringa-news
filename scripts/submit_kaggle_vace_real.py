"""Private 2-second public-footage VACE benchmark. No project media transfer."""
import json,re,os,sys
from pathlib import Path
from scripts.submit_kaggle_vace_smoke import cli,owner,remaining_hours
from scripts.prepare_kaggle_vace import prepare
from scripts.verify_kaggle_vace_smoke import verify

SLUG="coringa-vace-real-01"
SOURCE="https://mdn.github.io/shared-assets/videos/flower.mp4"
MODEL_REVISION="ec4d2cb062b548996b179d493fdd05340de702a1"
FRAMES=33

def make_notebook(source):
    n=json.loads(Path(source).read_text())
    n["cells"][0]["source"]=["# Private VACE real-footage benchmark\n","Public MDN example, 33 frames, 16fps. Not for publication or factual credit."]
    for cell in n["cells"]:
        if cell["cell_type"]!="code":continue
        c="".join(cell["source"])
        if "def fixture():" in c:
            c=c.replace("W,H,N,FPS=432,768,9,16","W,H,N,FPS=432,768,33,16")
            a=c.index("def fixture():");b=c.index("def main(out):",a)
            c=c[:a]+'''SOURCE_URL="https://mdn.github.io/shared-assets/videos/flower.mp4"

def fixture():
    from PIL import Image
    from urllib.request import urlopen,Request
    import tempfile
    root=Path("/kaggle/working/real-source");root.mkdir(exist_ok=False)
    src=root/"source.mp4"
    with urlopen(Request(SOURCE_URL,headers={"User-Agent":"CoringaResearch/1.0"}),timeout=60) as r:
        data=r.read(8*1024*1024+1)
    if len(data)>8*1024*1024:raise RuntimeError("PUBLIC_SOURCE_SIZE_LIMIT")
    src.write_bytes(data)
    frames=root/"frames";frames.mkdir()
    subprocess.run(["ffmpeg","-v","error","-nostdin","-i",str(src),"-vf","fps=16","-frames:v",str(N),"-threads","1",str(frames/"%05d.png")],check=True,timeout=120)
    files=sorted(frames.glob("*.png"))
    if len(files)!=N:raise RuntimeError("PUBLIC_SOURCE_TOO_SHORT")
    video=[];mask=[];original=[]
    for p in files:
        with Image.open(p) as im:
            im=im.convert("RGB")
            if im.width<=im.height:raise RuntimeError("PUBLIC_SOURCE_NOT_LANDSCAPE")
            h=H if im.width*H<W*im.height else W*im.height//im.width
            if h>=H:raise RuntimeError("PUBLIC_SOURCE_NO_OUTPAINT")
            im=im.resize((W,h),Image.Resampling.LANCZOS)
        canvas=Image.new("RGB",(W,H));y=(H-im.height)//2
        canvas.paste(im,(0,y));m=Image.new("L",(W,H),255);m.paste(0,(0,y,W,y+im.height))
        video.append(canvas);mask.append(m);original.append(im)
    return video,mask,original

'''+c[b:]
            c=c.replace('"synthetic_input":True','"synthetic_input":False,"public_benchmark_only":True,"source_url":SOURCE_URL')
            c=c.replace("video,mask,original=fixture()","video,mask,original=fixture()\n        result[\"source_sha256\"]=sha(Path(\"/kaggle/working/real-source/source.mp4\"));save()")
            c=c.replace("Extend the same sky and grassy landscape vertically, stable background, consistent lighting, no text","Extend the same natural surroundings above and below the original flower footage, coherent natural colors, stable background, no text or new focal subjects")
            c=c.replace("num_inference_steps=8","num_inference_steps=8")
            c=c.replace('SMOKE_INFERENCE_COMPLETE_PENDING_ART_REVIEW','REAL_INFERENCE_COMPLETE_PENDING_ART_REVIEW')
        elif 'main("/kaggle/working/coringa-vace-smoke")' in c:
            c=c.replace('main("/kaggle/working/coringa-vace-smoke")','main("/kaggle/working/coringa-vace-real-01")')
        cell["source"]=c.splitlines(keepends=True)
    return n

def submit(root):
    if not os.environ.get("KAGGLE_API_TOKEN"):raise RuntimeError("KAGGLE_SECRET_MISSING")
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    username=owner()
    quota=remaining_hours(cli("quota","-v"))
    print("KAGGLE_FREE_GPU_REMAINING_HOURS",quota,flush=True)
    if quota<1:raise RuntimeError("INSUFFICIENT_FREE_GPU_QUOTA")
    previous=username+"/coringa-vace-smoke"
    if "KernelWorkerStatus.COMPLETE" not in cli("kernels","status",previous):raise RuntimeError("KAGGLE_SMOKE_NOT_COMPLETE")
    cli("kernels","output",previous,"-p",str(root/"smoke"))
    print("KAGGLE_PREREQUISITE",json.dumps(verify(root/"smoke")),flush=True)
    # Dedicated new slug; list owned notebooks to prevent duplicate submission.
    listing=cli("kernels","list","--mine","--search",SLUG,"--csv")
    if SLUG in listing:raise RuntimeError("KAGGLE_REAL_BENCHMARK_ALREADY_EXISTS")
    notebook=root/"notebook.ipynb";notebook.write_text(json.dumps(make_notebook("notebooks/coringa_vace_smoke.ipynb")))
    folder=root/"submission";prepare(username,folder,notebook)
    meta=folder/"kernel-metadata.json";m=json.loads(meta.read_text());m["id"]=username+"/"+SLUG;m["title"]="Coringa VACE real 01";meta.write_text(json.dumps(m))
    pushed=cli("kernels","push","-p",str(folder),"--timeout","3600","--accelerator","NvidiaTeslaT4")
    if "error" in pushed.lower() or "https://www.kaggle.com/code/" not in pushed:raise RuntimeError("KAGGLE_REAL_PUSH_UNCONFIRMED_DO_NOT_RETRY")
    print("KAGGLE_REAL_PRIVATE_KERNEL",m["id"],flush=True)
    print("KAGGLE_REAL_PUSH_ACCEPTED",flush=True)
    print(cli("kernels","status",m["id"]),flush=True)

if __name__=="__main__":submit(sys.argv[1])
