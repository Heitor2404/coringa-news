"""E412 resume: exact private review archive and recovered alternative queue.
Never transfer a verdict to a new fact. Candidate metadata ranks NEW requests only.
"""
import copy,json,re,zipfile,time
from pathlib import Path
from scripts.e411_source_checkpoint import sha,read,verify

PRIOR="review-e412-integrated-49624151659-1"
MAX=40_000_000

def recover_report(out,tag=PRIOR):
    if not re.fullmatch(r"review-e412-integrated-[1-9][0-9]*-[1-9][0-9]*",tag):raise ValueError("E412-RESUME-TAG")
    from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,C
    client=LeituraExata()
    meta=client.get("/repos/"+C.REPO)
    if meta.get("private") is not True or meta.get("id")!=1454059520:raise ValueError("E412-RESUME-VAULT")
    rel=C.exact_release(tag,C.invoke,time.sleep)
    if rel is None:raise ValueError("E412-RESUME-RELEASE")
    t=TransporteHistorico(client,rel,tag)
    name="e412-integrated.zip";a=t.assets[name]
    if not 0<a["size"]<=MAX:raise ValueError("E412-RESUME-ARCHIVE-SIZE")
    out=Path(out);out.mkdir(parents=True,exist_ok=True);p=out/name
    t.baixar(name,p)
    if p.stat().st_size!=a["size"] or "sha256:"+sha(p)!=a["digest"]:raise ValueError("E412-RESUME-DIGEST")
    with zipfile.ZipFile(p) as z:
        n="review/revisao.json"
        if z.namelist().count(n)!=1 or not 0<z.getinfo(n).file_size<=MAX:raise ValueError("E412-RESUME-REPORT")
        report=json.loads(z.read(n))
        cache_name="result/request-cache.json"
        if cache_name in z.namelist():
            if z.namelist().count(cache_name)!=1 or not 0<z.getinfo(cache_name).file_size<=MAX:raise ValueError("E412-RESUME-CACHE")
            (out/"request-cache.json").write_bytes(z.read(cache_name))
    if report.get("publish") is not False:raise ValueError("E412-RESUME-PUBLISH")
    return report

def key(c):
    return ((c.get("aquisicao") or {}).get("sha256"),c.get("pagina"),c.get("tipo"))

def prior_candidates(report,case,tri,rows):
    """Same report/need scope, same media receipt, same hash, same window.
    A previously rejected valid sample is useful too: do not spend again on it.
    """
    if report is None:return {},{},[]
    from PIL import Image
    from src.v4.formatos import ponte_cobertura_filme as P,revisao_documental as R,reuso_documental as RE
    if report.get("publish") is not False or report.get("case")!=case or report.get("triagem")!=tri:
        raise ValueError("E412-RESUME-CASE-OR-NEED-DIVERGENCE")
    by={(r["need"]["id"],key(r["candidate"])):r for r in rows}
    result={};covered={};events=[]
    for rr in report.get("cobertura",[]):
        nid=rr.get("necessidade_id")
        for rnd in rr.get("rodadas",[]):
            for old in rnd.get("pesquisa",{}).get("candidatos",[]):
                row=by.get((nid,key(old)))
                if row is None:continue
                base=row["candidate"];n=row["need"];d=key(base)[0]
                if old.get("aquisicao")!=base.get("aquisicao") or not P.licenca_documental(base,base["aquisicao"]):continue
                c=copy.deepcopy(old);c["local_source"]=base["local_source"]
                if sha(c["local_source"])!=d:raise ValueError("E412-RESUME-ORIGINAL")
                decision=c.get("decisao") or {};starts=set()
                if row["kind"]=="photo":
                    q=c.get("revisao") or {}
                    if q.get("mostrar")!=n["mostrar"] or q.get("necessidade_id")!=nid or q.get("sha256_origem")!=d or q.get("publicar") is not False:continue
                    with Image.open(c["local_source"]) as im:
                        if RE.reproduzir_amostra_foto(im.convert("RGB"),q) is None:continue
                    fresh=R.decidir(n,c,q,tipo="foto")
                    if fresh!=decision:continue
                    starts={0.0}
                else:
                    valid=[]
                    for window in c.get("janelas") or []:
                        pk=window.get("pacote") or {};q=pk.get("revisao_assistida") or {};wd=window.get("decisao") or {}
                        if (pk.get("sha256_origem")!=d or pk.get("necessidade")!=n["mostrar"] or pk.get("fato_id")!=n["fatos"][0] or pk.get("publicar") is not False
                            or q.get("sha256_origem")!=d or q.get("necessidade_id")!=nid or q.get("revisao_id")!=pk.get("revisao_id")):continue
                        if not any(abs(pk.get("inicio_s",-999)-v)<.001 for v in row["starts"]):continue
                        fresh=R.decidir(n,c,q,tipo="video")
                        if fresh!=wd:continue
                        valid.append(window);starts.add(pk["inicio_s"])
                    if not valid:continue
                    c["janelas"]=valid
                if decision.get("estado")=="PERTINENTE_PRIVADO" and not P.revalidar_reserva(n,c):
                    events.append({"need":nid,"sha256":d,"state":"PRIOR_POSITIVE_REVALIDATION_FAILED"});continue
                result.setdefault(nid,[]).append(c)
                covered.setdefault((nid,key(base)),set()).update(starts)
                events.append({"need":nid,"sha256":d,"state":"REUSED_EXACT_REVIEW","decision":decision.get("estado"),"reason":decision.get("motivo"),"starts":sorted(starts)})
    return result,covered,events

