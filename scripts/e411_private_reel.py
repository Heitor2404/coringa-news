"""Exact-source silent private review reel, not a documentary approval.

Only a complete media-only E411 timeline can enter this diagnostic renderer.
The original checkpoint must match the plan byte-for-byte. No ROI is claimed:
whole source frames are retained, and the canonical compositor is used in its
explicit technical-preview mode. No voice, rights clearance or coverage credit.
"""
import json
import math
import re
import shutil
import subprocess
from pathlib import Path
from fractions import Fraction
from scripts.e411_art_handoff import audit
from scripts.e411_source_checkpoint import verify,sha,read

CONTRACT="coringa.e411.private_reel.v1"

def command(args,**kw):
    return subprocess.run(args,check=True,timeout=900,**kw)

def video_stream(path, count=False):
    cmd=["ffprobe","-v","error"]
    if count:cmd+=["-count_frames"]
    cmd+=["-show_streams","-show_format","-of","json",str(path)]
    x=json.loads(subprocess.check_output(cmd,timeout=240 if count else 30))
    streams=[s for s in x["streams"] if s["codec_type"]=="video" and not s.get("disposition",{}).get("attached_pic")]
    if len(streams)!=1:raise ValueError("E411-REEL-VIDEO-STREAM")
    return streams[0],x

def target_shortfall_only(plan,result):
    """The 65s planning target is NOT the user's hard 60s minimum.
    Permit only a diagnostic reel of a fully materialized 60–65s plan whose
    sole original blocker is the target shortfall. Never promote its state.
    """
    if not isinstance(result,dict) or result.get("publicar") is not False or result.get("credito_cobertura_canonica") is not False:
        return False
    if result.get("caso")!=plan.get("caso") or result.get("estado")!="BLOQUEADO" or plan.get("estado")!="BLOQUEADO":
        return False
    if not 1800<=plan["quadros"]<1950 or result.get("brief_canonico",{}).get("valido") is not True:
        return False
    r=result.get("plano") or {}
    if (r.get("duracao_s")!=plan["duracao_s"] or r.get("cenas")!=len(plan["cenas"]) or
        r.get("planos")!=sum(len(c["planos"]) for c in plan["cenas"])):
        return False
    blockers=result.get("bloqueios")
    if not isinstance(blockers,list) or len(blockers)!=1 or blockers[0].get("causa")!="LIMITACAO_TEMPORAL":
        return False
    m=re.fullmatch(r"fala com imagem soma ([0-9]+(?:\.[0-9]+)?) s de 65(?:\.0)? s",str(blockers[0].get("motivo")))
    if not m:return False
    speech=float(m[1])
    if not 60<=speech<65:return False
    real,direct=r.get("real_s"),r.get("direto_s")
    if any(type(x) not in (int,float) or not math.isfinite(x) for x in (real,direct)):
        return False
    return (real>=.65*speech and direct>=.5*speech and
            bool(plan["cenas"][0]["planos"]) and plan["cenas"][0]["planos"][0]["tipo"]=="video")

def ready(plan,acq,manifest,*,result=None):
    a=audit(plan,acq)
    if manifest["missing"]:
        return "MISSING_ORIGINAL_BYTES"
    if plan.get("estado")!="PLANO_EXECUTAVEL" and not target_shortfall_only(plan,result):
        return "EDITORIAL_PLAN_BLOCKED"
    if a["frames"]<1800:
        return "BELOW_60_SECONDS"
    if any(r["type"] not in ("photo","video") for r in a["rows"]):
        return "NATIVE_COMPLEMENTS_PENDING"
    if any(r["action"]!="REVIEW_CANONICAL_PIXELS_AND_RIGHTS" for r in a["rows"]):
        return "MEDIA_WINDOW_RECOVERY_PENDING"
    return None

def stage_media(raw,record,kind,public,cache):
    from PIL import Image,ImageOps
    key=(record["file"],kind)
    if key in cache:return cache[key]
    if kind=="photo":
        # Normalize display orientation and format, while retaining original
        # independently in the SHA-addressed checkpoint.
        with Image.open(raw) as im:
            im=ImageOps.exif_transpose(im).convert("RGB")
            dims=list(im.size)
            tmp=public/(record["file"]+".preview.jpg")
            im.save(tmp,quality=94,subsampling=0)
        asset_sha=sha(tmp);path=public/(asset_sha+".jpg")
        if path.exists():tmp.unlink()
        else:tmp.replace(path)
        duration=None
    else:
        s,x=video_stream(raw)
        if any(int(z.get("rotation",0))%360 for z in s.get("side_data_list",[])):
            raise ValueError("E411-REEL-VIDEO-ROTATION-REVIEW")
        dims=[int(s["width"]),int(s["height"])]
        duration=float(s.get("duration") or x["format"]["duration"])
        ext=Path(record["original_name"]).suffix.lower()
        if ext not in (".mp4",".webm",".mov",".m4v",".ogv",".mkv"):
            raise ValueError("E411-REEL-VIDEO-CONTAINER "+ext)
        asset_sha=record["file"];path=public/(asset_sha+ext)
        if not path.exists():shutil.copyfile(raw,path)
    if min(dims)<1 or sha(path)!=asset_sha:
        raise ValueError("E411-REEL-DISPLAY-BYTES")
    value={"asset":"film_editorial/"+path.name,"display_sha256":asset_sha,"dimensions":dims,"duration":duration}
    cache[key]=value
    return value

