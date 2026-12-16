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
            shutil.copyfile(outputs[0],out/"after.mp4");after=inspect_video(out/"after.mp4")
            if after["fps"]!=baseline["fps"]*2 or (after["w"],after["h"])!=(baseline["w"],baseline["h"]) or abs(after["duration_s"]-baseline["duration_s"])>1/baseline["fps"]+.01:raise ValueError("FILM_TIMELINE")
            row={"status":"PENDING_VISUAL_REVIEW","before":baseline,"after":after,"source_sha256":digest(inp),"result_sha256":digest(out/"after.mp4"),"workflow_revision":REVISION,"model_revision":info.sha,"inference_s":elapsed,"synthetic_intermediate_frames":True,"coverage_credit":False,"publish":False}
            (out/"report.json").write_text(json.dumps(row,indent=2));print("E412_FREEFIELD",json.dumps(row),flush=True)
        finally:
            proc.terminate()
            try:proc.wait(timeout=10)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
if __name__=="__main__":
    import sys
    run(*sys.argv[1:])
