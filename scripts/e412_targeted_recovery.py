"""Bounded targeted acquisition after a real canonical failure.
No LLM calls, no fabricated semantic review, no film or publication.
Preserve exact new admitted originals for subsequent review, not just URLs.
"""
import copy,json,os,time
from pathlib import Path
from scripts.e411_source_checkpoint import read,sha,verify
from scripts.e412_integration import save

MAX_ATTEMPTS_PER_UNIT=4
MAX_ACCEPTED_PER_UNIT=2
MAX_TOTAL=300_000_000

def tasks(case,missing):
    policy=case["editorial_asset_first"];needs={n["id"]:n for n in case["necessidades"]}
    facts={f["id"]:f for f in case["fatos"]}
    for unit in policy["core_units"]:
        if unit not in missing:continue
        ids=[i for i,u in policy["review_units"].items() if u==unit and i in needs]
        if not ids:continue
        ns=[needs[i] for i in ids];n=copy.deepcopy(ns[0])
        q=list(dict.fromkeys(x.strip() for k in ns for x in k.get("consultas_en",[]) if isinstance(x,str) and x.strip()))
        show=n.get("mostrar_en") or ""
        if show and show not in q:q.insert(0,show)
        motion=unit in policy["motion_units"] or n.get("evidencia_visual")=="movimento"
        if motion:n["evidencia_visual"]="movimento"
        yield {"unit":unit,"need":n,"needs":ids,"motion":motion,"queries":q[:4],
               "facts":[facts[x] for x in n["fatos"] if x in facts]}

def acquire_gaps(recovered,review,out,dest,*,factory=None,clock=time.monotonic):
    from src.v4.autonomia_e411 import aquisicao as AQ
    from src.v4.autonomia_e411.admissao import admit
    from PIL import Image
    from scripts.qa_documentario_geografia_e219 import frame
    recovered,review,out,dest=map(Path,(recovered,review,out,dest))
    dest.mkdir(parents=True,exist_ok=True)
    report=read(review/"revisao.json");case=report["case"]
    strict=read(review/"strict-capacity.json")
    if report.get("publish") is not False or strict.get("case")!=case["id"]:raise ValueError("E412-TARGET-SCOPE")
    m=verify(recovered/"selected",recovered/"plano-compositor.json")
    refs=read(recovered/"revisao-dirigida-candidatos.json")
    pages={x["candidato"].get("pagina") for g in refs["necessidades"].values() for x in g["candidatos"] if x["candidato"]["aquisicao"]["sha256"] in m["originals"]}
    policy=case["editorial_asset_first"]
    subject=next(iter(policy.get("subject_queries") or []),case["titulo"])
    if factory is None:
        # Use existing local CLIP only as triage if available. Never use it
        # to assign a canonical verdict. No model/API credentials in this step.
        from src.v4.autonomia_e411 import visao_local as V
        model,model_info=V.carregar()
        aq=AQ.Aquisidor(dest/"work",subject,visao=model,paralelos=1,teto_bytes=MAX_TOTAL)
    else:
        aq=factory(dest/"work",subject);model_info="INJECTED"
    aq.tentados.update({p:{"estado":"PRESERVADO","fonte":"checkpoint"} for p in pages if p})
    deadline=clock()+480
    result={"schema":"coringa.e412.targeted_recovery.v1","case":case["id"],"publish":False,"coverage_credit":False,
            "semantic_review":"PENDING","vision_calls":0,"cost_usd":0,"model":model_info,"tasks":[],"assets":[]}
    def persist():
        save(dest/"manifest.json",result)
    store=dest/"admitted";store.mkdir(exist_ok=True);samples=dest/"samples";samples.mkdir(exist_ok=True)
    seen=set(m["originals"])
    for task in tasks(case,set(strict.get("missing_core") or [])):
        n=task["need"];qs=task["queries"];kind=("video",) if task["motion"] else ("video","foto")
        row={"unit":task["unit"],"need":n["id"],"scope":n["mostrar"],"queries":qs,"facts":task["facts"],
             "motion_required":task["motion"],"attempts":0,"admitted":0,"status":"NO_NEW_ADMITTED_ASSET"}
        result["tasks"].append(row);persist()
        if not qs or clock()>=deadline or aq.bytes>=MAX_TOTAL:
            row["status"]="NO_QUERY_OR_LIMIT";persist();continue
        aq.buscar(qs[:2],kind)
        queue=aq.fila(qs,task["motion"])
        if len(queue)<MAX_ATTEMPTS_PER_UNIT and len(qs)>2 and clock()<deadline:
            aq.buscar(qs[2:],kind);queue=aq.fila(qs,task["motion"])
        for k in queue[:MAX_ATTEMPTS_PER_UNIT]:
            if row["admitted"]>=MAX_ACCEPTED_PER_UNIT or clock()>=deadline or aq.bytes>=MAX_TOTAL:break
            row["attempts"]+=1
            for at in aq.adquirir([k],n):
                candidate=copy.deepcopy(at["candidato"]);a=candidate["aquisicao"];d=a["sha256"]
                if d in seen or not admit(candidate,a)[0]:continue
                raw=Path(candidate["local_source"]).resolve()
                if (dest/"work").resolve() not in raw.parents or not raw.is_file() or sha(raw)!=d or raw.stat().st_size!=a["bytes"]:
                    raise ValueError("E412-TARGET-ORIGINAL")
                # Review packets contain real sampled images, exact times and
                # byte fingerprints. No local score becomes a verdict.
                windows=[{key:v for key,v in j.items() if not key.startswith("_")} for j in at["janelas"] if not task["motion"] or j.get("movimento")]
                if not windows:continue
                new=store/(d+raw.suffix.lower())
                if new.is_symlink():raise ValueError("E412-TARGET-SYMLINK")
                os.link(raw,new)
                candidate["local_source"]=str(new.relative_to(dest))
                packet={"unit":task["unit"],"need":n["id"],"candidate":candidate,"windows":windows,"samples":[],"semantic_review":"PENDING"}
                for j in windows[:2]:
                    if candidate["tipo"]=="foto":
                        with Image.open(new) as img:im=img.convert("RGB");im.thumbnail((960,960))
                        ims=[im];times=[None]
                    else:
                        times=[j["inicio_s"]+j["cap"]*v for v in (.12,.5,.86)]
                        ims=[frame(new,t,width=min(960,max(240,a["width"]))) for t in times]
                    for k2,(im,t) in enumerate(zip(ims,times)):
                        f=samples/(d+"-"+str(len(packet["samples"]))+".jpg");im.save(f,quality=88)
                        packet["samples"].append({"file":str(f.relative_to(dest)),"time_s":t,"sha256":sha(f)})
                seen.add(d);result["assets"].append(packet);row["admitted"]+=1;row["status"]="NEW_BYTES_PENDING_CANONICAL_REVIEW";persist()
        persist()
    result["acquisition"]=aq.resumo()
    result["admitted"]=len(result["assets"])
    result["bytes"]=sum(x["candidate"]["aquisicao"]["bytes"] for x in result["assets"])
    result["status"]="NEW_BYTES_PENDING_CANONICAL_REVIEW" if result["admitted"] else "NO_NEW_ADMITTED_ASSET"
    persist()
    summary={k:result[k] for k in ("status","admitted","bytes","vision_calls","coverage_credit")}
    summary["tasks"]=[{k:x[k] for k in ("unit","attempts","admitted","status")} for x in result["tasks"]]
    print("E412 TARGETED RECOVERY",json.dumps(summary),flush=True)
    return summary
