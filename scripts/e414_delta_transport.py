"""E414 incremental GPU transport. Prepare and collect are separate; no automatic retry.
The default CLI is a CPU-only package verification against the private archived plan.
"""
import ast, json, os, re, sys
from pathlib import Path
from scripts import e414_voice_delta as D
from scripts import e414_voice_assembly as A

PLAN_TAG="review-e412-full-hydro-plan-50095693270-1"
PLAN_SHA="a00c188a56faddcb35fd32b8228a5fbb6cf5503470e3b5061f1c44f62acb244c"
TEXT_SHA="f99f4baa1688b85607768c77b8b1318671b96f244f68ee4ad254f1c0af51e00d"
OLD_TAG="review-e412-full-hydro-plan-49942200526-1"

def load_inputs(root, *, tag=PLAN_TAG, plan_sha=PLAN_SHA, text_sha=TEXT_SHA):
    from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,C
    from scripts.retomar_lancamento_e406 import localizar_por_tag
    if not re.fullmatch(r"review-e412-full-hydro-plan-[0-9]+-[0-9]+",tag):raise ValueError("DELTA_PLAN_TAG")
    client=LeituraExata()
    meta=client.get("/repos/"+C.REPO)
    if meta.get("private") is not True or meta.get("id")!=1454059520:raise ValueError("DELTA_PRIVATE_VAULT")
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    def get(tag,name,dest):
        t=TransporteHistorico(client,localizar_por_tag(client,tag,paginas=10),tag)
        return Path(t.baixar(name,root/dest))
    req=A.read(get(tag,"request.json","request.json"))
    status=A.read(get(tag,"status.json","plan-status.json"))
    old=A.read(get(OLD_TAG,"request.json","old-request.json"))
    archive=get(D.TAG,"chunks.zip","old-chunks.zip")
    if (req.get("case")!="hidro_reversivel" or req.get("source_run")!=48420396631
        or req.get("plan_sha256")!=plan_sha or req.get("text_sha256")!=text_sha
        or status.get("status")!="READY_FOR_APPROVED_VOICE" or status.get("coverage_gate") is not True
        or status.get("plan_sha256")!=plan_sha or status.get("text_sha256")!=text_sha
        or status.get("publish") is not False or old.get("text_sha256")!=D.OLD_TEXT):
        raise ValueError("DELTA_ARCHIVED_PLAN_BINDING")
    delta=D.analyze(archive,req,old)
    return req,old,archive,delta

def new_rows(delta):
    unique={}
    for row in delta["rows"]:
        if row["action"]=="REUSE_EXACT_PCM":continue
        if row["action"]!="SYNTHESIZE_ONLY_IF_APPROVED" or row["key"]!=D.key(row["text"]):
            raise ValueError("DELTA_ROW_BINDING")
        unique[row["key"]]={"key":row["key"],"text":row["text"]}
    return list(unique.values())

def package(reference, request, delta, root, *, owner="private-dry-run"):
    from scripts.e412_gpu_voice import notebook
    from scripts.prepare_kaggle_vace import prepare
    if request["text_sha256"]!=delta["text_sha256"] or request["plan_sha256"]!=delta["plan_sha256"]:
        raise ValueError("DELTA_PACKAGE_BINDING")
    rows=new_rows(delta)
    if not rows:raise ValueError("DELTA_NO_SYNTHESIS_REQUIRED")
    nb=notebook(reference,request["text"],delta_rows=rows)
    # Independently inspect the actual serialized source. No notebook execution.
    src="".join(nb["cells"][0]["source"])
    compile(src,"<delta-notebook>","exec")
    node=ast.parse(src).body[0]
    payload=ast.literal_eval(node.value)
    compile(payload,"<delta-payload>","exec")
    actual=[ast.literal_eval(n.value) for n in ast.parse(payload).body
            if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="DELTA_ROWS" for t in n.targets)]
    if actual!=[rows]:raise ValueError("DELTA_PAYLOAD_ROWS")
    root=Path(root)
    path=root/"notebook-private.ipynb";A.write(path,nb)
    prepare(owner,root/"package",path)
    meta=A.read(root/"package/kernel-metadata.json")
    if meta["is_private"] is not True or meta["enable_gpu"] is not True or meta["machine_shape"]!="NvidiaTeslaT4":
        raise ValueError("DELTA_PRIVATE_METADATA")
    return {"publish":False,"gpu_submitted":False,"plan_sha256":request["plan_sha256"],
            "text_sha256":request["text_sha256"],"unique_new_chunks":len(rows),
            "reused_chunks":delta["reused_chunks"],"reused_seconds":delta["reused_seconds"],
            "projected_seconds":delta["projected_seconds"],"projection_status":delta["projection_status"],
            "status":"PRIVATE_NOTEBOOK_PREPARED_NOT_SUBMITTED"}

