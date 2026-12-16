"""One private real-footage inference with the original seam inside the generation mask."""
import inspect,json,re,os,sys,time,tempfile
from pathlib import Path
from PIL import Image
from scripts.submit_kaggle_vace_real import make_notebook as base_notebook,SOURCE,FRAMES,MODEL_REVISION
from scripts.submit_kaggle_vace_smoke import cli,owner,remaining_hours
from scripts.prepare_kaggle_vace import prepare
from scripts.verify_kaggle_vace_real import verify_real
from scripts.visual_recovery_regenerate import seam_geometry,seam_condition,seam_compose
from scripts.visual_recovery_mp4 import decode,probe,encode,ff,FINAL,FPS
from scripts.visual_recovery_executor import digest

SLUG="coringa-vace-seam-03"
MARGIN=80
FEATHER=24
STEPS=16

def make_notebook():
    n=base_notebook("notebooks/coringa_vace_smoke.ipynb")
    n["cells"][0]["source"]=["# Private VACE generative seam repair\n","Original margins explicitly regenerated; no factual or publication credit."]
    for cell in n["cells"]:
        if cell["cell_type"]!="code":continue
        c="".join(cell["source"])
        if "def fixture():" in c:
            pos=c.index("def fixture():")
            c=c[:pos]+"from PIL import Image\n"+ "\n".join(inspect.getsource(f) for f in (seam_geometry,seam_condition,seam_compose))+"\n"+c[pos:]
            old='canvas=Image.new("RGB",(W,H));y=(H-im.height)//2\n        canvas.paste(im,(0,y));m=Image.new("L",(W,H),255);m.paste(0,(0,y,W,y+im.height))'
            new=f'y=(H-im.height)//2\n        canvas,m,_,_=seam_condition(im,(W,H),(0,y,W,im.height),{MARGIN},{FEATHER})'
            if old not in c:raise ValueError("MASK_PATCH_NOT_APPLIED")
            c=c.replace(old,new)
            old='y=(H-im.height)//2;frame.paste(im,(0,y))\n            if frame.crop((0,y,W,y+im.height)).tobytes()!=im.tobytes():raise RuntimeError("PIXEL_MISMATCH")'
            new=f'y=(H-im.height)//2;frame,known,core=seam_compose(frame,im,(0,y,W,im.height),{MARGIN},{FEATHER})'
            if old not in c:raise ValueError("COMPOSITION_PATCH_NOT_APPLIED")
            c=c.replace(old,new).replace("num_inference_steps=8",f"num_inference_steps={STEPS}")
            c=c.replace("Extend the same natural surroundings above and below the original flower footage, coherent natural colors, stable background, no text or new focal subjects","Seamless continuous natural flower footage, extend the existing vegetation and softly defocused background above and below, consistent texture, perspective and lighting across the entire frame, no horizontal band, no border, no text")
            c=c.replace('out/"protected.mp4"','out/"artistic-master.mp4"').replace('protected_pixels=True,production_authorized=False',f'protected_pixels=False,protected_core=list(core),known_rect=list(known),mask_margin={MARGIN},feather={FEATHER},steps={STEPS},production_authorized=False')
            c=c.replace("REAL_INFERENCE_COMPLETE_PENDING_ART_REVIEW","SEAM_REGENERATION_PENDING_ART_REVIEW")
        elif 'main("/kaggle/working/coringa-vace-real-01")' in c:
            c=c.replace("coringa-vace-real-01",SLUG)
        cell["source"]=c.splitlines(keepends=True)
    return n

def submit(root,prior):
    previous=verify_real(prior)
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    if not os.environ.get("KAGGLE_API_TOKEN"):raise RuntimeError("KAGGLE_SECRET_MISSING")
    username=owner();quota=remaining_hours(cli("quota","-v"))
    print("KAGGLE_FREE_GPU_REMAINING_HOURS",quota,flush=True)
    if quota<1:raise RuntimeError("INSUFFICIENT_FREE_GPU_QUOTA")
    if SLUG in cli("kernels","list","--mine","--search",SLUG,"--csv"):
        raise RuntimeError("KERNEL_ALREADY_EXISTS_DO_NOT_DUPLICATE")
    notebook=root/"notebook.ipynb";notebook.write_text(json.dumps(make_notebook()))
    folder=root/"submission";prepare(username,folder,notebook)
    meta=folder/"kernel-metadata.json";m=json.loads(meta.read_text());m.update(id=username+"/"+SLUG,title="Coringa VACE seam 03");meta.write_text(json.dumps(m))
    pushed=cli("kernels","push","-p",str(folder),"--timeout","3600","--accelerator","NvidiaTeslaT4")
    if "error" in pushed.lower() or "https://www.kaggle.com/code/" not in pushed:raise RuntimeError("PUSH_UNCONFIRMED_DO_NOT_RETRY")
    print("KAGGLE_SEAM_PRIVATE_KERNEL",m["id"],flush=True)

