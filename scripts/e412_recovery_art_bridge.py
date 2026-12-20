"""Bind a vertical recovery candidate to an already preflighted private shot.
No evidence promotion, no new canonical asset, no generator attestation.
"""
import math,re,shutil,tempfile
from pathlib import Path
from scripts.visual_recovery_mp4 import decode,probe,FINAL,FPS
from scripts.visual_recovery_executor import digest
from scripts.visual_recovery_contract import protected_canvas

def attach(props,shot_id,candidate,public_root,expected_sha,*,profile='strict',margin=80,feather=24):
    if profile not in ('strict','wan-regenerated'):raise ValueError('E412-RECOVERY-PROFILE')
    if profile=='wan-regenerated' and (margin,feather)!=(80,24):raise ValueError('E412-RECOVERY-PROFILE-GEOMETRY')
    if props.get("preview") is not True or props.get("private_review_only") is not True or props.get("documentary_media_preview") is not True:
        raise ValueError("E412-RECOVERY-PRIVATE-ONLY")
    matches=[s for s in props["shots"] if s["id"]==shot_id]
    if len(matches)!=1:raise ValueError("E412-RECOVERY-SHOT")
    shot=matches[0]
    if shot["type"]!="video" or shot.get("documentary_recovery_preview"):
        raise ValueError("E412-RECOVERY-VIDEO-ONLY")
    if shot.get("documentary_comparison_panel") or shot.get("documentary_observed_focus") or shot.get("documentary_reported_fact"):
        raise ValueError("E412-RECOVERY-COMPLEX-SHOT")
    if profile=="wan-regenerated" and (shot.get("evidence")!="representative" or shot.get("documentary_integral_required")):
        raise ValueError("E412-RECOVERY-ILLUSTRATION-ONLY")
    asset=shot.get("asset","")
    m=re.fullmatch(r"film_editorial/([0-9a-f]{64})\.(mp4|webm)",asset)
    if not m:raise ValueError("E412-RECOVERY-SOURCE-ASSET")
    public=Path(public_root).resolve();source=(public/asset).resolve()
    if not source.is_relative_to(public) or digest(source)!=m[1]:raise ValueError("E412-RECOVERY-SOURCE-HASH")
    candidate=Path(candidate).resolve()
    if not re.fullmatch("[0-9a-f]{64}",expected_sha) or digest(candidate)!=expected_sha:
        raise ValueError("E412-RECOVERY-CANDIDATE-HASH")
    from src.v4.formatos.art_rejection_e446 import is_rejected
    if is_rejected(expected_sha):raise ValueError("E446_WAN_OWNER_REJECTED")
    if profile=="wan-regenerated":raise ValueError("E446_WAN_CANONICAL_MASTER_REQUIRED")
    w,h,fps,count=probe(candidate)
    start=float(shot.get("source_in_seconds",0));span=float(shot["end"]-shot["start"])
    if (w,h,fps)!=(*FINAL,FPS) or not 5<=count<=81 or count%4!=1 or not 0<span<=count/FPS or count/FPS-span>=4/FPS+1e-6:
        raise ValueError("E412-RECOVERY-TIME-ASPECT")
    from PIL import Image
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);decode(source,root/"source",count,True,start);decode(candidate,root/"candidate",count)
        for a,b in zip(sorted((root/"source").glob("*.png")),sorted((root/"candidate").glob("*.png"))):
            with Image.open(a) as original,Image.open(b) as recovered:
                x,y,rw,rh=protected_canvas(*original.size,*FINAL)
                expected=original.convert("RGB").resize((rw,rh),Image.Resampling.LANCZOS)
                box=(x,y,x+rw,y+rh)
                if profile=="wan-regenerated":
                    from scripts.visual_recovery_regenerate import seam_geometry
                    _,box=seam_geometry(FINAL,(x,y,rw,rh),margin,feather)
                    expected=expected.crop((box[0]-x,box[1]-y,box[2]-x,box[3]-y))
                actual=recovered.convert("RGB").crop(box)
                if actual.tobytes()!=expected.tobytes():raise ValueError("E412-RECOVERY-PROTECTED-PIXELS")
    dest=public/"film_editorial"/(expected_sha+".mp4")
    if dest.exists():
        if digest(dest)!=expected_sha:raise ValueError("E412-RECOVERY-STAGE-HASH")
    else:
        with dest.open("xb") as dst,candidate.open("rb") as src:shutil.copyfileobj(src,dst)
    shot["documentary_recovery_preview"]={"asset":"film_editorial/"+dest.name,"sha256":expected_sha,"source_sha256":m[1],
        "source_in_seconds":start,"duration_s":count/FPS,"protected_pixels":profile=="strict","profile":profile,"coverage_credit":False,"publish":False}
    return {"shot":shot_id,**shot["documentary_recovery_preview"],"review":"PENDING","generator_attested":False}

