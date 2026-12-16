"""Reprocess the already verified real GPU benchmark on CPU; no model invocation."""
import json,tempfile
from pathlib import Path
from PIL import Image
from scripts.verify_kaggle_vace_real import verify_real
from scripts.visual_recovery_mp4 import decode,encode,probe,FINAL,FPS,ff
from scripts.visual_recovery_contract import protected_canvas
from scripts.visual_recovery_seam import harmonize,boundary_scores
from scripts.visual_recovery_executor import digest

def run(root,out):
    root,out=Path(root),Path(out)
    prior=verify_real(root)
    src=next(root.rglob("source.mp4"));old=next(root.rglob("protected.mp4"))
    count=prior["frames"];out.mkdir(parents=True,exist_ok=False)
    before=[];after=[]
    with tempfile.TemporaryDirectory() as d:
        d=Path(d);decode(src,d/"source",count,True);decode(old,d/"old",count)
        fixed=d/"fixed";fixed.mkdir()
        for i,(p,q) in enumerate(zip(sorted((d/"source").glob("*.png")),sorted((d/"old").glob("*.png")),strict=True)):
            with Image.open(p) as source,Image.open(q) as frame:
                im=frame.convert("RGB");rect=protected_canvas(*source.size,*FINAL)
                before.extend(boundary_scores(im,rect))
                new=harmonize(im,rect);after.extend(boundary_scores(new,rect))
                new.save(fixed/f"{i:05}.png")
        result=out/"protected-seam-fixed.mp4";encode(fixed,result,True)
        if probe(result)!=(*FINAL,FPS,count):raise ValueError("SEAM_TIMELINE")
        decode(result,d/"check",count)
        for p,q in zip(sorted(fixed.glob("*.png")),sorted((d/"check").glob("*.png")),strict=True):
            with Image.open(p) as a,Image.open(q) as b:
                if a.convert("RGB").tobytes()!=b.convert("RGB").tobytes():raise ValueError("SEAM_ENCODE_CHANGED_PIXELS")
        # Smaller review copy is not the pixel-exact master.
        ff("-i",result,"-c:v","libx264","-crf",18,"-pix_fmt","yuv420p","-movflags","+faststart",out/"preview-seam-fixed.mp4")
        ff("-i",old,"-c:v","libx264","-crf",18,"-pix_fmt","yuv420p","-movflags","+faststart",out/"preview-before.mp4")
    if not before or max(after)>1e-6:raise ValueError("SEAM_BOUNDARY_REMAINS")
    receipt={"status":"SEAM_CORRECTION_VERIFIED_PENDING_ART_REVIEW","frames":count,"source_sha256":prior["source_sha256"],
        "before_sha256":prior["output_sha256"],"after_sha256":digest(result),"mean_boundary_delta_before":sum(before)/len(before),
        "mean_boundary_delta_after":sum(after)/len(after),"max_boundary_delta_before":max(before),"max_boundary_delta_after":max(after),
        "protected_pixels":True,"gpu_reused":False,"publish":False,"coverage_credit":False,"production_authorized":False}
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2));print("E412_SEAM_RESULT",json.dumps(receipt),flush=True)

if __name__=="__main__":
    import sys
    run(*sys.argv[1:])
