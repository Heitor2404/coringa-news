"""Independently verify the downloaded synthetic smoke result on CPU."""
import json,math,tempfile
from pathlib import Path
from scripts.kaggle_vace_smoke import fixture,sha,MODEL,W,H,N,FPS
from scripts.visual_recovery_mp4 import probe,decode
from PIL import Image,ImageStat

EXPECTED_REVISION="ec4d2cb062b548996b179d493fdd05340de702a1"

def verify(root):
    root=Path(root)
    summaries=list(root.rglob("summary.json"))
    if len(summaries)!=1:raise ValueError("SMOKE_SUMMARY_MISSING_OR_AMBIGUOUS")
    summary=summaries[0];s=json.loads(summary.read_text())
    if (s.get("status")!="SMOKE_INFERENCE_COMPLETE_PENDING_ART_REVIEW"
        or s.get("model")!=MODEL or s.get("revision")!=EXPECTED_REVISION
        or s.get("synthetic_input") is not True or s.get("publish") is not False
        or s.get("coverage_credit") is not False or s.get("production_authorized") is not False
        or s.get("protected_pixels") is not True):raise ValueError("SMOKE_RECEIPT_INVALID")
    if (s.get("frames"),s.get("fps"),s.get("duration_s"))!=(N,FPS,N/FPS):raise ValueError("SMOKE_TIMELINE_INVALID")
    gpu=s.get("gpu") or {}
    if not gpu.get("name") or not isinstance(gpu.get("count"),int) or gpu["count"]<1 or gpu.get("vram_bytes",0)<12*1024**3:raise ValueError("SMOKE_GPU_INVALID")
    if not isinstance(s.get("inference_s"),(float,int)) or not math.isfinite(s["inference_s"]) or s["inference_s"]<=0:raise ValueError("SMOKE_INFERENCE_TIME_INVALID")
    output=summary.parent/"protected.mp4"
    if not output.is_file() or sha(output)!=s.get("output_sha256"):raise ValueError("SMOKE_OUTPUT_HASH_INVALID")
    if probe(output)!=(W,H,FPS,N):raise ValueError("SMOKE_OUTPUT_GEOMETRY_INVALID")
    _,_,originals=fixture()
    exterior_means=[]
    with tempfile.TemporaryDirectory() as d:
        decoded=Path(d)/"decoded";decode(output,decoded,N)
        for p,original in zip(sorted(decoded.glob("*.png")),originals,strict=True):
            with Image.open(p) as image:
                im=image.convert("RGB");y=(H-original.height)//2
                if im.crop((0,y,W,y+original.height)).tobytes()!=original.tobytes():raise ValueError("SMOKE_ORIGINAL_PIXELS_CHANGED")
                top=im.crop((0,0,W,y));bottom=im.crop((0,y+original.height,W,H))
                exterior_means.append([round(sum(ImageStat.Stat(v).mean)/3,2) for v in (top,bottom)])
    if max(max(x) for x in exterior_means)<3:raise ValueError("SMOKE_EXTERIOR_EMPTY")
    return {"status":"SYNTHETIC_MEDIA_VERIFIED_PENDING_ART_REVIEW","frames":N,"duration_s":N/FPS,"sha256":sha(output),
            "gpu":gpu["name"],"inference_s":s["inference_s"],"exterior_mean_luma_proxy":exterior_means,"protected_pixels":True,
            "publish":False,"coverage_credit":False,"production_authorized":False}

if __name__=="__main__":
    import sys
    print("KAGGLE_INDEPENDENT_VERIFICATION",json.dumps(verify(sys.argv[1])),flush=True)
