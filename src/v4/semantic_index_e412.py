"""Reusable local semantic window index, no cloud inference or factual admission."""
import hashlib,json,math,subprocess
from pathlib import Path
from PIL import Image

def sha(p):
    with Path(p).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def extract_frame(source,t,dest):
    subprocess.run(["ffmpeg","-v","error","-ss",f"{t:.3f}","-i",str(source),"-frames:v","1","-vf","scale=640:-2","-threads","2",str(dest)],check=True,timeout=25)
    with Image.open(dest) as im:return im.convert("RGB")

def index_video(source,out,labels,ranker,*,interval=4,max_frames=90,expected_sha=None):
    from src.v4.visual_models_e412 import contrast_supported
    source,out=Path(source),Path(out);out.mkdir(parents=True,exist_ok=False)
    digest=sha(source)
    if expected_sha and digest!=expected_sha:raise ValueError("SOURCE_HASH")
    if not 2<=len(labels)<=20 or not 1<=interval<=30 or not 1<=max_frames<=120:raise ValueError("INDEX_BOUNDS")
    duration=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",str(source)],timeout=20))
    if not math.isfinite(duration) or duration<1:raise ValueError("INDEX_DURATION")
    ts=[i*interval for i in range(min(max_frames,math.ceil(duration/interval))) if i*interval<duration-.1]
    rows=[]
    for start in range(0,len(ts),8):
        times=ts[start:start+8]
        frames=[extract_frame(source,t,out/f"frame-{start+j:03d}.jpg") for j,t in enumerate(times)]
        scores=ranker.rank(frames,labels)
        for t,s in zip(times,scores,strict=True):
            if len(s)!=len(labels) or any(not math.isfinite(x) or not 0<=x<=1 for x in s):raise ValueError("INDEX_SCORE")
            rows.append({"t":t,"scores":s})
        (out/"index.json").write_text(json.dumps({"source_sha256":digest,"labels":labels,"duration_s":duration,"interval_s":interval,"model_revision":ranker.revision,"rows":rows,"coverage_credit":False,"publish":False},indent=2))
    return rows

def select_candidates(rows,labels,*,target_count,limit=4,min_separation=5):
    from src.v4.visual_models_e412 import contrast_supported
    result={}
    for i,label in enumerate(labels[:target_count]):
        candidates=[]
        for row in rows:
            s=row["scores"];neg=s[target_count:]
            if contrast_supported([s[i],*neg]):
                candidates.append({"t":row["t"],"score":s[i],"label":label})
        chosen=[]
        for c in sorted(candidates,key=lambda x:-x["score"]):
            if all(abs(c["t"]-x["t"])>=min_separation for x in chosen):chosen.append(c)
            if len(chosen)>=limit:break
        result[label]=chosen
    return result
