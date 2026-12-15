"""Bounded targeted acquisition after a real canonical failure.
No LLM calls, no fabricated semantic review, no film or publication.
Preserve exact new admitted originals for subsequent review, not just URLs.
"""
import copy,json,os,time,re,stat,zipfile,shutil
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

def restore_targeted(tag,dest):
    """Restore the actual prior recovery, with its archive and every file bound
    to verified hashes. Do not transfer pending material to reviewed coverage."""
    from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,C
    from src.v4.autonomia_e411.admissao import admit
    if not re.fullmatch(r"review-e412-integrated-[1-9][0-9]*-[1-9][0-9]*",tag):raise ValueError("E412-TARGET-RESTORE-TAG")
    client=LeituraExata()
    meta=client.get("/repos/"+C.REPO)
    if meta.get("private") is not True or meta.get("id")!=1454059520:raise ValueError("E412-TARGET-RESTORE-VAULT")
    rel=C.exact_release(tag,C.invoke,time.sleep)
    if rel is None:raise ValueError("E412-TARGET-RESTORE-RELEASE")
    tx=TransporteHistorico(client,rel,tag)
    name="e412-targeted.zip";a=tx.assets[name]
    if not 0<a["size"]<=MAX_TOTAL+30_000_000:raise ValueError("E412-TARGET-RESTORE-SIZE")
    dest=Path(dest);dest.mkdir(parents=True,exist_ok=True)
    archive=dest/"previous.zip";tx.baixar(name,archive)
    if archive.stat().st_size!=a["size"] or "sha256:"+sha(archive)!=a["digest"]:raise ValueError("E412-TARGET-RESTORE-DIGEST")
    return unpack_targeted(archive,dest)

def unpack_targeted(archive,dest):
    from src.v4.autonomia_e411.admissao import admit
    dest=Path(dest)
    with zipfile.ZipFile(archive) as z:
        infos=z.infolist();names=[x.filename for x in infos]
        if len(names)!=len(set(names)) or len(names)>160 or "manifest.json" not in names:raise ValueError("E412-TARGET-ZIP-INDEX")
        if any(stat.S_ISLNK(x.external_attr>>16) or x.flag_bits&1 for x in infos):raise ValueError("E412-TARGET-ZIP-SCOPE")
        if z.getinfo("manifest.json").file_size>2_000_000:raise ValueError("E412-TARGET-ZIP-MANIFEST")
        q=json.loads(z.read("manifest.json"))
        if q.get("schema")!="coringa.e412.targeted_recovery.v1" or q.get("publish") is not False or q.get("coverage_credit") is not False or q.get("semantic_review")!="PENDING":raise ValueError("E412-TARGET-ZIP-SCOPE")
        expected={}
        for row in q["assets"]:
            c=row["candidate"];a=c["aquisicao"];d=a["sha256"];p=c["local_source"]
            if not re.fullmatch(r"admitted/[a-f0-9]{64}\.[a-z0-9]{2,5}",p) or Path(p).stem!=d or not admit(c,a)[0] or row.get("semantic_review")!="PENDING":raise ValueError("E412-TARGET-ZIP-ASSET")
            if p in expected:raise ValueError("E412-TARGET-ZIP-DUPLICATE")
            expected[p]=(d,a["bytes"])
            for sample in row["samples"]:
                p=sample["file"]
                if not re.fullmatch(r"samples/[a-f0-9]{64}-[0-9]+\.jpg",p) or not Path(p).name.startswith(d+"-") or p in expected:raise ValueError("E412-TARGET-ZIP-SAMPLE")
                expected[p]=(sample["sha256"],None)
        dirs={"admitted/","samples/"}
        if set(names)-dirs!=set(expected)|{"manifest.json"}:raise ValueError("E412-TARGET-ZIP-UNEXPECTED")
        if sum(x.file_size for x in infos)>MAX_TOTAL+30_000_000:raise ValueError("E412-TARGET-ZIP-BUDGET")
        for name,(digest,size) in expected.items():
            info=z.getinfo(name)
            if info.file_size<=0 or (size is not None and info.file_size!=size) or (size is None and info.file_size>2_000_000):raise ValueError("E412-TARGET-ZIP-FILE-SIZE")
            p=dest/name;p.parent.mkdir(parents=True,exist_ok=True)
            with z.open(info) as f,p.open("xb") as o:shutil.copyfileobj(f,o,1024*1024)
            if sha(p)!=digest:raise ValueError("E412-TARGET-ZIP-FILE-SHA")
        return q