def verify_and_preview(root,prior,out):
    root,prior,out=map(Path,(root,prior,out));out.mkdir(parents=True,exist_ok=False)
    old=verify_real(prior);summary=next(root.rglob("summary.json"));s=json.loads(summary.read_text())
    src=next(root.rglob("source.mp4"));master=summary.parent/"artistic-master.mp4";raw=summary.parent/"raw"
    if s.get("status")!="SEAM_REGENERATION_PENDING_ART_REVIEW" or s.get("revision")!=MODEL_REVISION or s.get("source_sha256")!=old["source_sha256"] or digest(src)!=old["source_sha256"] or digest(master)!=s.get("output_sha256"):raise ValueError("RECEIPT_BINDING")
    if any(s.get(k) is not False for k in ("protected_pixels","publish","coverage_credit","production_authorized")):raise ValueError("UNSAFE_RECEIPT")
    if (s.get("mask_margin"),s.get("feather"),s.get("steps"))!=(MARGIN,FEATHER,STEPS):raise ValueError("PROFILE_MISMATCH")
    if probe(master)!=(*FINAL,FPS,FRAMES):raise ValueError("VIDEO_GEOMETRY")
    oldvideo=next(prior.rglob("protected.mp4"))
    if digest(master)==digest(oldvideo):raise ValueError("UNCHANGED_OUTPUT")
    import shutil
    with tempfile.TemporaryDirectory() as d:
        d=Path(d);decode(src,d/"source",FRAMES,True);decode(master,d/"master",FRAMES);decode(oldvideo,d/"old",FRAMES)
        rf=sorted(raw.glob("*.png"))
        if len(rf)!=FRAMES:raise ValueError("RAW_FRAME_COUNT")
        changes=[];strips=[]
        from PIL import ImageChops,ImageStat,ImageDraw
        for i,(p,q,o,rp) in enumerate(zip(sorted((d/"source").glob("*.png")),sorted((d/"master").glob("*.png")),sorted((d/"old").glob("*.png")),rf,strict=True)):
            with Image.open(p) as source,Image.open(q) as candidate,Image.open(o) as before,Image.open(rp) as generated:
                h=FINAL[0]*source.height//source.width;y=(FINAL[1]-h)//2;rect=(0,y,FINAL[0],h)
                original=source.convert("RGB").resize((FINAL[0],h),Image.Resampling.LANCZOS)
                actual=candidate.convert("RGB");g=generated.convert("RGB");prev=before.convert("RGB")
                known,core=seam_geometry(FINAL,rect,MARGIN,FEATHER)
                if list(core)!=s["protected_core"] or list(known)!=s["known_rect"]:raise ValueError("CORE_RECT_MISMATCH")
                if actual.crop(core).tobytes()!=original.crop((0,core[1]-y,FINAL[0],core[3]-y)).tobytes():raise ValueError("CORE_PIXEL_MISMATCH")
                for edge in (y,y+h):
                    box=(0,edge-16,FINAL[0],edge+16)
                    if actual.crop(box).tobytes()!=g.crop(box).tobytes():raise ValueError("OLD_SEAM_NOT_REGENERATED")
                    changes.append(sum(ImageStat.Stat(ImageChops.difference(actual.crop(box),prev.crop(box))).mean)/3)
                if i in (0,FRAMES//2,FRAMES-1):
                    strip=Image.new("RGB",(3*FINAL[0],FINAL[1]+30),"#222222")
                    for j,(im,label) in enumerate(((prev,"ANTES"),(actual,"REGENERADO"),(g,"WAN RAW"))):
                        strip.paste(im,(j*FINAL[0],30));ImageDraw.Draw(strip).text((j*FINAL[0]+8,8),label,fill="white")
                    strips.append(strip)
        if min(changes)<=0:raise ValueError("OLD_SEAM_UNCHANGED")
        sheet=Image.new("RGB",(strips[0].width,strips[0].height*len(strips)))
        for i,im in enumerate(strips):sheet.paste(im,(0,i*im.height))
        sheet.save(out/"comparison.jpg",quality=90)
    shutil.copyfile(master,out/"artistic-master.mp4")
    ff("-i",master,"-c:v","libx264","-crf",18,"-pix_fmt","yuv420p","-movflags","+faststart",out/"preview-regenerated.mp4")
    ff("-i",oldvideo,"-i",master,"-filter_complex","[0:v][1:v]hstack=inputs=2","-an","-c:v","libx264","-crf",18,"-pix_fmt","yuv420p",out/"comparison.mp4")
    receipt=dict(s,status="REGENERATED_OUTPUT_VERIFIED_PENDING_HUMAN_ART_REVIEW",previous_sha256=old["output_sha256"],min_old_seam_change=min(changes),mean_old_seam_change=sum(changes)/len(changes))
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2));print("E412_REGEN_RESULT",json.dumps(receipt),flush=True)

def run(root,prior,out):
    root=Path(root);submit(root,prior)
    kernel=owner()+"/"+SLUG;deadline=time.monotonic()+900
    while True:
        m=re.search(r"KernelWorkerStatus\.([A-Z_]+)",cli("kernels","status",kernel))
        if not m:raise RuntimeError("UNKNOWN_STATUS")
        state=m.group(1);print("KAGGLE_SEAM_STATUS",state,flush=True)
        if state not in ("QUEUED","RUNNING") or time.monotonic()>=deadline:break
        time.sleep(30)
    print("KAGGLE_GPU_REMAINING_HOURS",remaining_hours(cli("quota","-v")),flush=True)
    if state not in ("COMPLETE","ERROR","CANCELLED"):raise RuntimeError("KERNEL_PENDING_COLLECT_ONLY")
    raw=root/"output";cli("kernels","output",kernel,"-p",str(raw))
    if state!="COMPLETE":
        for p in raw.rglob("summary.json"):
            print("KAGGLE_SEAM_ERROR_CLASS",str(json.loads(p.read_text()).get("reason","unknown")).split(":")[0])
        raise RuntimeError("KERNEL_"+state)
    verify_and_preview(raw,prior,out)

if __name__=="__main__":run(*sys.argv[1:])
