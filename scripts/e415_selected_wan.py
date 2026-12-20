"""Selected-shot Wan routing. Original evidence always retains its factual role."""
import math,os
from pathlib import Path
from src.v4.formatos import expansao_e413 as X,tela_e414 as T
from scripts import visual_recovery_jobs as J,wan_semantic_e446 as S

def tasks(chosen):
    jobs=[];seen=set();verified={}
    for shot,entry in chosen.items():
        if entry.get("kind")!="video" or entry.get("expansao") or entry.get("progressao"):continue
        if (entry.get("framing") or {}).get("modo")=="fonte_integral":continue
        if not X.elegivel(entry):continue
        q=T.planejar(entry,rapido=True)
        if not q["vazio_evitavel"]:continue
        c=entry["candidate"];a=c["aquisicao"];n=entry["need"]
        path=Path(c.get("local_source") or ".")
        license=(entry.get("rights") or {}).get("license") or c.get("licenca")
        cap=float(entry["cap"]);start=float(entry["window"]["source_in_seconds"])
        frames=X.quadros(cap)
        if frames>X.MAX_Q or not math.isfinite(start) or start<0 or start+frames/X.FPS>float(a.get("duration_s") or 0)+.001:continue
        if not license or not path.is_file():continue
        if path not in verified:verified[path]=J.digest(path)
        if verified[path]!=a.get("sha256"):continue
        req=X.pedido(entry,str(path),license)
        req["frames"]=frames
        normal=J.normalize(req);key=J.job_key(normal)
        if key in seen:continue
        seen.add(key)
        jobs.append({"shot":shot,"key":key,"request":req,"source":str(path),
                     "benefit_s":round((1-q["preenchimento_medio"])*cap,3)})
    return sorted(jobs,key=lambda x:(-x["benefit_s"],x["shot"]))

def process(chosen,store,providers=(),*,max_new=1,allow_generation=False,index=None,provider_factory=None):
    if type(max_new) is not int or not 0<=max_new<=3:raise ValueError("E415-WAN-BUDGET")
    if (providers or provider_factory) and not allow_generation:raise ValueError("E415-WAN-AUTHORIZATION")
    def review_technical(technical,source):
        return S.review_local(Path(technical["path"]).parent,source,technical)
    def review_generated(got,row):
        if not got.get("master"):
            return "MASTER_PENDING" if got.get("state") in (None,"DONE") else got["state"]
        # Reload and validate the actual master bytes instead of trusting fulfil's
        # technical completion flag. An unchecked result is never ready.
        req=row["request"]
        ix=X.Indice(store.root)
        if ix.buscar(req["source_sha256"],req["start"],req["cap_s"]):return "MASTER_READY"
        candidate=ix.buscar_tecnico(req["source_sha256"],req["start"],req["cap_s"])
        return review_technical(candidate,row["source"]) if candidate else "MASTER_SEMANTIC_REVIEW_PENDING"
    report={"publish":False,"coverage_credit":False,"cost_usd":0,"rows":[],"ready":0,"new_attempts":0}
    if index is None:index=X.Indice(store.root)
    reviewer_ready=None
    for row in tasks(chosen):
        req=row["request"];key=row["key"];start=req["start"]
        public={"shot":row["shot"],"key":key,"benefit_s":row["benefit_s"]}
        if index.buscar(req["source_sha256"],start,req["cap_s"]):
            status="CACHE_MASTER_READY"
        elif (technical:=getattr(index,"buscar_tecnico",lambda *a:None)(req["source_sha256"],start,req["cap_s"])):
            status=review_technical(technical,row["source"])
        elif S.blocked_request(req["source_sha256"],start,req["cap_s"]):
            # The owner rejected the exact prior input window; don't re-run a GPU
            # merely because the revised prompt creates a new deterministic key.
            status="OWNER_REJECTED_WINDOW"
        elif store.cached(key) or (store.root/"jobs"/key/"raw.mp4").is_file():
            # CPU mastering of existing generation is allowed; never launch a model for outpaint.
            got=J.fulfil(store,req,row["source"],[],master=True)
            status=review_generated(got,row)
        else:
            if (provider_factory or providers) and report["new_attempts"]<max_new and reviewer_ready is None:
                reviewer_ready=S.reviewer_available()
            if reviewer_ready is False:
                report["rows"].append({**public,"status":"QUEUED_NO_SEMANTIC_REVIEWER"})
                continue
            if provider_factory and report["new_attempts"]<max_new:
                providers=provider_factory()
                provider_factory=None
            status="QUEUED_NO_NEW_GPU"
            if providers and report["new_attempts"]<max_new:
                report["new_attempts"]+=1
                got=J.fulfil(store,req,row["source"],list(providers),master=True)
                status=review_generated(got,row)
                if got.get("master_error"):public["master_error"]=got["master_error"]
                if got.get("attempts"):public["attempts"]=got["attempts"]
        if status=="PASS_PRIVATE_COMPOSITION":status="MASTER_READY"
        if status in ("CACHE_MASTER_READY","MASTER_READY"):report["ready"]+=1
        report["rows"].append({**public,"status":status})
    report["pending"]=[x for x in report["rows"] if x["status"] not in ("CACHE_MASTER_READY","MASTER_READY")]
    report["replan_required"]=bool(report["pending"])
    return report

def from_environment(chosen,*,index=None,allow_new=True):
    root=os.getenv("CORINGA_RECUPERACAO_STORE")
    if not root:return None
    store=J.Store(Path(root))
    approved=allow_new is True and os.getenv("CORINGA_E415_WAN_FREE")=="1"
    coordination=[]
    def providers():
        if os.getenv("CAIXA_TETO_USD")!="0":raise ValueError("E415-WAN-COST")
        from scripts.e412_gpu_voice import other_gpu_active
        try:busy=other_gpu_active()
        except (RuntimeError,ValueError,OSError) as exc:
            coordination.append("GPU_COORDINATION_UNCONFIRMED")
            return []
        coordination.append("GPU_BUSY" if busy else "FREE_GPU_CHECKED")
        return [] if busy else [J.Kaggle()]
    report=process(chosen,store,index=index,provider_factory=providers if approved else None,allow_generation=approved,max_new=1)
    report["coordination"]=coordination
    return report

def audit_only(chosen):
    """Real selected windows, without any provider probe or cache mutation."""
    return {'publish':False,'coverage_credit':False,'cost_usd':0,'new_attempts':0,
            'rows':[{'shot':r['shot'],'key':r['key'],'benefit_s':r['benefit_s'],
                     'status':'ELIGIBLE_NO_GENERATION'} for r in tasks(chosen)]}

