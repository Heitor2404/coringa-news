"""E411 targeted real-source A/B, no origin access or approval.
The full silent reel is retained. Re-render at most four distinct non-opening
integral shots, without a new ROI or fake motion. Use source motion diagnostics
to separate static photos, static source video and possible render problems.
"""
import copy,json,subprocess
from collections import Counter
from pathlib import Path
from fractions import Fraction
from scripts.e411_source_checkpoint import read,sha
from scripts.e411_reel_audit import recover as recover_reel,timeline,sources,binding_key,sample_frames,metrics
from scripts.e411_restore import recover as recover_originals
from scripts.e411_private_reel import prepare,video_stream

def stage(dims,opening):
    w,h=dims
    if w<h or min(w,h)<=0:raise ValueError("E411-AB-DIMS")
    top=450 if opening else 180
    s=min(1080/w,(1480-top)/h);w*=s;h*=s
    c=max(top+h/2,min(960,1480-h/2))
    return [(1080-w)/2,c-h/2,(1080+w)/2,c+h/2]

def classify(shot,source_ims,render_ims,need):
    import numpy as np
    from PIL import Image
    def delta(ims):
        if len(ims)<2:return None
        arr=[np.asarray(im.convert("RGB").resize((160,160),Image.Resampling.BILINEAR),dtype=np.int16) for im in ims]
        return round(float(max(np.mean(np.abs(a-b)) for a,b in zip(arr,arr[1:]))),3)
    src=delta(source_ims);out=delta(render_ims)
    if not source_ims:return "REVIEW_BLOCKED",src,out
    if shot["type"]=="photo":
        return ("FILMED_ACTION_REQUIRED" if need.get("evidencia_visual")=="movimento" else "STILL_NEEDS_REVIEWED_DETAIL_OR_SEQUENCE"),src,out
    if src is not None and src<1:return "SOURCE_LOW_MOTION_CHECK_ACTION",src,out
    if out is not None and out<1:return "CHECK_RENDER_OR_WINDOW",src,out
    return "OBSERVED_PIXEL_CHANGE_NOT_SEMANTIC_APPROVAL",src,out

def sample_reel(video,frames,folder):
    from PIL import Image
    folder.mkdir(parents=True,exist_ok=False)
    frames=sorted(set(frames))
    expr="+".join("eq(n\\,"+str(n)+")" for n in frames)
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(video),"-vf","select="+expr+",scale=270:480","-fps_mode","vfr",str(folder/"%04d.png")],check=True,timeout=300)
    paths=sorted(folder.glob("*.png"))
    if len(paths)!=len(frames):raise ValueError("E411-AB-SAMPLE-COUNT")
    return {n:Image.open(p).convert("RGB") for n,p in zip(frames,paths)}

def quality(im,src,rect):
    from PIL import Image
    import numpy as np
    x,y,r,b=[round(v/4) for v in rect]
    actual=np.asarray(im.crop((x,y,r,b)).resize((120,120),Image.Resampling.BILINEAR),dtype=np.float32)
    ref=np.asarray(src.resize((120,120),Image.Resampling.BILINEAR),dtype=np.float32)
    a=actual.flatten();c=ref.flatten()
    corr=float(np.corrcoef(a,c)[0,1]) if a.std()>.01 and c.std()>.01 else None
    return {"mae":round(float(np.abs(a-c).mean()),3),"correlation":round(corr,5) if corr is not None else None}