def pending_tasks(case,missing,prior=None):
    """Do not starve an untouched core or reacquire a case that already has
    pending review assets. A further round requires a real new reason."""
    before={r["unit"]:r for r in (prior or {}).get("tasks",[])}
    return [t for t in tasks(case,missing) if t["unit"] not in before or before[t["unit"]].get("attempts",0)==0 and before[t["unit"]].get("admitted",0)==0]

def acquire_gaps(recovered,review,out,dest,*,factory=None,clock=time.monotonic,prior=None):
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
    if prior is not None:
        if prior.get("case")!=case["id"]:raise ValueError("E412-TARGET-PRIOR-CASE")
        pages.update(x["candidate"].get("pagina") for x in prior["assets"])
    aq.tentados.update({p:{"estado":"PRESERVADO","fonte":"checkpoint"} for p in pages if p})
    original_transport=aq.novo_t if factory is None else None
    deadline=clock()+480
    result={"schema":"coringa.e412.targeted_recovery.v1","case":case["id"],"publish":False,"coverage_credit":False,
            "semantic_review":"PENDING","vision_calls":0,"cost_usd":0,"model":model_info,"tasks":[],"assets":[]}
    if prior is not None:
        result["assets"]=copy.deepcopy(prior["assets"])
        result["tasks"]=copy.deepcopy(prior["tasks"])
        result["prior_preserved"]=len(result["assets"])
    def persist():
        save(dest/"manifest.json",result)
    store=dest/"admitted";store.mkdir(exist_ok=True);samples=dest/"samples";samples.mkdir(exist_ok=True)
    seen=set(m["originals"])|{x["candidate"]["aquisicao"]["sha256"] for x in result["assets"]}
    todo=pending_tasks(case,set(strict.get("missing_core") or []),prior)
    # Reserve a fair share before spending on any one unit. Earlier units
    # cannot consume all the acquisition bytes of later units.
    start_bytes=aq.bytes
    per_unit=max(1,MAX_TOTAL//max(1,len(todo)))
    for task in todo:
        unit_start=aq.bytes
        aq.teto=min(start_bytes+MAX_TOTAL,unit_start+per_unit)
        if factory is None:
            class UnitTransport(AQ.TransporteLimitado):
                def get_file(self,url,hosts,lim,dest,**kw):
                    rem=aq.teto-aq.bytes
                    if rem<=0:raise ValueError("E412-TARGET-UNIT-BYTE-LIMIT")
                    return super().get_file(url,hosts,min(lim,rem),dest,**kw)
            aq.novo_t=lambda:UnitTransport(max_http=60,max_bytes=max(1,min(360_000_000,aq.teto-aq.bytes)),max_wait=15,max_elapsed=120)
        n=task["need"];qs=task["queries"];kind=("video",) if task["motion"] else ("video","foto")
        row={"unit":task["unit"],"need":n["id"],"scope":n["mostrar"],"queries":qs,"facts":task["facts"],
             "motion_required":task["motion"],"attempts":0,"admitted":0,"status":"NO_NEW_ADMITTED_ASSET"}
        result["tasks"]=[r for r in result["tasks"] if r["unit"]!=row["unit"]]
        result["tasks"].append(row);persist()
        if not qs:row["status"]="NO_QUERY";persist();continue
        if clock()>=deadline:row["status"]="DEFERRED_TIME_LIMIT";persist();continue
        if aq.bytes>=aq.teto:row["status"]="DEFERRED_BYTE_LIMIT";persist();continue
        aq.buscar(qs[:2],kind)
        queue=aq.fila(qs,task["motion"])
        if len(queue)<MAX_ATTEMPTS_PER_UNIT and len(qs)>2 and clock()<deadline:
            aq.buscar(qs[2:],kind);queue=aq.fila(qs,task["motion"])
        if not queue:row["status"]="NO_ELIGIBLE_CANDIDATE";persist();continue
        for k in queue[:MAX_ATTEMPTS_PER_UNIT]:
            if row["admitted"]>=MAX_ACCEPTED_PER_UNIT:break
            if clock()>=deadline:
                if not row["admitted"]:row["status"]="DEFERRED_TIME_LIMIT"
                break
            if aq.bytes>=aq.teto:
                if not row["admitted"]:row["status"]="DEFERRED_BYTE_LIMIT"
                break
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
    summary["prior_preserved"]=result.get("prior_preserved",0)
    summary["new_admitted"]=result["admitted"]-summary["prior_preserved"]
    summary["origin_acquisition_attempts"]=result["acquisition"].get("downloads",0)+result["acquisition"].get("downloads_falhos",0)
    summary["catalog_queries"]=result["acquisition"].get("consultas",0)
    print("E412 TARGETED RECOVERY",json.dumps(summary),flush=True)
    return summary
