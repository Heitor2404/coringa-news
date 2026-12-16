"""One bounded private GPU voice benchmark using the exact approved synthetic reference.
No paid inference, no secrets embedded, no automatic duplicate submission."""
import base64,gzip,hashlib,inspect,json,os,re,sys,time,wave
from pathlib import Path
from urllib.request import Request,urlopen
from scripts.submit_kaggle_vace_smoke import cli,owner,remaining_hours
from scripts.prepare_kaggle_vace import prepare
from scripts.visual_recovery_executor import digest
from scripts import e412_voxcpm_cpu as V
from src import voz_voxcpm_e412 as S
from scripts.e412_reference_voice_probe import TEXT
SLUG="coringa-voxcpm2-reference-t4-01"

def other_gpu_active():
    # The Claude branch does not share our concurrency group. Check its latest
    # jobs explicitly before submission; never cancel or alter his work.
    token=os.environ.get("GH_TOKEN")
    repo=os.environ.get("GITHUB_REPOSITORY")
    if not token or repo!="Heitor2404/coringa-news":raise ValueError("GPU_COORDINATION_UNAVAILABLE")
    url=f"https://api.github.com/repos/{repo}/actions/runs?branch=claude-e412-gpu-gratuita-20261216&per_page=20"
    with urlopen(Request(url,headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json"}),timeout=20) as f:
        rows=json.load(f)["workflow_runs"]
    return any(x["status"]!="completed" and ("wan" in x["name"].lower() or "kaggle" in x["name"].lower()) for x in rows)

def notebook(reference):
    S.verify_reference(reference)
    encoded=base64.b64encode(gzip.compress(Path(reference).read_bytes(),mtime=0)).decode()
    # Assemble from the exact already tested loader and synthesis functions.
    constants="\n".join(k+"="+repr(getattr(S,k)) for k in ("REFERENCE_SHA","REFERENCE_RATE","MODEL_ID","REVISION","STYLE"))
    code="import hashlib,json,os,re,time,wave,base64,gzip\nfrom pathlib import Path\n"+constants+"\n"
    for fn in (V.model_inventory,V.load_model,S.verify_reference,S.split_script,S.synthesize):code+=inspect.getsource(fn)+"\n"
    code+="TEXT="+repr(TEXT)+"\n"
    code+="ENCODED="+repr(encoded)+"\n"
    code+=r'''
out=Path("/kaggle/working/coringa-voice-t4");out.mkdir(exist_ok=False)
row={"status":"STARTED","reference_sha256":REFERENCE_SHA,"production_authorized":False,"publish":False,"coverage_credit":False}
def save():(out/"summary.json").write_text(json.dumps(row,indent=2))
save()
try:
    import torch
    if not torch.cuda.is_available() or not callable(torch.jit.script):raise RuntimeError("CUDA_OR_TORCH_NOT_READY")
    os.environ["CORINGA_FREE_GPU_AUTHORIZED"]="1"
    p=torch.cuda.get_device_properties(0)
    if p.total_memory<12*1024**3:raise RuntimeError("INSUFFICIENT_GPU_MEMORY")
    row.update(gpu=p.name,vram_bytes=p.total_memory,torch=str(torch.__version__),cuda=str(torch.version.cuda))
    ref=out/"reference.wav";ref.write_bytes(gzip.decompress(base64.b64decode(ENCODED)));verify_reference(ref)
    t=time.monotonic();model=load_model(out/"inventory.json",device="cuda");torch.cuda.synchronize()
    row["load_s"]=time.monotonic()-t
    torch.cuda.reset_peak_memory_stats();t=time.monotonic()
    r=synthesize(TEXT,out/"voz.wav",ref,model=model,device="cuda")
    torch.cuda.synchronize()
    row.update(status="SYNTHESIS_COMPLETE_PENDING_ASR",inference_s=sum(x["inference_s"] for x in r["chunks"]),synthesis_wall_s=time.monotonic()-t,duration_s=r["duration_s"],audio_sha256=r["audio_sha256"],peak_gpu_allocated_bytes=torch.cuda.max_memory_allocated(),revision=REVISION,rtf=sum(x["inference_s"] for x in r["chunks"])/r["duration_s"])
    save()
except Exception as exc:
    row.update(status="FAILED",error_class=type(exc).__name__);save();raise
finally:
    (out/"reference.wav").unlink(missing_ok=True)
'''
    boot='''import sys,subprocess,time
if not (3,10)<=sys.version_info[:2]<(3,13):raise RuntimeError("VOXCPM_PYTHON_VERSION")
t=time.monotonic()
subprocess.run([sys.executable,"-m","pip","install","-q","torch==2.8.0","torchaudio==2.8.0","--index-url","https://download.pytorch.org/whl/cu126"],check=True,timeout=480)
subprocess.run([sys.executable,"-m","pip","install","-q","voxcpm==2.0.3","soundfile","torchcodec==0.6.0","transformers==4.56.2"],check=True,timeout=360)
print("VOXCPM_DEPENDENCY_SECONDS",time.monotonic()-t,flush=True)
'''
    return {"nbformat":4,"nbformat_minor":5,"metadata":{"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"}},"cells":[{"cell_type":"code","id":"deps","metadata":{},"execution_count":None,"outputs":[],"source":boot.splitlines(keepends=True)},{"cell_type":"code","id":"synth","metadata":{},"execution_count":None,"outputs":[],"source":code.splitlines(keepends=True)}]}

def run(reference,root,out):
    root,out=Path(root),Path(out);root.mkdir(parents=True,exist_ok=False)
    if other_gpu_active():
        print("VOXCPM_GPU_DEFERRED_CLAUDE_ACTIVE",flush=True);return
    quota=remaining_hours(cli("quota","-v"))
    if quota<2:raise RuntimeError("GPU_FREE_QUOTA_BELOW_RESERVE")
    username=owner()
    if SLUG in cli("kernels","list","--mine","--search",SLUG,"--csv"):raise RuntimeError("KERNEL_EXISTS_COLLECT_ONLY")
    p=root/"notebook.ipynb";p.write_text(json.dumps(notebook(reference)))
    folder=root/"submission";prepare(username,folder,p)
    meta=folder/"kernel-metadata.json";m=json.loads(meta.read_text());m.update(id=username+"/"+SLUG,title="Coringa voice reference T4");meta.write_text(json.dumps(m))
    # Second guard as close to the submit as possible.
    if other_gpu_active():
        print("VOXCPM_GPU_DEFERRED_CLAUDE_ACTIVE",flush=True);return
    pushed=cli("kernels","push","-p",str(folder),"--timeout","1800","--accelerator","NvidiaTeslaT4")
    if "error" in pushed.lower() or "https://www.kaggle.com/code/" not in pushed:raise RuntimeError("PUSH_UNCONFIRMED_DO_NOT_RETRY")
    print("VOXCPM_GPU_SUBMITTED_PRIVATE",flush=True)
    deadline=time.monotonic()+1100
    while True:
        match=re.search(r"KernelWorkerStatus\.([A-Z_]+)",cli("kernels","status",m["id"]))
        if not match:raise RuntimeError("KERNEL_STATUS_UNKNOWN")
        state=match.group(1);print("VOXCPM_GPU_STATUS",state,flush=True)
        if state not in ("RUNNING","QUEUED") or time.monotonic()>=deadline:break
        time.sleep(30)
    if state not in ("COMPLETE","ERROR","CANCELLED"):raise RuntimeError("KERNEL_PENDING_COLLECT_ONLY")
    raw=root/"result";cli("kernels","output",m["id"],"-p",str(raw))
    matches=list(raw.rglob("summary.json"))
    if len(matches)!=1:raise RuntimeError("GPU_SUMMARY_MISSING")
    s=json.loads(matches[0].read_text());out.mkdir(parents=True,exist_ok=False)
    (out/"summary.json").write_text(json.dumps(s,indent=2))
    if state!="COMPLETE" or s.get("status")!="SYNTHESIS_COMPLETE_PENDING_ASR":raise RuntimeError("VOXCPM_GPU_"+str(s.get("error_class",state)))
    import shutil
    base=matches[0].parent;wav=base/"voz.wav";receipt=json.loads((base/"voz.json").read_text())
    if s.get("reference_sha256")!=S.REFERENCE_SHA or s.get("revision")!=S.REVISION or s.get("audio_sha256")!=digest(wav) or receipt["audio_sha256"]!=digest(wav) or receipt["text"]!=TEXT or receipt["device"]!="cuda" or receipt["reference_conditioning"] is not True:raise RuntimeError("GPU_RECEIPT_BINDING")
    with wave.open(str(wav),"rb") as f:
        if f.getnchannels()!=1 or f.getframerate()!=48000 or not 12<=f.getnframes()/48000<=60:raise ValueError("GPU_AUDIO_INVALID")
    for name in ("voz.wav","voz.json","inventory.json"):shutil.copyfile(base/name,out/name)
    s["quota_before_h"]=quota;s["quota_after_h"]=remaining_hours(cli("quota","-v"));(out/"summary.json").write_text(json.dumps(s,indent=2));print("E412_GPU_VOICE",json.dumps(s),flush=True)
if __name__=="__main__":run(*sys.argv[1:])