def run(root,reel_tag,source_tag):
    from PIL import Image,ImageDraw
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    old=recover_reel(reel_tag,root/"old")
    reel=old/"e411-reel";result=read(reel/"result.json");oldprops=read(reel/"props.json")
    rows=timeline(result,read(reel/"bindings.json"),oldprops)
    if sha(reel/"reel-private.mp4")!=result["sha256"]:raise ValueError("E411-AB-OLD-SHA")
    idx=read(old/"e411-review-ready/sample-index.json");refs=sources(old,idx,rows)
    dossier=read(old/"e411-review-ready/review-ready.json")
    needs={(u["unit"],tuple(u["frames"])):q["need"] for q in dossier["requests"] for u in q["uses"]}
    frames=[n for r in rows for n in sample_frames(*r["frames"])]
    rendered=sample_reel(reel/"reel-private.mp4",frames,root/"old-frames")
    reports=[];options=[]
    for r,s in zip(rows,oldprops["shots"]):
        si=[Image.open(p).convert("RGB") for p in refs.get(binding_key(r),[])]
        ri=[rendered[n] for n in sample_frames(*r["frames"])]
        status,sd,rd=classify(s,si,ri,needs.get((r["unit"],tuple(r["frames"])),{}))
        w,h=s["source_dimensions"];opening=bool(s.get("documentary_opening_title"))
        report={"shot":r["shot"],"unit":r["unit"],"kind":s["type"],"status":status,"source_delta":sd,"render_delta":rd,"dimensions":[w,h]}
        if si and w>=h and not opening:
            box=stage([w,h],False);area=(box[2]-box[0])*(box[3]-box[1])/(1080*1920)
            report.update(proposed_area=round(area,4),old_middle_dark=metrics(ri[1])["middle_dark_fraction"])
            options.append((report["old_middle_dark"],r,s,report,si[len(si)//2],ri[1]))
        reports.append(report)
    out=root/"proof";out.mkdir()
    summary={"schema":"coringa.e411.reflow.ab.v1","publish":False,"coverage_credit":False,"old_sha256":result["sha256"],"source_tag":source_tag,"motion_counts":dict(Counter(r["status"] for r in reports)),"rows":reports,"comparisons":[],"semantic_review":"PENDING","rights":"PENDING"}
    def save():
        (out/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2))
        print("E411 REFLOW",json.dumps({k:v for k,v in summary.items() if k!="rows"},ensure_ascii=False),flush=True)
    save()
    if not options:raise ValueError("E411-AB-NO-ELIGIBLE-SOURCES")
    selected=[];seen=set()
    for entry in sorted(options,key=lambda x:-x[0]):
        if entry[1]["source_sha256"] in seen:continue
        seen.add(entry[1]["source_sha256"]);selected.append(entry)
        if len(selected)==4:break
    recovered=recover_originals(source_tag,root/"originals")
    prepared=root/"prepared"
    q=prepare(recovered,recovered/"selected",prepared,Path("motor4/remotion/public/film_editorial"),allow_target_shortfall=True)
    if q["status"]!="READY_FOR_SILENT_DIAGNOSTIC":raise ValueError("E411-AB-PREPARE "+str(q))
    props=read(prepared/"props.json")
    if props!=oldprops:raise ValueError("E411-AB-PROPS-DIVERGENCE")
    candidate=copy.deepcopy(props);candidate["shots"]=[];cursor=0;checks=[]
    for _,r,s,rep,source,before in selected:
        n=r["frames"][1]-r["frames"][0];shot=copy.deepcopy(s)
        shot.update(start=cursor/30,end=(cursor+n)/30,documentary_silent_integral_e411=True)
        candidate["shots"].append(shot)
        checks.append((r,shot,rep,source,before,cursor+n//2));cursor+=n
    candidate["duracao"]=cursor/30
    p=out/"candidate-props.json";p.write_text(json.dumps(candidate,ensure_ascii=False))
    video=out/"candidate-private.mp4"
    subprocess.run(["npx","--no-install","remotion","render","remotion/src/index.ts","FilmeEditorial",str(video.resolve()),"--props="+str(p.resolve()),"--frames=0-"+str(cursor-1),"--codec=h264","--crf=22","--concurrency=2","--public-dir=remotion/public","--log=error"],cwd="motor4",check=True,timeout=900)
    stream,probe=video_stream(video,count=True)
    if (stream["width"],stream["height"],Fraction(stream["avg_frame_rate"]),int(stream["nb_read_frames"]))!=(1080,1920,Fraction(30),cursor) or any(s["codec_type"]=="audio" for s in probe["streams"]):raise ValueError("E411-AB-OUTPUT")
    new=sample_reel(video,[x[-1] for x in checks],root/"new-frames")
    for r,s,rep,source,before,n in checks:
        after=new[n];box=stage(s["source_dimensions"],False)
        compare={"shot":r["shot"],"unit":r["unit"],"kind":s["type"],"proposed_area":rep["proposed_area"],"before_dark":metrics(before),"after_dark":metrics(after),"full_source_similarity":quality(after,source,box),"review":"PENDING"}
        summary["comparisons"].append(compare)
        page=Image.new("RGB",(850,540),(25,29,35));draw=ImageDraw.Draw(page)
        draw.text((10,10),r["shot"]+" / "+r["unit"]+" | ANTES / DEPOIS / FONTE",fill="white")
        page.paste(before,(10,40));page.paste(after,(290,40));source.thumbnail((270,480));page.paste(source,(570+(270-source.width)//2,40+(480-source.height)//2))
        page.save(out/(r["shot"]+".jpg"),quality=90)
    summary.update(candidate_sha256=sha(video),candidate_duration_s=cursor/30)
    save()

if __name__=="__main__":
    import sys
    run(Path(sys.argv[3]),sys.argv[1],sys.argv[2])
