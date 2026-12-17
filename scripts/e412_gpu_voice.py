"""One bounded private GPU voice benchmark using the exact approved synthetic reference.
No paid inference, no secrets embedded, no automatic duplicate submission."""
import base64,csv,gzip,hashlib,inspect,io,json,os,re,sys,time,wave
from pathlib import Path
from urllib.request import Request,urlopen
from scripts.submit_kaggle_vace_smoke import cli,owner,remaining_hours
from scripts.prepare_kaggle_vace import prepare
from scripts.visual_recovery_executor import digest
from scripts import e412_voxcpm_cpu as V
from src import voz_voxcpm_e412 as S
from scripts.e412_reference_voice_probe import TEXT
SLUG="coringa-voxcpm2-reference-t4-01"

def gpu_workflow_active(rows,current):
    for x in rows:
        if str(x.get("id"))==str(current) or x.get("status")=="completed":continue
        label=" ".join(str(x.get(k) or "") for k in ("name","path")).lower()
        if re.search(r"\b(wan|vace|kaggle|gpu|voxcpm|ltx)\b|delta.operation|voice.delta",label):return True
    return False

def other_gpu_active():
    # All branches, not only the old Claude branch. Unknown/paginated overflow
    # fails closed rather than launching a duplicate GPU job.
    token=os.environ.get("GH_TOKEN")
    repo=os.environ.get("GITHUB_REPOSITORY")
    if not token or repo!="Heitor2404/coringa-news":raise ValueError("GPU_COORDINATION_UNAVAILABLE")
    current=os.environ.get("GITHUB_RUN_ID")
    for state in ("in_progress","queued","waiting","pending","requested"):
        url=f"https://api.github.com/repos/{repo}/actions/runs?status={state}&per_page=100"
        with urlopen(Request(url,headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json"}),timeout=20) as f:
            result=json.load(f)
        rows=result["workflow_runs"]
        if gpu_workflow_active(rows,current):return True
        if result.get("total_count",len(rows))>len(rows):raise RuntimeError("GPU_COORDINATION_INCOMPLETE")
    return False

def notebook(reference, text=TEXT, *, delta_rows=None):
    if not isinstance(text,str) or not text.strip() or len(text.split())>360:raise ValueError('VOXCPM_NOTEBOOK_TEXT')
    chunks=S.split_script(text)
    if delta_rows is not None:
        if not isinstance(delta_rows,list) or not delta_rows:raise ValueError("VOXCPM_DELTA_EMPTY")
        from scripts.e414_voice_delta import key
        expected={key(t):t for t in chunks}
        if any(not isinstance(r,dict) or r.get("key") not in expected or r.get("text")!=expected[r["key"]] for r in delta_rows):raise ValueError("VOXCPM_DELTA_SCOPE")
        if len({r["key"] for r in delta_rows})!=len(delta_rows):raise ValueError("VOXCPM_DELTA_DUPLICATE")
    S.verify_reference(reference)
    encoded=base64.b64encode(gzip.compress(Path(reference).read_bytes(),mtime=0)).decode()
    # Assemble from the exact already tested loader and synthesis functions.
    constants="\n".join(k+"="+repr(getattr(S,k)) for k in ("REFERENCE_SHA","REFERENCE_RATE","MODEL_ID","REVISION","STYLE"))
    code="import hashlib,json,os,re,time,wave,base64,gzip\nfrom pathlib import Path\n"+constants+"\n"
    for fn in (V.model_inventory,V.load_model,S.verify_reference,S.split_script,S.synthesize):code+=inspect.getsource(fn)+"\n"
    code+="TEXT="+repr(text)+"\n"
    code+="ENCODED="+repr(encoded)+"\n"
    code+="DELTA_ROWS="+repr(delta_rows)+"\n"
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
    if DELTA_ROWS is None:
        r=synthesize(TEXT,out/"voz.wav",ref,model=model,device="cuda")
        torch.cuda.synchronize()
        row.update(status="SYNTHESIS_COMPLETE_PENDING_ASR",inference_s=sum(x["inference_s"] for x in r["chunks"]),synthesis_wall_s=time.monotonic()-t,duration_s=r["duration_s"],audio_sha256=r["audio_sha256"],peak_gpu_allocated_bytes=torch.cuda.max_memory_allocated(),revision=REVISION,rtf=sum(x["inference_s"] for x in r["chunks"])/r["duration_s"])
    else:
        generated=out/"generated";generated.mkdir()
        completed=[]
        for item in DELTA_ROWS:
            dest=generated/item["key"];dest.mkdir()
            r=synthesize(item["text"],dest/"voz.wav",ref,model=model,device="cuda")
            torch.cuda.synchronize()
            if len(r["chunks"])!=1:raise ValueError("DELTA_CHUNK_SPLIT")
            receipt={"status":"SYNTHESIS_COMPLETE_PENDING_ASR","publish":False,"production_authorized":False,"revision":REVISION,"reference_sha256":REFERENCE_SHA,"audio_sha256":r["audio_sha256"],"duration_s":r["duration_s"]}
            (dest/"summary.json").write_text(json.dumps(receipt))
            completed.append(item["key"])
            row.update(completed_keys=completed);save()
        row.update(status="DELTA_COMPLETE_PENDING_ASSEMBLY",completed_keys=completed,revision=REVISION,synthesis_wall_s=time.monotonic()-t,peak_gpu_allocated_bytes=torch.cuda.max_memory_allocated())
    save()
except Exception as exc:
    row.update(status="FAILED",error_class=type(exc).__name__);save();raise
finally:
    (out/"reference.wav").unlink(missing_ok=True)
'''
    # Kaggle's host Python can change independently of our pinned model.
    # Launch a separate managed Python; never mutate the notebook interpreter.
    boot=r'''
import json, os, subprocess, sys, time, tempfile
from pathlib import Path
out=Path("/kaggle/working");out.mkdir(parents=True,exist_ok=True)
row={"status":"BOOT_STARTED","host_python":sys.version.split()[0],"production_authorized":False,"publish":False}
def save():
    (out/"boot.json").write_text(json.dumps(row,indent=2))
def step(name,args,timeout):
    row.update(stage=name,status="BOOT_RUNNING");save()
    t=time.monotonic()
    subprocess.run([str(x) for x in args],check=True,timeout=timeout)
    row.setdefault("seconds",{})[name]=time.monotonic()-t;save()
save()
try:
    root=Path(tempfile.mkdtemp(prefix="coringa-voice-"))
    # Pin uv and install it in a temporary directory, not the host environment.
    tools=root/"tools"
    step("install_uv",[sys.executable,"-m","pip","install","--target",tools,"uv==0.9.30"],120)
    uv=tools/"bin/uv"
    if not uv.is_file():raise RuntimeError("UV_EXECUTABLE_MISSING")
    env=root/"venv"
    step("managed_python",[uv,"venv","--python","3.11","--managed-python","--seed",env],240)
    py=env/"bin/python"
    row["isolated_python"]=subprocess.check_output([py,"--version"],text=True,timeout=20).strip();save()
    step("torch_cuda",[py,"-m","pip","install","torch==2.8.0","torchaudio==2.8.0","--index-url","https://download.pytorch.org/whl/cu126"],600)
    constraints=root/"constraints.txt"
    constraints.write_text("torch==2.8.0\ntorchaudio==2.8.0\n")
    step("voice_deps",[py,"-m","pip","install","-c",constraints,"voxcpm==2.0.3","soundfile","torchcodec==0.6.0","transformers==4.56.2"],360)
    step("cuda_preflight",[py,"-c","import sys,torch,torchaudio; from voxcpm import VoxCPM; assert sys.version_info[:2]==(3,11); assert torch.cuda.is_available(); assert callable(torch.jit.script); print(torch.__version__,torch.version.cuda,torch.cuda.get_device_name(0),flush=True)"],120)
    payload=root/"synth.py";payload.write_text(SYNTH_CODE)
    step("synthesis",[py,payload],900)
    row.update(status="BOOT_AND_SYNTHESIS_COMPLETE");save()
except Exception as exc:
    row.update(status="FAILED",error_class=type(exc).__name__);save();raise
'''
    source="SYNTH_CODE="+repr(code)+"\n"+boot
    compile(source,"<isolated-voice-notebook>","exec")
    compile(code,"<isolated-voice-synth>","exec")
    return {"nbformat":4,"nbformat_minor":5,"metadata":{"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"}},"cells":[{"cell_type":"code","id":"isolated","metadata":{},"execution_count":None,"outputs":[],"source":source.splitlines(keepends=True)}]}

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
    meta=folder/"kernel-metadata.json";m=json.loads(meta.read_text());m.update(id=username+"/"+SLUG,title=SLUG);meta.write_text(json.dumps(m))
    # Second guard as close to the submit as possible.
    if other_gpu_active():
        print("VOXCPM_GPU_DEFERRED_CLAUDE_ACTIVE",flush=True);return
    pushed=cli("kernels","push","-p",str(folder),"--timeout","1800","--accelerator","NvidiaTeslaT4")
    if "error" in pushed.lower() or "https://www.kaggle.com/code/" not in pushed:raise RuntimeError("PUSH_UNCONFIRMED_DO_NOT_RETRY")
    print("VOXCPM_GPU_SUBMITTED_PRIVATE",flush=True)
    # Kaggle may derive the slug from the title; bind the returned owner/slug.
    urls=re.findall(r"https://www\.kaggle\.com/code/([A-Za-z0-9_-]+/[A-Za-z0-9_-]+)",pushed)
    if len(set(urls))!=1 or not urls[0].lower().startswith(username.lower()+"/"):raise RuntimeError("PUSH_ACCEPTED_ID_UNCERTAIN_COLLECT_ONLY")
    collect(root,out,quota_before=quota,kernel=urls[0])

RETRY_SLUG="coringa-voxcpm2-t4-python311"

def submit_isolated_retry(reference,root,out):
    root,out=Path(root),Path(out);root.mkdir(parents=True,exist_ok=False);out.mkdir(parents=True,exist_ok=True)
    def record(**kw):
        (out/"submission.json").write_text(json.dumps({"slug":RETRY_SLUG,"production_authorized":False,"publish":False,**kw},indent=2))
    record(status="PREFLIGHT")
    user=owner();old=resolve_existing(user)
    if kernel_state(cli("kernels","status",old))!="ERROR":raise RuntimeError("PREVIOUS_KERNEL_NOT_TERMINAL_ERROR")
    # A previous retry must be collected, never overwritten.
    if RETRY_SLUG in cli("kernels","list","--mine","--page-size","100","--csv"):
        raise RuntimeError("RETRY_ALREADY_EXISTS_COLLECT_ONLY")
    quota=remaining_hours(cli("quota","-v"))
    if quota<2:raise RuntimeError("GPU_FREE_QUOTA_BELOW_RESERVE")
    if other_gpu_active():
        record(status="DEFERRED_CLAUDE_GPU_ACTIVE");return
    p=root/"notebook.ipynb";p.write_text(json.dumps(notebook(reference)))
    folder=root/"submission";prepare(user,folder,p)
    meta=folder/"kernel-metadata.json";m=json.loads(meta.read_text());m.update(id=user+"/"+RETRY_SLUG,title=RETRY_SLUG);meta.write_text(json.dumps(m))
    if other_gpu_active():
        record(status="DEFERRED_CLAUDE_GPU_ACTIVE");return
    record(status="PUSH_ATTEMPTED_DO_NOT_REPEAT",quota_before_h=quota)
    pushed=cli("kernels","push","-p",str(folder),"--timeout","2400","--accelerator","NvidiaTeslaT4")
    urls=re.findall(r"https://www\.kaggle\.com/code/([A-Za-z0-9_-]+/[A-Za-z0-9_-]+)",pushed)
    if "error" in pushed.lower() or len(set(urls))!=1 or urls[0].lower()!=(user+"/"+RETRY_SLUG).lower():raise RuntimeError("RETRY_PUSH_UNCERTAIN_DO_NOT_REPEAT")
    record(status="SUBMITTED_NOT_VERIFIED",quota_before_h=quota,resolved_slug=RETRY_SLUG)
    print("VOXCPM_ISOLATED_RETRY_SUBMITTED",RETRY_SLUG,flush=True)

def kernel_state(text):
    m=re.search(r"KernelWorkerStatus\.([A-Z_]+)",text,re.I)
    if m:return m.group(1).upper()
    m=re.search(r"\b(?:status|state)\s*[:=]\s*['\"]?([A-Z_]+)",text,re.I)
    if m:return m.group(1).upper()
    raise RuntimeError("KERNEL_STATUS_UNKNOWN")

def resolve_existing(username,query=cli):
    # Search is title-based and may omit private notebooks. First inspect the
    # authenticated user's recent list without search, then exact title variants.
    allowed={SLUG,"coringa-voice-reference-t4"}
    titles={"coringa voice reference t4",SLUG}
    candidates=set();diagnostics=[]
    for args in (("--mine","--page-size","100","--csv"),
                 ("--mine","--search","Coringa voice reference T4","--csv"),
                 ("--mine","--search",SLUG,"--csv")):
        raw=query("kernels","list",*args)
        reader=csv.DictReader(io.StringIO(raw.strip().lstrip("\ufeff")))
        rows=list(reader)
        keys=[k for k in (reader.fieldnames or []) if k and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_ ]{0,40}",k)]
        diagnostics.append({"rows":len(rows),"columns":keys})
        for row in rows:
            fields={str(k).strip().lower():str(v or "").strip() for k,v in row.items() if k is not None}
            ref=fields.get("ref") or fields.get("id") or fields.get("kernelref") or ""
            title=fields.get("title","").lower()
            if re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_-]+",ref):
                who,slug=ref.split("/",1)
                if who.lower()==username.lower() and (slug.lower() in allowed or title in titles):candidates.add(ref)
    print("VOXCPM_DISCOVERY_COUNTS",json.dumps(diagnostics),flush=True)
    if len(candidates)>1:raise RuntimeError("KERNEL_NOT_UNIQUELY_RESOLVED:"+str(len(candidates)))
    if candidates:return next(iter(candidates))
    # Direct metadata retrieval is independent of list/search indexing. Check
    # only the two exact known refs, plus one previously demonstrated control.
    import tempfile
    discovered=[]
    with tempfile.TemporaryDirectory() as d:
        for slug in sorted(allowed|{"coringa-vace-smoke"}):
            folder=Path(d)/slug;folder.mkdir()
            try:query("kernels","pull",username+"/"+slug,"-m","-p",str(folder))
            except RuntimeError as exc:
                print("VOXCPM_METADATA_PROBE",slug,str(exc) if re.fullmatch(r"KAGGLE_COMMAND_FAILED:[a-z]+:exit=\d+:[A-Z_,0-9]+",str(exc)) else type(exc).__name__,flush=True)
                continue
            metadata=folder/"kernel-metadata.json"
            if not metadata.is_file():continue
            m=json.loads(metadata.read_text())
            if m.get("id","").lower()!= (username+"/"+slug).lower():continue
            if m.get("is_private") not in (True,"true","True"):continue
            print("VOXCPM_METADATA_FOUND",slug,flush=True)
            if slug in allowed:discovered.append(username+"/"+slug)
    if len(discovered)!=1:raise RuntimeError("KERNEL_NOT_UNIQUELY_RESOLVED:"+str(len(discovered)))
    return discovered[0]

def poll_existing(kernel,deadline,query=cli,clock=time.monotonic,sleep=time.sleep):
    # Read-only retries. A successful push may not be immediately visible.
    unavailable=0
    while True:
        try:
            state=kernel_state(query("kernels","status",kernel));unavailable=0
        except (RuntimeError,TimeoutError) as exc:
            reason=str(exc)
            if any(k in reason for k in ("AUTH_REQUIRED","HTTP_401","HTTP_403","CLI_ARGUMENT","DEPENDENCY")):raise
            unavailable+=1
            if unavailable>=3:raise RuntimeError("KERNEL_STATUS_UNAVAILABLE_AFTER_3_READS") from exc
            state="STATUS_TEMPORARILY_UNAVAILABLE"
        print("VOXCPM_GPU_STATUS",state,flush=True)
        if state in ("COMPLETE","ERROR","CANCELLED","CANCELED"):return state
        if clock()>=deadline:return "PENDING_COLLECT_ONLY"
        sleep(min(30,max(0,deadline-clock())))

def diagnose_failed_kernel(kernel,raw,query=cli):
    # The status ERROR is terminal. Read the execution log directly, not just
    # the output files (Kaggle can omit working/ entirely on a bootstrap error).
    logs=[];files=[]
    for p in Path(raw).rglob("*"):
        if not p.is_file():continue
        files.append({"suffix":p.suffix,"bytes":p.stat().st_size})
        if p.suffix in (".log",".txt",".json") and p.stat().st_size<=4_000_000:
            logs.append(p.read_text(errors="replace"))
    try:logs.append(query("kernels","logs",kernel))
    except RuntimeError as exc:
        # Only the classified CLI diagnostic is retained.
        logs.append(str(exc))
    text="\n".join(logs)
    patterns={
        "PYTHON_VERSION":r"VOXCPM_PYTHON_VERSION|requires a different Python|Requires-Python",
        "PIP_NO_MATCH":r"No matching distribution found|Could not find a version that satisfies",
        "PIP_CONFLICT":r"ResolutionImpossible|conflicting dependencies",
        "PIP_TIMEOUT":r"TimeoutExpired|timed out|ReadTimeout",
        "PIP_INSTALL_FAILED":r"CalledProcessError|subprocess-exited-with-error",
        "CUDA_UNAVAILABLE":r"CUDA_OR_TORCH_NOT_READY|CUDA is not available|no CUDA GPUs|no NVIDIA driver",
        "OOM":r"OutOfMemoryError|CUDA out of memory|out of memory",
        "DISK_FULL":r"No space left on device",
        "KERNEL_KILLED":r"Kernel died|Killed|SIGKILL",
        "IMPORT_ERROR":r"ModuleNotFoundError|ImportError|No module named",
        "SYNTAX_ERROR":r"SyntaxError|IndentationError",
        "TORCH_JIT":r"torch.jit.script|has no attribute .script",
        "REFERENCE":r"VOXCPM_REFERENCE_HASH|VOXCPM_REFERENCE_PCM",
        "NETWORK":r"ConnectionError|certificate verify failed|Network is unreachable",
        "GPU_QUOTA":r"quota exceeded|quota exhausted",
        "CELL_EXECUTION":r"CellExecutionError",
    }
    categories=[k for k,p in patterns.items() if re.search(p,text,re.I)]
    exceptions=sorted(set(re.findall(r"\b[A-Za-z_]{1,50}(?:Error|Exception)\b",text)))[:25]
    # Exact package/version evidence only; never print raw logs, paths or URLs.
    package_errors=[]
    for match in re.finditer(r"(?:No matching distribution found for|Could not find a version that satisfies the requirement)\s+([A-Za-z0-9_.-]+(?:==[A-Za-z0-9_.+-]+)?)",text,re.I):
        package_errors.append(match.group(1))
    row={"categories":categories,"exceptions":exceptions,"package_errors":sorted(set(package_errors)),"log_chars":len(text),"files":files}
    print("VOXCPM_TERMINAL_DIAGNOSTIC",json.dumps(row),flush=True)
    return row

def collect(root,out,quota_before=None,kernel=None,*,expected_text=TEXT,min_duration=12,max_duration=60):
    root,out=Path(root),Path(out)
    root.mkdir(parents=True,exist_ok=True);out.mkdir(parents=True,exist_ok=True)
    report=out/"collection.json"
    actual_slug=kernel.split("/")[-1] if kernel else SLUG
    def record(**kw):
        report.write_text(json.dumps({"slug":actual_slug,"mode":"COLLECT_ONLY","publish":False,"production_authorized":False,**kw},indent=2))
    record(status="RESOLVING_EXISTING")
    try:
        kernel=kernel or resolve_existing(owner())
        record(status="POLLING_EXISTING",resolved_slug=kernel.split("/")[-1])
        state=poll_existing(kernel,time.monotonic())
        record(status=state)
        if state=="PENDING_COLLECT_ONLY":
            print("VOXCPM_COLLECTION_PENDING_NO_NEW_SUBMISSION",flush=True);return
        raw=root/"result";cli("kernels","output",kernel,"-p",str(raw))
        boots=list(raw.rglob("boot.json"))
        if len(boots)==1:
            boot=json.loads(boots[0].read_text())
            safe={k:boot[k] for k in ("status","host_python","isolated_python","stage","seconds","error_class") if k in boot}
            (out/"boot.json").write_text(json.dumps(safe,indent=2));print("VOXCPM_BOOT",json.dumps(safe),flush=True)
        matches=list(raw.rglob("summary.json"))
        if len(matches)!=1:
            diagnostic=diagnose_failed_kernel(kernel,raw)
            record(status=state,reason="GPU_SUMMARY_MISSING",diagnostic=diagnostic)
            raise RuntimeError("GPU_SUMMARY_MISSING")
        s=json.loads(matches[0].read_text())
        (out/"summary.json").write_text(json.dumps(s,indent=2))
        if state!="COMPLETE" or s.get("status")!="SYNTHESIS_COMPLETE_PENDING_ASR":raise RuntimeError("VOXCPM_GPU_"+str(s.get("error_class",state)))
    except Exception as exc:
        previous=json.loads(report.read_text())
        previous.update(error_class=type(exc).__name__,collection_verified=False)
        if isinstance(exc,RuntimeError) and re.fullmatch(r"[A-Z_]+(?::[0-9]+)?",str(exc)):previous["reason"]=str(exc)
        report.write_text(json.dumps(previous,indent=2))
        raise
    import shutil
    base=matches[0].parent;wav=base/"voz.wav";receipt=json.loads((base/"voz.json").read_text())
    if s.get("reference_sha256")!=S.REFERENCE_SHA or s.get("revision")!=S.REVISION or s.get("audio_sha256")!=digest(wav) or receipt["audio_sha256"]!=digest(wav) or receipt["text"]!=expected_text or receipt["device"]!="cuda" or receipt["reference_conditioning"] is not True:raise RuntimeError("GPU_RECEIPT_BINDING")
    with wave.open(str(wav),"rb") as f:
        if f.getnchannels()!=1 or f.getframerate()!=48000 or not min_duration<=f.getnframes()/48000<=max_duration:raise ValueError("GPU_AUDIO_INVALID")
    for name in ("voz.wav","voz.json","inventory.json"):shutil.copyfile(base/name,out/name)
    s["quota_before_h"]=quota_before
    try:s["quota_after_h"]=remaining_hours(cli("quota","-v"))
    except RuntimeError:s["quota_after_h"]=None
    (out/"summary.json").write_text(json.dumps(s,indent=2));record(status="VERIFIED_AUDIO_PENDING_ASR");print("E412_GPU_VOICE",json.dumps(s),flush=True)
if __name__=="__main__":
    if len(sys.argv)==5 and sys.argv[1]=="--submit-isolated":submit_isolated_retry(*sys.argv[2:])
    elif len(sys.argv)==4 and sys.argv[1]=="--collect-isolated":collect(*sys.argv[2:],kernel=owner()+"/"+RETRY_SLUG)
    elif len(sys.argv)==4 and sys.argv[1]=="--collect":collect(*sys.argv[2:])
    else:run(*sys.argv[1:])