def collect(root, generated, out, *, tag=PLAN_TAG, plan_sha=PLAN_SHA, text_sha=TEXT_SHA):
    req,old,archive,delta=load_inputs(root,tag=tag,plan_sha=plan_sha,text_sha=text_sha)
    return A.assemble(archive,req,old,generated,out)


def slug_for(request):
    h=request["text_sha256"]
    if not re.fullmatch(r"[a-f0-9]{64}",h):raise ValueError("DELTA_TEXT_HASH")
    return "coringa-e414-delta-"+h[:20]

def submission_gate(delta):
    if not new_rows(delta):raise ValueError("DELTA_NO_SYNTHESIS_REQUIRED")
    if delta["projection_status"]!="MARGIN_PRESENT" or not 63<=delta["projected_seconds"]<=180:
        raise ValueError("DELTA_INSUFFICIENT_NATURAL_MARGIN")
    if os.getenv("CORINGA_E414_GPU_SUBMIT")!="1":
        raise ValueError("DELTA_EXPLICIT_SUBMISSION_REQUIRED")
    if os.getenv("GITHUB_RUN_ATTEMPT","1")!="1":
        raise ValueError("DELTA_RETRY_COLLECT_ONLY")

def submit(reference, root, *, tag, plan_sha, text_sha):
    """One explicitly authorized submission, from the exact current plan.
    The workflow must retain the receipt on all exit paths. No polling here.
    """
    from scripts import e412_gpu_voice as V
    from scripts.submit_kaggle_vace_smoke import cli,owner,remaining_hours
    req,old,archive,delta=load_inputs(root,tag=tag,plan_sha=plan_sha,text_sha=text_sha)
    submission_gate(delta)
    if V.other_gpu_active():raise RuntimeError("DELTA_CLAUDE_GPU_ACTIVE")
    user=owner();root=Path(root);slug=slug_for(req)
    if V.kernel_state(cli("kernels","status",user+"/"+V.RETRY_SLUG))!="COMPLETE":
        raise RuntimeError("DELTA_PRIOR_GPU_NOT_COMPLETE")
    quota=remaining_hours(cli("quota","-v"))
    if quota<2:raise RuntimeError("DELTA_GPU_RESERVE")
    if slug in cli("kernels","list","--mine","--page-size","100","--csv"):
        raise RuntimeError("DELTA_EXISTS_COLLECT_ONLY")
    package(reference,req,delta,root,owner=user)
    p=root/"package/kernel-metadata.json";meta=A.read(p)
    meta.update(id=user+"/"+slug,title=slug)
    p.write_text(json.dumps(meta))
    if V.other_gpu_active():raise RuntimeError("DELTA_CLAUDE_GPU_ACTIVE")
    receipt={"status":"PUSH_ATTEMPTED_DO_NOT_REPEAT","publish":False,"plan_tag":tag,
             "plan_sha256":plan_sha,"text_sha256":text_sha,"slug":slug,"quota_before_h":quota,
             "expected_keys":[r["key"] for r in new_rows(delta)]}
    rec=root/"submission.json";A.write(rec,receipt)
    raw=cli("kernels","push","-p",str(root/"package"),"--timeout","3600","--accelerator","NvidiaTeslaT4")
    urls=re.findall(r"https://www\\.kaggle\\.com/code/([A-Za-z0-9_-]+/[A-Za-z0-9_-]+)",raw)
    if "error" in raw.lower() or len(set(urls))!=1 or urls[0].lower()!=(user+"/"+slug).lower():
        raise RuntimeError("DELTA_PUSH_UNCERTAIN_COLLECT_ONLY")
    receipt["status"]="SUBMITTED_NOT_VERIFIED"
    rec.write_text(json.dumps(receipt))
    print("E414_DELTA_SUBMITTED",slug,flush=True)
    return receipt

