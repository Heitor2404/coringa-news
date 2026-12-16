"""Pinned Freefield FILM graph, private localhost ComfyUI, same-duration only."""
import json,subprocess,time,urllib.request,urllib.error
from pathlib import Path
from scripts.visual_recovery_executor import digest
REVISION="7a84ebdd864d4d9201624a0edff0ee75c985e71b"
MODEL_REPO="Comfy-Org/frame_interpolation"
MODEL_FILE="frame_interpolation/film_net_fp16.safetensors"
ROOT=Path(__file__).resolve().parents[1]/"vendor/freefield-smooth"

def graph_for(name):
    if Path(name).name!=name or not name.endswith(".mp4"):raise ValueError("FILM_SOURCE_NAME")
    g=json.loads((ROOT/"workflow.api.json").read_text())
    g["4"]["inputs"]["file"]=name
    g["16:9"]["inputs"]["value"]=2
    g["16:13"]["inputs"]["value"]=True
    g["7"]["inputs"]["filename_prefix"]="coringa-smooth"
    return g

def inspect_video(p):
    from fractions import Fraction
    row=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-count_frames","-show_entries","stream=width,height,avg_frame_rate,nb_read_frames:format=duration","-of","json",str(p)],timeout=30))
    s=row["streams"][0]
    return {"w":s["width"],"h":s["height"],"fps":float(Fraction(s["avg_frame_rate"])),"frames":int(s["nb_read_frames"]),"duration_s":float(row["format"]["duration"])}

def exact_duration(source,interpolated,dest,*,source_sha=None,interpolated_sha=None):
    """FILM yields 2N-1 frames. Preserve source duration by holding only the final
    frame for one output tick. Never stretch or speed up; never change the master."""
    source,interpolated,dest=map(Path,(source,interpolated,dest))
    if dest.exists():raise FileExistsError(dest)
    if source_sha and digest(source)!=source_sha:raise ValueError("FILM_SOURCE_HASH")
    if interpolated_sha and digest(interpolated)!=interpolated_sha:raise ValueError("FILM_INTERPOLATED_HASH")
    a,b=inspect_video(source),inspect_video(interpolated)
    if b["fps"]!=2*a["fps"] or (a["w"],a["h"])!=(b["w"],b["h"]) or b["frames"] not in (2*a["frames"]-1,2*a["frames"]):raise ValueError("FILM_TIMELINE_INPUT")
    if abs(a["duration_s"]-a["frames"]/a["fps"])>.002 or abs(b["duration_s"]-b["frames"]/b["fps"])>.002:raise ValueError("FILM_NOT_CONSTANT_FRAME_RATE")
    # This route is for silent derivative visual layers only, not masters with audio.
    for p in (source,interpolated):
        audio=subprocess.check_output(["ffprobe","-v","error","-select_streams","a","-show_entries","stream=index","-of","csv=p=0",str(p)],timeout=15)
        if audio.strip():raise ValueError("FILM_AUDIO_LAYER_NOT_ALLOWED")
    n=2*a["frames"];missing=n-b["frames"]
    from fractions import Fraction
    fps=Fraction(b["fps"]).limit_denominator(1001)
    vf=f"tpad=stop={missing}:stop_mode=clone,trim=end_frame={n},settb={fps.denominator}/{fps.numerator},setpts=N"
    dest.parent.mkdir(parents=True,exist_ok=True)
    tmp=dest.with_suffix(".partial.mp4")
    if tmp.exists():raise FileExistsError(tmp)
    try:
        subprocess.run(["ffmpeg","-v","error","-nostdin","-i",str(interpolated),"-vf",vf,"-an","-frames:v",str(n),"-r",f"{fps.numerator}/{fps.denominator}","-fps_mode","cfr","-c:v","libx264","-crf","17","-pix_fmt","yuv420p","-threads","2","-movflags","+faststart",str(tmp)],check=True,timeout=120)
        c=inspect_video(tmp)
        if c["frames"]!=n or c["fps"]!=b["fps"] or abs(c["duration_s"]-a["duration_s"])>.002:raise ValueError("FILM_EXACT_TIMELINE")
        tmp.replace(dest)
    finally:tmp.unlink(missing_ok=True)
    return {"source":a,"raw":b,"output":c,"final_hold_frames":missing,"source_sha256":digest(source),"raw_sha256":digest(interpolated),"sha256":digest(dest),"synthetic_intermediate_frames":True,"source_master_unchanged":True,"coverage_credit":False,"publish":False}

