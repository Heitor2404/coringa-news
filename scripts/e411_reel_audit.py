"""Audit an already-rendered E411 reel using exact private archive bytes.
No origin requests, render, voice, model, rights clearance or public artifacts.
Pixel metrics flag possible visual problems; they do not prove pertinence.
"""
import hashlib,json,re,stat,subprocess,zipfile
from pathlib import Path
from collections import Counter
from scripts.e411_source_checkpoint import sha,read

TAG=re.compile(r"review-e411-resume-[a-z0-9-]+-[1-9][0-9]*-[1-9][0-9]*\Z")
HEX=re.compile(r"[a-f0-9]{64}\Z")
FIXED={"e411-reel/"+x for x in ("reel-private.mp4","result.json","bindings.json","props.json")}|{"e411-review-ready/"+x for x in ("sample-index.json","review-ready.json")}
SAMPLE=re.compile(r"e411-review-ready/samples/[0-9]{3}-[0-9]{2}-[0-9]+\.png\Z")

def unpack(archive,root):
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(archive) as z:
        seen=set();total=0
        if len(z.infolist())>1000:raise ValueError("E411-AUDIT-ENTRY-LIMIT")
        for i in z.infolist():
            n=i.filename
            if n in seen or stat.S_ISLNK(i.external_attr>>16) or i.flag_bits&1 or "\\" in n or n.startswith("/") or any(x in ("..",".") for x in n.split("/")) or any(ord(c)<32 for c in n):
                raise ValueError("E411-AUDIT-UNSAFE-ZIP")
            seen.add(n)
            if n not in FIXED and not SAMPLE.fullmatch(n):continue
            limit=1_500_000_000 if n.endswith(".mp4") else 40_000_000
            total+=i.file_size
            if not 0<i.file_size<=limit or total>2_000_000_000:raise ValueError("E411-AUDIT-EXTRACT-LIMIT")
            p=root/n;p.parent.mkdir(parents=True,exist_ok=True)
            import shutil
            with z.open(i) as src,p.open("xb") as out:shutil.copyfileobj(src,out,length=1024*1024)
        if not FIXED<=seen:raise ValueError("E411-AUDIT-MISSING-DOCUMENTS")
    return root

def recover(tag,root):
    from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,C
    from scripts.retomar_lancamento_e406 import localizar_por_tag
    if not TAG.fullmatch(tag):raise ValueError("E411-AUDIT-TAG")
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    client=LeituraExata()
    meta=client.get("/repos/"+C.REPO)
    if meta.get("private") is not True or meta.get("id")!=1454059520:raise ValueError("E411-AUDIT-VAULT")
    rel=localizar_por_tag(client,tag,paginas=10)
    t=TransporteHistorico(client,rel,tag)
    name="e411-resume-private.zip"
    if name not in t.assets or not 0<t.assets[name]["size"]<=2_000_000_000:raise ValueError("E411-AUDIT-ARCHIVE")
    p=root/name;t.baixar(name,p)
    if "sha256:"+sha(p)!=t.assets[name]["digest"]:raise ValueError("E411-AUDIT-ARCHIVE-SHA")
    return unpack(p,root/"restored")

def timeline(result,bindings,props):
    if (result.get("status")!="SILENT_PRIVATE_REEL_TECHNICAL" or result.get("publish") is not False or result.get("coverage_credit") is not False or result.get("voice") is not False or bindings.get("publish") is not False or bindings.get("coverage_credit") is not False or props.get("private_review_only") is not True):
        raise ValueError("E411-AUDIT-SCOPE")
    if type(result["frames"]) is not int or not 1800<=result["frames"]<=18000 or abs(result["frames"]/30-result["duration_s"])>.001:
        raise ValueError("E411-AUDIT-DURATION")
    rows=bindings["bindings"];shots=props["shots"]
    if not 0<len(rows)==len(shots)==result["shots"]<=300:raise ValueError("E411-AUDIT-COUNT")
    cursor=0;ids=set()
    for row,s in zip(rows,shots):
        a,b=row["frames"]
        if (type(a) is not int or type(b) is not int or a!=cursor or b<=a or row["shot"]!=s["id"] or s["id"] in ids or
            abs(s["start"]*30-a)>.001 or abs(s["end"]*30-b)>.001 or not HEX.fullmatch(row["source_sha256"]) or row.get("coverage_credit") is not False):
            raise ValueError("E411-AUDIT-TIMELINE")
        ids.add(s["id"]);cursor=b
    if cursor!=result["frames"]:raise ValueError("E411-AUDIT-END")
    return rows

def sample_frames(a,b):
    return [min(b-1,a+int((b-a)*x)) for x in (.12,.5,.86)]

def metrics(im):
    import numpy as np
    x=np.asarray(im.convert("RGB"),dtype=np.int16)
    dark=np.max(x,axis=2)<=18
    # A screen-pixel proxy only, not a measurement of the actual media mask.
    middle=dark[int(len(x)*.2):int(len(x)*.8)]
    return {"dark_fraction":round(float(dark.mean()),4),"middle_dark_fraction":round(float(middle.mean()),4)}

def binding_key(row):
    return (tuple(row["frames"]),row["unit"],row["source_sha256"])

