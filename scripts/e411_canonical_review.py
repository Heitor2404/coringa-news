"""E411 -> canonical visual review and strict planner, using recovered bytes.

This module does not call any model by itself. The caller supplies an authorized
accounted reviewer, or prepares a no-call dossier. Exact-source binding is
required before preparing/reviewing any candidate. No approval via local scores.
"""
import copy
import subprocess
import json
from pathlib import Path
from scripts.e411_source_checkpoint import verify,read,sha
from scripts.e411_art_handoff import audit
from scripts.e411_art_review_queue import packet

def jobs(root):
    root=Path(root)
    plan,acq,brief,refs=[read(root/name) for name in ("plano-compositor.json","aquisicao.json","brief.json","revisao-dirigida-candidatos.json")]
    m=verify(root/"selected",root/"plano-compositor.json")
    hand=audit(plan,acq);hand["case"]=plan["caso"]
    q=packet(plan,acq,brief,refs,hand)
    case=brief["caso"]
    from src.v4.formatos import diretor_visual_e202 as D, ponte_cobertura_filme as P, asset_first_e405 as AF
    tri=D.triagem_documental(case["necessidades"],case["fatos"],progressivo=True)
    for n in tri:n.update(exigir_evidencia_direta=True,exigir_legibilidade=True,preferir_imersao_vertical=True)
    AF.bind_director_scope(case,tri)
    needs=P.necessidades_com_referentes({"case":case,"triagem":tri},case)
    prepared={};blocked=[]
    for job in q["jobs"]:
        if job["kind"] not in ("photo","video"):continue
        d,nid=job.get("sha256"),job.get("need")
        if (job["action"] not in ("REVIEW_CANONICAL_PIXELS_AND_RIGHTS","REVIEW_CENTRAL_CONTEXT_ONLY")
                or d not in m["originals"] or nid not in needs):
            blocked.append({"unit":job["unit"],"reason":"RECOVERY_OR_BINDING_PENDING"});continue
        # Use the exact candidate receipt selected for this need. A candidate
        # with same bytes but a different source page is not silently substituted.
        p=next(x for scene in plan["cenas"] if scene["unidade"]==job["unit"] for x in scene["planos"] if
               x["de_q"]==job["frames"][0] and x["ate_q"]==job["frames"][1])
        matches=[x["candidato"] for x in refs["necessidades"][nid]["candidatos"] if
                  x["candidato"]["aquisicao"]["sha256"]==d and x["candidato"].get("pagina")==p.get("pagina")
                  and any(abs(v-(job["source_offset_s"] or 0))<.001 for v in x["inicios"])]
        if not matches:
            blocked.append({"unit":job["unit"],"reason":"EXACT_CANDIDATE_MISSING"});continue
        c=copy.deepcopy(matches[0]);meta=c["aquisicao"];source=root/"selected"/d
        if meta["bytes"]!=source.stat().st_size or sha(source)!=d:
            raise ValueError("E411-CANONICAL-SOURCE-BYTES")
        c["local_source"]=str(source.resolve())
        if not P.licenca_documental(c,meta):
            blocked.append({"unit":job["unit"],"reason":"CANONICAL_RIGHTS_RECEIPT_PENDING"});continue
        key=(nid,d,c.get("pagina"),job["kind"])
        if key not in prepared:
            prepared[key]={"need":needs[nid],"candidate":c,"kind":job["kind"],"starts":[],"uses":[]}
        row=prepared[key]
        start=job["source_offset_s"]
        if start is not None and start not in row["starts"]:row["starts"].append(start)
        row["uses"].append({"unit":job["unit"],"frames":job["frames"],"central":job["central"],
                            "source_offset_s":start,"speech":job["speech"]})
    ordered=sorted(prepared.values(),key=lambda r:(not any(u["central"] for u in r["uses"]),r["uses"][0]["frames"][0]))
    return case,tri,ordered,blocked

