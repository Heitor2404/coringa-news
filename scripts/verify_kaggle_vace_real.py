"""Check real benchmark against downloaded original independently of the GPU notebook."""
import json,math,tempfile
from pathlib import Path
from PIL import Image,ImageStat
from scripts.visual_recovery_mp4 import decode,probe,FPS,FINAL
from scripts.visual_recovery_contract import protected_canvas
from scripts.visual_recovery_executor import digest
from scripts.submit_kaggle_vace_real import SOURCE,FRAMES,MODEL_REVISION

def verify_real(root):
    root=Path(root);summaries=list(root.rglob("summary.json"));sources=list(root.rglob("source.mp4"))
    if len(summaries)!=1 or len(sources)!=1:raise ValueError("REAL_BENCHMARK_FILES_MISSING")
    s=json.loads(summaries[0].read_text());src=sources[0];out=summaries[0].parent/"protected.mp4"
    if (s.get("status")!="REAL_INFERENCE_COMPLETE_PENDING_ART_REVIEW" or s.get("revision")!=MODEL_REVISION
        or s.get("source_url")!=SOURCE or s.get("synthetic_input") is not False
        or s.get("public_benchmark_only") is not True or s.get("protected_pixels") is not True
        or any(s.get(k) is not False for k in ("publish","coverage_credit","production_authorized"))):
        raise ValueError("REAL_BENCHMARK_RECEIPT")
    if digest(src)!=s.get("source_sha256") or digest(out)!=s.get("output_sha256"):raise ValueError("REAL_BENCHMARK_HASH")
    if probe(out)!=(*FINAL,FPS,FRAMES):raise ValueError("REAL_BENCHMARK_GEOMETRY")
    if not isinstance(s.get("inference_s"),(float,int)) or not math.isfinite(s["inference_s"]) or s["inference_s"]<=0:raise ValueError("REAL_BENCHMARK_TIME")
    exterior=[]
    with tempfile.TemporaryDirectory() as d:
        a=Path(d)/"source";b=Path(d)/"output";decode(src,a,FRAMES,True);decode(out,b,FRAMES)
        for p,q in zip(sorted(a.glob("*.png")),sorted(b.glob("*.png")),strict=True):
            with Image.open(p) as im,Image.open(q) as result:
                x,y,w,h=protected_canvas(*im.size,*FINAL)
                expected=im.convert("RGB").resize((w,h),Image.Resampling.LANCZOS)
                actual=result.convert("RGB")
                if actual.crop((x,y,x+w,y+h)).tobytes()!=expected.tobytes():raise ValueError("REAL_BENCHMARK_PIXEL_MISMATCH")
                for box in ((0,0,FINAL[0],y),(0,y+h,FINAL[0],FINAL[1])):
                    crop=actual.crop(box);exterior.append(round(sum(ImageStat.Stat(crop).mean)/3,2))
    if not exterior or min(exterior)<3:raise ValueError("REAL_BENCHMARK_EXTERIOR_EMPTY")
    return {"status":"REAL_MEDIA_VERIFIED_PENDING_ART_REVIEW","frames":FRAMES,"duration_s":FRAMES/FPS,
            "inference_s":s["inference_s"],"source_sha256":digest(src),"output_sha256":digest(out),
            "min_exterior_mean":min(exterior),"max_exterior_mean":max(exterior),
            "protected_pixels":True,"publish":False,"coverage_credit":False,"production_authorized":False}

if __name__=="__main__":
    import sys
    print("KAGGLE_REAL_INDEPENDENT_VERIFICATION",json.dumps(verify_real(sys.argv[1])),flush=True)
