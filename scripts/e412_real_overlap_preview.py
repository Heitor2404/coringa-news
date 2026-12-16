"""Compare real model raw frames against hard paste, rejected taper and new overlap.
No GPU. Preserve prior benchmark; generate a separate artistic candidate.
"""
import json,tempfile
from pathlib import Path
from PIL import Image
from scripts.verify_kaggle_vace_real import verify_real
from scripts.visual_recovery_mp4 import decode,encode,probe,FINAL,FPS,ff
from scripts.visual_recovery_contract import protected_canvas
from scripts.visual_recovery_seam import harmonize
from scripts.visual_recovery_overlap import blend_overlap,stripe_metric
from scripts.visual_recovery_executor import digest

def run(root,out):
    root,out=Path(root),Path(out)
    prior=verify_real(root)
    src=next(root.rglob("source.mp4"));old=next(root.rglob("protected.mp4"))
    raw=sorted((old.parent/"raw").glob("*.png"))
    count=prior["frames"]
    if len(raw)!=count:raise ValueError("OVERLAP_RAW_INVENTORY")
    out.mkdir(parents=True,exist_ok=False)
    metrics=[];selected=[]
    with tempfile.TemporaryDirectory() as d:
        d=Path(d);decode(src,d/"source",count,True);decode(old,d/"old",count)
        fixed=d/"fixed";fixed.mkdir()
        for i,(p,q,r) in enumerate(zip(sorted((d/"source").glob("*.png")),sorted((d/"old").glob("*.png")),raw,strict=True)):
            with Image.open(p) as source,Image.open(q) as frame,Image.open(r) as gen:
                base=frame.convert("RGB");rect=protected_canvas(*source.size,*FINAL)
                x,y,w,h=rect
                original=source.convert("RGB").resize((w,h),Image.Resampling.LANCZOS)
                generated=gen.convert("RGB")
                if generated.size!=FINAL:raise ValueError("OVERLAP_RAW_GEOMETRY")
                if generated.crop((0,0,FINAL[0],y)).tobytes()!=base.crop((0,0,FINAL[0],y)).tobytes() or generated.crop((0,y+h,FINAL[0],FINAL[1])).tobytes()!=base.crop((0,y+h,FINAL[0],FINAL[1])).tobytes():
                    raise ValueError("OVERLAP_RAW_NOT_BOUND_TO_PRIOR")
                rejected=harmonize(base,rect)
                new,core,band=blend_overlap(original,generated,rect)
                new.save(fixed/f"{i:05}.png")
                metrics.append({"frame":i,"hard":stripe_metric(base,rect),"rejected":stripe_metric(rejected,rect),"raw":stripe_metric(generated,rect),"overlap":stripe_metric(new,rect)})
                if i in (0,count//2,count-1):selected.append((base,rejected,new,generated))
        result=out/"overlap-master.mp4";encode(fixed,result,True)
        if probe(result)!=(*FINAL,FPS,count):raise ValueError("OVERLAP_TIMELINE")
        decode(result,d/"check",count)
        for p,q in zip(sorted(fixed.glob("*.png")),sorted((d/"check").glob("*.png")),strict=True):
            with Image.open(p) as a,Image.open(q) as b:
                if a.convert("RGB").tobytes()!=b.convert("RGB").tobytes():raise ValueError("OVERLAP_ENCODE_PIXELS")
        ff("-i",result,"-c:v","libx264","-crf",18,"-pix_fmt","yuv420p","-movflags","+faststart",out/"preview-new.mp4")
        ff("-i",old,"-i",result,"-filter_complex","[0:v][1:v]hstack=inputs=2[v]","-map","[v]","-c:v","libx264","-crf",18,"-pix_fmt","yuv420p","-movflags","+faststart",out/"comparison.mp4")
    from PIL import ImageDraw
    sheet=Image.new("RGB",(4*216,3*408+24),(20,20,20));draw=ImageDraw.Draw(sheet)
    for j,label in enumerate(("ORIGINAL HARD PASTE","REJECTED TAPER","NEW OVERLAP","RAW MODEL")):draw.text((j*216+5,5),label,fill="white")
    for i,row in enumerate(selected):
        for j,im in enumerate(row):sheet.paste(im.resize((216,384),Image.Resampling.LANCZOS),(j*216,24+i*408))
    sheet.save(out/"comparison.jpg",quality=92)
    (out/"stripe-metrics.json").write_text(json.dumps(metrics,indent=2))
    sums={k:{"mean_regional_p95":sum(v["p95"] for row in metrics for v in row[k])/sum(len(row[k]) for row in metrics),"max_regional_gradient":max(v["max"] for row in metrics for v in row[k])} for k in ("hard","rejected","raw","overlap")}
    receipt={"status":"NEW_OVERLAP_PENDING_ART_REVIEW","frames":count,"source_sha256":prior["source_sha256"],"prior_sha256":prior["output_sha256"],"candidate_sha256":digest(result),"overlap_px":band,"protected_core":core,"original_boundary_modified":True,"whole_original_pixel_exact":False,"metrics":sums,"gpu_reused":False,"publish":False,"coverage_credit":False,"production_authorized":False}
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2));print("E412_OVERLAP_RESULT",json.dumps(receipt),flush=True)

if __name__=="__main__":
    import sys
    run(*sys.argv[1:])