def execute(root,out,*,ask,max_calls,previous=None,recover_alternatives=False,replay_only=False):
    """An explicitly injected, budget-accounted reviewer only. Never open books,
    call a provider directly, or treat absent/exhausted review as approval."""
    if not callable(ask) or type(max_calls) is not int or max_calls<0 or (max_calls==0 and not replay_only):raise ValueError("E411-CANONICAL-AUTHORIZED-REVIEWER")
    from PIL import Image
    from scripts.revisao_dirigida_pauta_e409 import revisar_video,relatorio
    from scripts.qa_documentario_geografia_e219 import frame
    from src.v4.formatos import revisao_documental as R, direcao_eventos as DE, amostragem_documental as AD
    from src.v4 import evidencia_contexto_e407 as CTX
    from src.v4.formatos import ponte_cobertura_filme as P
    from src.v4.formatos.plano_adaptativo_e405 import choose
    case,tri,rows,blocked=jobs(root)
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    # Canonical bridge requires a relative stage_documental path and real container suffix.
    # The original checkpoint deliberately stores files without suffixes.
    from scripts.e412_integration import stage_review_sources
    from scripts.e412_resume import prior_candidates,alternate_rows,resume_order
    alternatives=alternate_rows(Path(root),case,tri,rows) if recover_alternatives else []
    stage_review_sources(Path(root),out,rows+alternatives)
    cands,covered,events=prior_candidates(previous,case,tri,rows+alternatives)
    reused=len([e for e in events if e["state"]=="REUSED_EXACT_REVIEW"])
    rows=resume_order(rows,alternatives,covered)
    print("E412 RESUME",json.dumps({"reused":reused,"alternative_requests":len(alternatives),"pending_requests":len(rows)}),flush=True)
    calls=0;stopped=bool(replay_only);stop_reason="NO_NEW_REVIEW_AUTHORIZED" if replay_only else None
    def review(prompt,images):
        nonlocal calls,stopped,stop_reason
        if stopped or calls>=max_calls:raise ValueError("E411-CANONICAL-CALL-LIMIT")
        calls+=1
        try:return ask(prompt,images)
        except Exception as exc:
            stopped=True
            from scripts.e412_integration import failure_kind
            stop_reason=failure_kind(exc)
            if str(exc)=="E412-REVIEW-PROVIDER-OR-AUTHORIZED-OPERATIONS-UNAVAILABLE":stop_reason="PROVIDER_ROUTES_OR_AUTHORIZED_OPERATIONS_EXHAUSTED"
            print('E412 CANONICAL STOP',json.dumps({'reason':stop_reason,'calls':calls}),flush=True)
            raise
    def persist():
        (out/"review-events.json").write_text(json.dumps({"publish":False,"case":case["id"],"calls":calls,
            "events":events,"blocked":blocked,"provider_stopped":stopped,"stop_reason":stop_reason,"coverage_credit":False},ensure_ascii=False,indent=2))
        return relatorio(case,tri,cands,out)
    for row in rows:
        n,c=row["need"],row["candidate"];nid=n["id"];meta=c["aquisicao"];f=Path(c["local_source"])
        if stopped or calls>=max_calls:
            events.append({"need":nid,"state":"REVIEW_NOT_ATTEMPTED"});continue
        ev={"need":nid,"sha256":meta["sha256"]}
        try:
            if row["kind"]=="photo":
                with Image.open(f) as raw:
                    im=raw.convert("RGB");im.thumbnail((1280,1280))
                media={"id":c.get("source_id"),"expected_sha256":meta["sha256"],"width":meta["width"],
                    "height":meta["height"],"duration_s":None,"local_source":str(f)}
                q=R.revisar_foto(media,im,n,review)
                c.update(revisao=q,decisao=R.decidir(n,c,q,tipo="foto"))
                ev["state"]=c["decisao"]["estado"]
            else:
                # Existing canonical path reviews <=3 noninvented starting
                # windows per candidate. Additional batches retain their own
                # decisions, not an implicit extension of an earlier review.
                for i in range(0,len(row["starts"]),3):
                    if stopped or calls>=max_calls:break
                    candidate=copy.deepcopy(c)
                    v={}
                    revisar_video(candidate,n,meta,f,row["starts"][i:i+3],review,v,frame,DE,AD,R,CTX)
                    cands.setdefault(nid,[]).append(candidate)
                    ev.setdefault("batches",[]).append(v)
                ev["state"]="WINDOW_BATCHES_REVIEWED" if ev.get("batches") else "REVIEW_NOT_ATTEMPTED"
                c=None
        except (Exception) as exc:
            ev.update(state="REVIEW_FAILED",error=type(exc).__name__+":"+str(exc)[:180])
        if c is not None:cands.setdefault(nid,[]).append(c)
        ev['decisions']=[{'state':(x.get('decisao') or {}).get('estado'),'reason':(x.get('decisao') or {}).get('motivo')} for x in cands.get(nid,[]) if x.get('aquisicao',{}).get('sha256')==meta['sha256']]
        print('E412 REVIEW DECISION',json.dumps({'need':nid,'sha256':meta['sha256'],'state':ev['state'],'decisions':ev['decisions']},ensure_ascii=False),flush=True)
        events.append(ev);persist()
    report=persist()
    # Same asset-first solver, not estimated duration from E411. An empty
    # candidate set must remain blocked; no voice is requested here.
    _,_,_,gate,editorial=choose(report,case,P.preparar_cobertura)
    (out/'canonical-gate.json').write_text(json.dumps(gate,ensure_ascii=False,indent=2,default=str))
    result={"case":case["id"],"publish":False,"calls":calls,"capacity_s":gate.get("capacidade_s"),
            "feasible_s":editorial.get("feasible_capacity_s"),"missing_core":editorial.get("missing_core_units"),
            "reason":gate.get("motivo"),"reused_reviews":reused,"new_alternative_requests":len(alternatives),"provider_stopped":stopped,"stop_reason":stop_reason,"voice_release":False,"human_approval":"PENDING"}
    (out/"strict-capacity.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
    return result

def dossier(root,out):
    """No-call preparation; all unresolved scopes stay explicit."""
    case,tri,rows,blocked=jobs(root)
    q={"case":case["id"],"publish":False,"coverage_credit":False,"review_state":"PENDING_AUTHORIZED_REVIEW",
       "requests":[{"need":r["need"],"candidate":r["candidate"],"kind":r["kind"],
                    "starts":r["starts"],"uses":r["uses"]} for r in rows],"blocked":blocked}
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    (out/"review-ready.json").write_text(json.dumps(q,ensure_ascii=False,indent=2))
    from PIL import Image,ImageOps,ImageDraw
    from scripts.qa_documentario_geografia_e219 import frame
    import hashlib
    samples=out/"samples";samples.mkdir(exist_ok=True)
    index=[];errors=[]
    for i,r in enumerate(rows):
        c=r["candidate"];f=Path(c["local_source"]);meta=c["aquisicao"]
        for j,u in enumerate(r["uses"]):
            try:
                if r["kind"]=="photo":
                    with Image.open(f) as raw:
                        im=ImageOps.exif_transpose(raw).convert("RGB");im.thumbnail((1280,1280))
                    ims=[im];times=[None]
                else:
                    start=u["source_offset_s"];span=(u["frames"][1]-u["frames"][0])/30
                    if start is None or start+span>meta["duration_s"]+.001:raise ValueError("E411-SAMPLE-WINDOW")
                    times=[start+span*k for k in (.12,.5,.86)]
                    ims=[frame(f,t,width=min(960,max(240,meta["width"]))) for t in times]
                info=[]
                for k,(im,t) in enumerate(zip(ims,times)):
                    file=samples/f"{i:03d}-{j:02d}-{k}.png";im.save(file)
                    info.append({"file":file.name,"source_time_s":t,"sha256":sha(file),
                                 "decoded_pixels_sha256":hashlib.sha256(im.tobytes()).hexdigest(),"dimensions":list(im.size)})
                index.append({"need":r["need"]["id"],"source_sha256":meta["sha256"],"unit":u["unit"],
                              "speech":u["speech"],"frames":u["frames"],"samples":info,"review":"PENDING"})
            except (ValueError,RuntimeError,OSError,KeyError,TypeError,subprocess.SubprocessError) as e:
                errors.append({"need":r["need"]["id"],"unit":u["unit"],"error":str(e)[:180]})
    (out/"sample-index.json").write_text(json.dumps({"publish":False,"coverage_credit":False,"rows":index,"errors":errors},ensure_ascii=False,indent=2))
    print("E411 CANONICAL SAMPLES",json.dumps({"uses":len(index),"errors":len(errors),"images":sum(len(x["samples"]) for x in index)}),flush=True)
    print("E411 CANONICAL PREPARED",json.dumps({"case":case["id"],"groups":len(rows),"blocked":len(blocked),"coverage_credit":False}),flush=True)
    return q

if __name__=="__main__":
    import sys
    dossier(Path(sys.argv[1]),Path(sys.argv[2]))