def collect_remote(receipt_path, root, out):
    """Read-only Kaggle collection; reuse exact PCM and do not re-submit."""
    from scripts import e412_gpu_voice as V
    from scripts.submit_kaggle_vace_smoke import cli,owner
    rec=A.read(receipt_path)
    if rec.get("publish") is not False or rec.get("status") not in ("SUBMITTED_NOT_VERIFIED","PUSH_ATTEMPTED_DO_NOT_REPEAT"):
        raise ValueError("DELTA_COLLECT_RECEIPT")
    root=Path(root);out=Path(out)
    req,old,archive,delta=load_inputs(root,tag=rec["plan_tag"],plan_sha=rec["plan_sha256"],text_sha=rec["text_sha256"])
    keys=[r["key"] for r in new_rows(delta)]
    if rec.get("slug")!=slug_for(req) or rec.get("expected_keys")!=keys:
        raise ValueError("DELTA_COLLECT_BINDING")
    kernel=owner()+"/"+rec["slug"]
    state=V.kernel_state(cli("kernels","status",kernel))
    if state in ("RUNNING","QUEUED","PENDING","INITIALIZING"):
        return {"status":"PENDING_COLLECT_ONLY","publish":False}
    if state!="COMPLETE":
        raise RuntimeError("DELTA_KERNEL_TERMINAL_"+state)
    raw=root/"remote";raw.mkdir()
    cli("kernels","output",kernel,"-p",str(raw))
    candidates=[p for p in raw.rglob("generated") if p.is_dir()]
    if len(candidates)!=1:raise ValueError("DELTA_GENERATED_NOT_UNIQUE")
    summary=A.read(candidates[0].parent/"summary.json")
    if (summary.get("publish") is not False or summary.get("status")!="DELTA_COMPLETE_PENDING_ASSEMBLY"
        or summary.get("reference_sha256")!=D.REFERENCE_SHA or summary.get("revision")!=D.REVISION
        or summary.get("completed_keys")!=keys):
        raise ValueError("DELTA_REMOTE_SUMMARY")
    result=A.assemble(archive,req,old,candidates[0],out)
    print("E414_DELTA_MEASURED",json.dumps(result),flush=True)
    return result

def main():
    if len(sys.argv)==7 and sys.argv[1]=='submit':
        _,_,ref,root,tag,plan_sha,text_sha=sys.argv
        submit(ref,root,tag=tag,plan_sha=plan_sha,text_sha=text_sha);return
    if len(sys.argv)==5 and sys.argv[1]=='collect':
        result=collect_remote(*sys.argv[2:]);A.write(Path(sys.argv[3])/"collection-status.json",result);print(json.dumps(result),flush=True);return
    ref,root=sys.argv[1:];root=Path(root)
    req,old,archive,delta=load_inputs(root)
    result=package(ref,req,delta,root)
    A.write(root/"status.json",result)
    print("E414_DELTA_PACKAGE",json.dumps(result),flush=True)

if __name__=="__main__":main()