def prepare(root,selected,out,public,*,allow_target_shortfall=False):
    plan,acq=read(root/"plano-compositor.json"),read(root/"aquisicao.json")
    manifest=verify(selected,root/"plano-compositor.json")
    source_result=read(root/"resultado.json") if allow_target_shortfall else None
    reason=ready(plan,acq,manifest,result=source_result)
    if reason:return {"status":"BLOCKED","reason":reason,"publish":False,"coverage_credit":False}
    public.mkdir(parents=True,exist_ok=True);out.mkdir(parents=True,exist_ok=True)
    cache={};shots=[];bindings=[]
    for c in plan["cenas"]:
        for p in c["planos"]:
            d=p["sha256"];kind=p["tipo"]
            record=manifest["originals"][d]
            m=stage_media(selected/d,record,kind,public,cache)
            t=p["inicio_na_fonte_s"] if kind=="video" else 0
            span=(p["ate_q"]-p["de_q"])/30
            if kind=="video" and (not math.isfinite(m["duration"]) or round(t*30)/30+span>m["duration"]+.015):
                raise ValueError("E411-REEL-SOURCE-END "+c["unidade"])
            ident="e411-"+str(len(shots)+1)
            shot={"id":ident,"start":p["de_q"]/30,"end":p["ate_q"]/30,"type":kind,
                  "asset":m["asset"],"source_dimensions":m["dimensions"],"source":str(p.get("pagina") or "Fonte em revisão"),
                  "source_display":str(p.get("fonte") or "Fonte em revisão")[:60],
                  "subject":plan["titulo"],"lead":"CENA "+str(c["ordem"]).zfill(2)+" · REVISÃO",
                  "headline":c["texto"],"evidence":"representative",
                  "documentary_art_direction":"E407_UNIFIED_PRIVATE","documentary_taiwan_typography_trial":True,
                  "documentary_cinema_style":True,"documentary_integral_required":True}
            if kind=="photo":shot["photo_framing"]="integral"
            else:shot.update(video_context_layout="quadro_integral",source_in_seconds=t)
            if not shots:shot["documentary_opening_title"]=plan["titulo"]
            shots.append(shot)
            bindings.append({"shot":ident,"unit":c["unidade"],"speech":c["texto"],"source_sha256":d,
                 "display_sha256":m["display_sha256"],"source_in_s":t,"frames":[p["de_q"],p["ate_q"]],
                 "review":"PENDING","coverage_credit":False})
    props={"duracao":plan["quadros"]/30,"shots":shots,"preview":True,"private_review_only":True,
           "documentary_media_preview":True,"documentary_contract_version":"coringa.aderencia.e405.v1"}
    (out/"props.json").write_text(json.dumps(props,ensure_ascii=False),encoding="utf8")
    (out/"bindings.json").write_text(json.dumps({"schema":CONTRACT,"plan_sha256":manifest["plan_sha256"],
        "publish":False,"coverage_credit":False,"bindings":bindings},ensure_ascii=False,indent=2),encoding="utf8")
    return {"status":"READY_FOR_SILENT_DIAGNOSTIC","frames":plan["quadros"],"shots":len(shots),
            "originals":len(manifest["originals"]),"publish":False,"coverage_credit":False,
            "original_plan_state":plan["estado"],"target_shortfall_diagnostic":plan["estado"]=="BLOQUEADO"}

def render(root,selected,out,public,*,allow_target_shortfall=False):
    out.mkdir(parents=True,exist_ok=True)
    q=prepare(root,selected,out,public,allow_target_shortfall=allow_target_shortfall)
    if q["status"]!="READY_FOR_SILENT_DIAGNOSTIC":return q
    clip=out/"reel-private.mp4"
    command(["npx","--no-install","remotion","render","remotion/src/index.ts","FilmeEditorial",str(clip.resolve()),
        "--props="+str((out/"props.json").resolve()),"--frames=0-"+str(q["frames"]-1),
        "--codec=h264","--crf=22","--concurrency=2","--public-dir=remotion/public","--log=error"],cwd="motor4")
    s,x=video_stream(clip,count=True)
    if ([s["width"],s["height"]]!=[1080,1920] or Fraction(s["avg_frame_rate"])!=30 or
            int(s["nb_read_frames"])!=q["frames"] or any(v["codec_type"]=="audio" for v in x["streams"])):
        raise ValueError("E411-REEL-OUTPUT-CONTRACT")
    # Reject corrupt output even if frame-count probing returned a number.
    command(["ffmpeg","-v","error","-xerror","-i",str(clip),"-map","0:v:0","-f","null","-"])
    # No padded frames or fake narration.
    q.update(status="SILENT_PRIVATE_REEL_TECHNICAL",duration_s=q["frames"]/30,
             sha256=sha(clip),semantic_review="PENDING",rights="PENDING",voice=False)
    return q

def main():
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument("root",type=Path);ap.add_argument("selected",type=Path);ap.add_argument("out",type=Path)
    ap.add_argument("--allow-target-shortfall",action="store_true",help="diagnostic-only; keep original editorial block")
    args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    try:q=render(args.root,args.selected,args.out,Path("motor4/remotion/public/film_editorial"),allow_target_shortfall=args.allow_target_shortfall)
    except (ValueError,RuntimeError,KeyError,TypeError,OSError,subprocess.SubprocessError) as e:
        q={"status":"BLOCKED","reason":str(e)[:400],"publish":False,"coverage_credit":False}
    (args.out/"result.json").write_text(json.dumps(q,ensure_ascii=False,indent=2))
    print("E411 PRIVATE REEL",json.dumps(q,ensure_ascii=False),flush=True)
    if q["status"]!="SILENT_PRIVATE_REEL_TECHNICAL":raise SystemExit(1)
if __name__=="__main__":main()