def terms(s):
    return set(re.findall(r"[a-z0-9]{3,}",str(s or "").lower()))-{"show","showing","real","record","video","photo","image","from","with","the","and","that","mostrar","registro","como","alternativa"}

def alternate_rows(root,case,tri,rows,*,per_core=2):
    """Rank alternative uses of already acquired originals only. Every new
    need/asset/window requires its own canonical review; no metadata credit.
    """
    from src.v4.formatos import ponte_cobertura_filme as P
    from src.v4.autonomia_e411.admissao import admit
    m=verify(root/"selected",root/"plano-compositor.json")
    refs=read(root/"revisao-dirigida-candidatos.json")
    acq=read(root/"aquisicao.json")
    windows={x["sha256"]:x.get("janelas",[]) for x in acq.get("originais",[])}
    needmap=P.necessidades_com_referentes({"triagem":tri},case)
    policy=case["editorial_asset_first"];mapping=policy["review_units"];core=set(policy["core_units"])
    orig={}
    candidates=[item["candidato"] for group in refs["necessidades"].values() for item in group["candidatos"]]
    portfolio=root/"portfolio-revisavel-e412.json"
    if "portfolio_sha256" in m:
        candidates.extend(a["candidate"] for a in read(portfolio)["assets"])
    for c in candidates:
        d=c["aquisicao"]["sha256"]
        if d in m["originals"] and admit(c,c["aquisicao"])[0] and P.licenca_documental(c,c["aquisicao"]):
            orig.setdefault(key(c),copy.deepcopy(c))
    existing={(r["need"]["id"],key(r["candidate"])) for r in rows}
    out=[]
    for unit in policy["core_units"]:
        opts=[]
        for nid,u in mapping.items():
            if u!=unit or nid not in needmap:continue
            n=needmap[nid];q=terms(n["mostrar"])
            queries=(n.get("pesquisa") or {}).get("consultas_en") or []
            for k,c in orig.items():
                if (nid,k) in existing:continue
                d=k[0];kind="video" if c["tipo"]=="video" else "photo"
                if n.get("evidencia_visual")=="movimento" and kind!="video":continue
                title=terms(c.get("titulo"))
                desc=terms(c.get("descricao"))
                score=3*len(q&title)+len(q&desc)+max([len(terms(x)&title)*2 for x in queries] or [0])
                if score<3:continue
                starts=[]
                if kind=="video":
                    js=[j for j in windows.get(d,[]) if type(j.get("inicio_s")) in (int,float) and (n.get("evidencia_visual")!="movimento" or j.get("movimento")) and j.get("cap",0)>=1.4]
                    starts=[j["inicio_s"] for j in js[:2]]
                    if not starts:continue
                c=copy.deepcopy(c)
                c["local_source"]=str((root/"selected"/d).resolve())
                opts.append((score,nid,d,{"need":n,"candidate":c,"kind":kind,"starts":starts,
                    "uses":[{"unit":unit,"central":True,"frames":[0,0],"source_offset_s":None,"speech":""}],"new_alternative":True}))
        seen=set()
        for _,nid,d,row in sorted(opts,key=lambda x:(-x[0],x[1],x[2])):
            if d in seen:continue
            seen.add(d);existing.add((nid,key(row["candidate"])));out.append(row)
            if len(seen)>=per_core:break
    return out

def resume_order(rows,alternatives,covered):
    """Revisit central gaps before spending on optional context; skip exact
    reviewed negative and positive samples, but preserve failed format requests."""
    out=[]
    for row in [r for r in rows if any(u["central"] for u in r["uses"])]+alternatives+[r for r in rows if not any(u["central"] for u in r["uses"])]:
        done=covered.get((row["need"]["id"],key(row["candidate"])),set())
        if row["kind"]=="photo":
            if 0.0 in done:continue
        else:
            row={**row,"starts":[a for a in row["starts"] if not any(abs(a-v)<.001 for v in done)]}
            if not row["starts"]:continue
        out.append(row)
    return out
