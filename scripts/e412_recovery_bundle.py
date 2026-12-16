"""Portable, bounded VACE exchange between local compositor and authorized GPU.
Exports only the selected conditioning/mask window, never source masters or credentials.
No network, inference, publication or automatic transfer in this module.
"""
import json,math,re,shutil
from pathlib import Path
from scripts.visual_recovery_mp4 import prepare,finalize,probe,FINAL,FPS
from scripts.visual_recovery_executor import digest

SCHEMA="coringa.vace.exchange.v1"
FILES=("conditioning.mp4","mask.mp4")

def canonical(row):
    return json.dumps(row,sort_keys=True,separators=(",",":"),ensure_ascii=False)

def export_window(source,work,bundle,*,shot_id,start_s,span_s,prompt,profile='strict'):
    if not isinstance(shot_id,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",shot_id):
        raise ValueError("EXCHANGE_SHOT_ID")
    if not isinstance(prompt,str) or not 1<=len(prompt.strip())<=600:raise ValueError("EXCHANGE_PROMPT")
    if not isinstance(span_s,(int,float)) or not math.isfinite(span_s) or not 0<span_s<=81/FPS:
        raise ValueError("EXCHANGE_DURATION")
    count=max(5,4*math.ceil((math.ceil(span_s*FPS)-1)/4)+1)
    if count/FPS-span_s>=4/FPS+1e-6:raise ValueError("EXCHANGE_SHORT_WINDOW")
    work,bundle=Path(work),Path(bundle)
    if work.exists() or bundle.exists():raise FileExistsError("EXCHANGE_DESTINATION_EXISTS")
    meta=prepare(source,work,count,start_s,profile=profile)
    row={"schema":SCHEMA,"shot":shot_id,"source_sha256":meta["source_sha256"],"source_in_seconds":start_s,
         "span_s":span_s,"profile":profile,"frames":count,"fps":FPS,"dimensions":list(FINAL),"prompt":prompt.strip(),
         "files":{name:digest(work/name) for name in FILES},"publish":False,"coverage_credit":False}
    bundle.mkdir(parents=True)
    for name in FILES:shutil.copyfile(work/name,bundle/name)
    (bundle/"request.json").write_text(canonical(row),encoding="utf8")
    (work/"request.json").write_text(canonical(row),encoding="utf8")
    return {"request_sha256":digest(bundle/"request.json"),"request":row,"transfer_authorized":False}

def validate_bundle(bundle,expected_sha):
    bundle=Path(bundle);p=bundle/"request.json"
    if not p.is_file() or digest(p)!=expected_sha:raise ValueError("EXCHANGE_REQUEST_HASH")
    row=json.loads(p.read_text(encoding="utf8"))
    if (row.get("schema")!=SCHEMA or row.get("publish") is not False or row.get("coverage_credit") is not False
        or row.get("profile","strict") not in ("strict","wan-regenerated") or row.get("dimensions")!=list(FINAL) or row.get("fps")!=FPS or type(row.get("frames")) is not int
        or not 5<=row["frames"]<=81 or row["frames"]%4!=1 or set(row.get("files",{}))!=set(FILES)):
        raise ValueError("EXCHANGE_REQUEST_CONTRACT")
    if {x.name for x in bundle.iterdir()}!={"request.json",*FILES}:raise ValueError("EXCHANGE_INVENTORY")
    for name in FILES:
        file=bundle/name
        if file.is_symlink() or digest(file)!=row["files"][name]:raise ValueError("EXCHANGE_MEDIA_HASH")
        if probe(file)!=(*FINAL,FPS,row["frames"]):raise ValueError("EXCHANGE_MEDIA_TIMELINE")
    return row

def import_result(source,work,bundle,result_dir,output,*,expected_request_sha):
    work,bundle,result_dir=Path(work),Path(bundle),Path(result_dir)
    row=validate_bundle(bundle,expected_request_sha)
    if digest(work/"request.json")!=expected_request_sha or digest(source)!=row["source_sha256"]:
        raise ValueError("EXCHANGE_SOURCE_BINDING")
    for name in FILES:
        if digest(work/name)!=row["files"][name]:raise ValueError("EXCHANGE_LOCAL_BINDING")
    receipt=json.loads((result_dir/"result.json").read_text(encoding="utf8"))
    generated=result_dir/"generated.mp4"
    if (receipt.get("request_sha256")!=expected_request_sha or receipt.get("status")!="GENERATED_PENDING_REVIEW"
        or receipt.get("publish") is not False or receipt.get("coverage_credit") is not False
        or not generated.is_file() or digest(generated)!=receipt.get("generated_sha256")):
        raise ValueError("EXCHANGE_RESULT_BINDING")
    qa=finalize(work,generated,output,row["frames"],profile=row.get("profile","strict"))
    return {"shot":row["shot"],"path":str(output),"sha256":qa["sha256"],"request_sha256":expected_request_sha,
            "profile":row.get("profile","strict"),"protected_pixels":row.get("profile","strict")=="strict","review":"PENDING","publish":False,"coverage_credit":False,"generator_attested":False}