def sources(root,index,rows):
    if index.get("publish") is not False or index.get("coverage_credit") is not False:raise ValueError("E411-AUDIT-INDEX-SCOPE")
    found={}
    for r in index["rows"]:
        key=binding_key(r)
        if key in found:raise ValueError("E411-AUDIT-SAMPLE-DUPLICATE")
        samples=[]
        for s in r["samples"]:
            name=s["file"];rel="e411-review-ready/samples/"+name
            if not SAMPLE.fullmatch(rel):raise ValueError("E411-AUDIT-SAMPLE-PATH")
            p=root/rel
            if sha(p)!=s["sha256"]:raise ValueError("E411-AUDIT-SAMPLE-SHA")
            samples.append(p)
        if not samples:raise ValueError("E411-AUDIT-SAMPLE-EMPTY")
        found[key]=samples
    valid={binding_key(r) for r in rows}
    if set(found)-valid:raise ValueError("E411-AUDIT-UNBOUND-SAMPLES")
    return found

def audit(root,out):
    from PIL import Image,ImageDraw,ImageOps
    from scripts.e411_private_reel import video_stream
    from fractions import Fraction
    import numpy as np
    root=Path(root);out=Path(out);out.mkdir(parents=True,exist_ok=True)
    reel=root/"e411-reel";video=reel/"reel-private.mp4"
    result=read(reel/"result.json");rows=timeline(result,read(reel/"bindings.json"),read(reel/"props.json"))
    if sha(video)!=result["sha256"]:raise ValueError("E411-AUDIT-VIDEO-SHA")
    stream,probe=video_stream(video,count=True)
    if (stream["width"],stream["height"],Fraction(stream["avg_frame_rate"]),int(stream["nb_read_frames"]))!=(1080,1920,Fraction(30),result["frames"]) or any(s["codec_type"]=="audio" for s in probe["streams"]):
        raise ValueError("E411-AUDIT-VIDEO-STREAM")
    q=read(root/"e411-review-ready/review-ready.json");index=read(root/"e411-review-ready/sample-index.json")
    if q.get("publish") is not False or q.get("coverage_credit") is not False:raise ValueError("E411-AUDIT-DOSSIER-SCOPE")
    refs=sources(root,index,rows)
    frames=sorted({n for r in rows for n in sample_frames(*r["frames"])})
    folder=out/"frames";folder.mkdir(exist_ok=False)
    expr="+".join("eq(n\\,"+str(n)+")" for n in frames)
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(video),"-vf","select="+expr+",scale=270:480","-fps_mode","vfr",str(folder/"%04d.png")],check=True,timeout=300)
    files=sorted(folder.glob("*.png"))
    if len(files)!=len(frames):raise ValueError("E411-AUDIT-SAMPLE-COUNT")
    mapping=dict(zip(frames,files));reports=[];prior=None
    # Each page compares actual output start/middle/end against the source.
    for offset in range(0,len(rows),4):
        page=Image.new("RGB",(1180,4*550),(25,29,35));d=ImageDraw.Draw(page)
        for i,r in enumerate(rows[offset:offset+4]):
            y=i*550;a,b=r["frames"];ns=sample_frames(a,b)
            ims=[Image.open(mapping[n]).convert("RGB") for n in ns]
            src=refs.get(binding_key(r),[])
            ms=[metrics(im) for im in ims]
            same=float(np.mean(np.abs(np.asarray(ims[0],dtype=np.int16)-np.asarray(ims[-1],dtype=np.int16))))
            flags=[]
            if max(x["middle_dark_fraction"] for x in ms)>.5:flags.append("DARK_SCREEN_PROXY")
            if same<1.0:flags.append("LOW_PIXEL_CHANGE")
            if not src:flags.append("SOURCE_SAMPLE_MISSING")
            if prior==r["source_sha256"]:flags.append("ADJACENT_SAME_SOURCE")
            prior=r["source_sha256"]
            d.text((10,y+8),f'{offset+i+1:02} | {r["unit"]} | {a/30:.2f}-{b/30:.2f}s | '+", ".join(flags),fill="white")
            for j,im in enumerate(ims):page.paste(im,(10+j*290,y+34))
            if src:
                with Image.open(src[len(src)//2]) as raw:thumb=ImageOps.contain(raw.convert("RGB"),(270,480))
                page.paste(thumb,(880+(270-thumb.width)//2,y+34+(480-thumb.height)//2))
            else:d.text((890,y+180),"SOURCE SAMPLE MISSING",fill="white")
            d.text((880,y+516),"SOURCE / not approval",fill="white")
            reports.append({"shot":r["shot"],"unit":r["unit"],"frames":[a,b],"source_sha256":r["source_sha256"],"speech":r["speech"],"pixel_metrics":ms,"mean_change":round(same,3),"flags":flags,"source_bound":bool(src)})
        page.save(out/f"contact-{offset//4+1:02}.jpg",quality=90)
    blocked=q["blocked"];missing=[r["unit"] for r in reports if not r["source_bound"]]
    summary={"schema":"coringa.e411.reel_pixel_diagnostic.v1","publish":False,"coverage_credit":False,"video_sha256":result["sha256"],"duration_s":result["duration_s"],"shots":len(rows),"render_samples":len(frames),"source_bound_shots":len(rows)-len(missing),"source_missing_units":missing,"dossier_blockers":blocked,"dossier_errors":index["errors"],"flags":dict(Counter(f for r in reports for f in r["flags"])),"semantic_review":"PENDING","rights":"PENDING","telegram":"NOT_SENT","rows":reports}
    (out/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    print("E411 PIXEL DIAGNOSTIC",json.dumps({k:v for k,v in summary.items() if k!="rows"},ensure_ascii=False),flush=True)
    return summary

if __name__=="__main__":
    import sys
    root=Path(sys.argv[2]);audit(recover(sys.argv[1],root),root/"audit")
