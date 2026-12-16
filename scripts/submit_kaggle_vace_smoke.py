"""One bounded private Kaggle smoke, using the official CLI and free quota.
No retries of ambiguous submissions; no paid accelerator or project media.
"""
import csv,io,json,os,re,subprocess,sys
from pathlib import Path
from urllib.request import urlopen
from scripts.prepare_kaggle_vace import prepare

def cli(*args):
    p=subprocess.run(["kaggle",*args],capture_output=True,text=True,timeout=90)
    if p.returncode:
        # Never print raw output: it can contain credentials or private URLs.
        msg=(p.stderr+"\n"+p.stdout).lower()
        patterns={"AUTH_REQUIRED":r"authentication required|not authenticated|unauthenticated|no api credentials|invalid token|invalid credentials",
                  "HTTP_401":r"\b401\b|unauthorized","HTTP_403":r"\b403\b|forbidden|permission denied",
                  "HTTP_429":r"\b429\b|rate limit","CLI_ARGUMENT":r"unrecognized arguments|invalid choice|no such command",
                  "PHONE_VERIFICATION":r"phone.verif|verify your phone","NETWORK":r"connection|timed out|certificate|ssl",
                  "HTTP_5XX":r"\b50[0-4]\b","DEPENDENCY":r"modulenotfounderror|importerror|no module named"}
        kinds=[k for k,v in patterns.items() if re.search(v,msg)]
        raise RuntimeError("KAGGLE_COMMAND_FAILED:"+args[0]+":exit="+str(p.returncode)+":"+",".join(kinds or ["UNCLASSIFIED"]))
    return p.stdout

def remaining_hours(text):
    rows=list(csv.DictReader(io.StringIO(text.strip())))
    gpu=[r for r in rows if str(r.get("resource","")).strip().upper()=="GPU"]
    if len(gpu)!=1:raise ValueError("GPU_QUOTA_UNAVAILABLE")
    s=str(gpu[0].get("remaining","")).strip()
    if not re.fullmatch(r"\d+(?:\.\d+)?\s*h?",s):raise ValueError("GPU_QUOTA_FORMAT")
    return float(s.rstrip("h").strip())

def owner():
    from kaggle import api
    name=api.get_config_value("username")
    if not isinstance(name,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}",name):
        raise ValueError("KAGGLE_USERNAME_NOT_RESOLVED")
    return name

def run(root):
    if not os.environ.get("KAGGLE_API_TOKEN"):raise RuntimeError("KAGGLE_SECRET_MISSING")
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    quota=remaining_hours(cli("quota","-v"))
    print("KAGGLE_FREE_GPU_REMAINING_HOURS",quota,flush=True)
    if quota<1:raise RuntimeError("INSUFFICIENT_FREE_GPU_QUOTA")
    username=owner()
    if os.getenv('E412_KAGGLE_GPU_RETRY')=='1':
        previous=username+'/coringa-vace-smoke'
        if 'KernelWorkerStatus.ERROR' not in cli('kernels','status',previous):
            raise RuntimeError('KAGGLE_PREVIOUS_NOT_ERROR_NO_RESUBMISSION')
        if os.getenv("E412_KAGGLE_EXPECT_OOM")=="1":
            previous_out=root/"previous-output"
            cli("kernels","output",previous,"-p",str(previous_out))
            summaries=list(previous_out.rglob("summary.json"))
            if len(summaries)!=1:raise RuntimeError("KAGGLE_PREVIOUS_SUMMARY_REQUIRED")
            prior=json.loads(summaries[0].read_text())
            if prior.get("status")!="BLOCKED_OR_FAILED" or not str(prior.get("reason","")).startswith("OutOfMemoryError:"):
                raise RuntimeError("KAGGLE_PREVIOUS_NOT_OOM_NO_RESUBMISSION")
            print("KAGGLE_CONFIRMED_PREVIOUS_OOM",flush=True)
        meta_dir=root/'previous';meta_dir.mkdir()
        cli('kernels','pull',previous,'-m','-p',str(meta_dir))
        old=json.loads((meta_dir/'kernel-metadata.json').read_text())
        shape=old.get('machine_shape');print('KAGGLE_PREVIOUS_GPU_METADATA',json.dumps({'enable_gpu':old.get('enable_gpu'),'machine_shape':shape if shape in ('NvidiaTeslaT4','NvidiaL4','NvidiaTeslaP100',None) else 'OTHER'}),flush=True)
        if old.get('is_private') not in (True,'true','True'):raise RuntimeError('KAGGLE_PRIVATE_METADATA_REQUIRED')
    # Confirm the public model commit before spending GPU time. Pin the returned
    # immutable revision in the submitted notebook, not an unverified guess.
    with urlopen("https://huggingface.co/api/models/Wan-AI/Wan2.1-VACE-1.3B-diffusers",timeout=30) as response:
        model=json.load(response)
    rev=model.get("sha","")
    if not re.fullmatch("[0-9a-f]{40}",rev) or model.get("private") or model.get("gated"):
        raise RuntimeError("MODEL_REVISION_UNAVAILABLE")
    notebook=json.loads(Path("notebooks/coringa_vace_smoke.ipynb").read_text())
    for cell in notebook["cells"]:
        if cell["cell_type"]=="code":
            cell["source"]=[re.sub(r'^REVISION="[0-9a-f]{40}"',f'REVISION="{rev}"',line) for line in cell["source"]]
    src=root/"notebook.ipynb";src.write_text(json.dumps(notebook))
    folder=root/"submission";kernel=prepare(username,folder,src)
    # The smoke slug is dedicated; do not retry a failed/ambiguous push.
    print("KAGGLE_MODEL_REVISION",rev,flush=True)
    push=cli("kernels","push","-p",str(folder),"--timeout","3600","--accelerator","NvidiaTeslaT4")
    if "error" in push.lower() or "https://www.kaggle.com/code/" not in push:
        raise RuntimeError("KAGGLE_SUBMISSION_NOT_CONFIRMED_DO_NOT_RETRY")
    print("KAGGLE_PRIVATE_KERNEL",kernel,flush=True)
    print("KAGGLE_PUSH_ACCEPTED",flush=True)
    (root/"submission.json").write_text(json.dumps({"kernel":kernel,"model_revision":rev,"quota_before_h":quota,"publish":False,"coverage_credit":False,"status":"SUBMITTED_NOT_VERIFIED"}))
    print(cli("kernels","status",kernel),flush=True)

if __name__=="__main__":
    run(sys.argv[1])