def request(path,body=None):
    data=json.dumps(body).encode() if body is not None else None
    req=urllib.request.Request("http://127.0.0.1:8188"+path,data=data,headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=10) as f:return json.load(f)

def run(comfy,out):
    from huggingface_hub import HfApi,hf_hub_download
    import shutil,sys
    comfy,out=Path(comfy).resolve(),Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    if not (comfy/"main.py").is_file():raise ValueError("COMFY_MISSING")
    info=HfApi().model_info(MODEL_REPO,token=False,files_metadata=True)
    m=next(s for s in info.siblings if s.rfilename==MODEL_FILE)
    if not m.lfs or not m.lfs.sha256:raise ValueError("FILM_WEIGHT_HASH_MISSING")
    weight=Path(hf_hub_download(MODEL_REPO,MODEL_FILE,revision=info.sha,token=False))
    if digest(weight)!=m.lfs.sha256:raise ValueError("FILM_WEIGHT_HASH")
    dest=comfy/"models"/MODEL_FILE;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(weight,dest)
    inp=comfy/"input"/"coringa-source.mp4";inp.parent.mkdir(exist_ok=True)
    source=Path("tests/midia/video_horizontal_navio.mp4").resolve()
    if not source.is_file():raise ValueError("FIXTURE_MISSING")
    subprocess.run(["ffmpeg","-v","error","-i",str(source),"-t","1","-vf","fps=8,scale=320:180","-an","-c:v","libx264","-threads","2",str(inp)],check=True,timeout=30)
    shutil.copyfile(inp,out/"before.mp4");baseline=inspect_video(inp)
    with (out/"comfy.log").open("wb") as log:
        proc=subprocess.Popen([sys.executable,"main.py","--cpu","--listen","127.0.0.1","--port","8188","--disable-auto-launch"],cwd=comfy,stdout=log,stderr=subprocess.STDOUT)
        try:
            for i in range(60):
                if proc.poll() is not None:raise RuntimeError("COMFY_EXIT")
                try:request("/system_stats");break
                except (OSError,urllib.error.URLError):time.sleep(2)
            else:raise RuntimeError("COMFY_START_TIMEOUT")
            graph=graph_for(inp.name);nodes=request("/object_info")
            if any(n["class_type"] not in nodes for n in graph.values()):raise ValueError("FILM_GRAPH_NODE_MISSING")
            t=time.monotonic();pid=request("/prompt",{"prompt":graph})["prompt_id"]
            for i in range(120):
                hist=request("/history/"+pid).get(pid)
                if hist:
                    if hist.get("status",{}).get("status_str")!="success":raise RuntimeError("FILM_WORKFLOW_FAILED")
                    break
                time.sleep(3)
            else:raise RuntimeError("FILM_TIMEOUT")
            elapsed=time.monotonic()-t
            outputs=list((comfy/"output").glob("coringa-smooth*.mp4"))
            if len(outputs)!=1:raise ValueError("FILM_OUTPUT")
            shutil.copyfile(outputs[0],out/"raw.mp4");timeline=exact_duration(inp,out/"raw.mp4",out/"after.mp4");after=timeline["output"]
            if after["fps"]!=baseline["fps"]*2 or (after["w"],after["h"])!=(baseline["w"],baseline["h"]) or abs(after["duration_s"]-baseline["duration_s"])>1/baseline["fps"]+.01:raise ValueError("FILM_TIMELINE")
            row={"status":"PENDING_VISUAL_REVIEW","before":baseline,"after":after,"source_sha256":digest(inp),"result_sha256":digest(out/"after.mp4"),"workflow_revision":REVISION,"model_revision":info.sha,"inference_s":elapsed,"timeline":timeline,"synthetic_intermediate_frames":True,"coverage_credit":False,"publish":False}
            (out/"report.json").write_text(json.dumps(row,indent=2));print("E412_FREEFIELD",json.dumps(row),flush=True)
        finally:
            proc.terminate()
            try:proc.wait(timeout=10)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
if __name__=="__main__":
    import sys
    run(*sys.argv[1:])
