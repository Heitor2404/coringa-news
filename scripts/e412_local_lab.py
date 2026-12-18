"""Real E412 shadow evaluation on authenticated prior reviews plus new bytes.
All outputs remain diagnostic; no conversion of a small benchmark to trust.
"""
import copy,json,time
from pathlib import Path
from scripts.e411_source_checkpoint import sha
from scripts.e412_integration import save,stage_review_sources
from scripts.e412_resume import recover_report,prior_candidates,alternate_rows,key
from scripts.e411_restore import recover
from scripts.e411_canonical_review import jobs
from scripts.e412_targeted_recovery import restore_targeted
from scripts.e412_local_vision import LocalVision,MODEL,MODEL_SHA,VISION_SHA

PRIOR="review-e412-integrated-49634429732-1"
SOURCE="review-e411-integrated-sources-49576173688-1"

def label(d):
    if d.get("estado")=="PERTINENTE_PRIVADO":return "DIRECT" if d.get("grau_evidencia")=="direta" else "CONTEXT"
    if d.get("estado")=="INSUFICIENTE":return "REJECT"
    return "UNKNOWN"

def select_controls(candidates,needs):
    # Distinct need + exact original. Cover known accepts/rejects, still and
    # motion. These are historic assisted labels, not human ground truth.
    bins={}
    for nid,items in candidates.items():
        for c in items:
            tag=label(c.get("decisao") or {});kind=c["tipo"]
            if tag=="UNKNOWN":continue
            win=(c.get("selecao_janela") or {}).get("source_in_seconds")
            if kind=="video" and win is None:
                w=next((j.get("pacote",{}).get("inicio_s") for j in c.get("janelas",[]) if label(j.get("decisao") or {})==tag),None)
                win=w
            if kind=="video" and win is None:continue
            bins.setdefault((tag,kind),[]).append((nid,c,win,tag))
    ordered=[]
    for k in (("DIRECT","foto"),("REJECT","video"),("CONTEXT","foto"),("REJECT","foto"),("DIRECT","video"),("CONTEXT","video")):
        for row in bins.get(k,[])[:1]:ordered.append(row)
    # A second hard negative is important when available.
    for row in bins.get(("REJECT","video"),[])[1:3]:ordered.append(row)
    return ordered[:8]

def inspect(n,c,start,ask):
    from PIL import Image
    from src.v4.formatos import revisao_documental as R,direcao_eventos as DE,amostragem_documental as AD
    from src.v4 import evidencia_contexto_e407 as CTX
    from scripts.revisao_dirigida_pauta_e409 import revisar_video
    from scripts.qa_documentario_geografia_e219 import frame
    c=copy.deepcopy(c)
    # Remove historical observations before asking the new model. Preserve
    # original source receipt only; never feed the expected verdict.
    for k in ("revisao","decisao","janelas","selecao_janela","visao_lote","exploracao_temporal"):c.pop(k,None)
    a=c["aquisicao"];f=Path(c["local_source"])
    if sha(f)!=a["sha256"]:raise ValueError("E412-LOCAL-ORIGINAL")
    if c["tipo"]=="foto":
        with Image.open(f) as raw:im=raw.convert("RGB");im.thumbnail((1280,1280))
        m={"id":c.get("source_id"),"expected_sha256":a["sha256"],"width":a["width"],"height":a["height"],"duration_s":None,"local_source":str(f)}
        q=R.revisar_foto(m,im,n,ask);c.update(revisao=q,decisao=R.decidir(n,c,q,tipo="foto"))
    else:
        ev={};revisar_video(c,n,a,f,list(start) if isinstance(start,(list,tuple)) else [start],ask,ev,frame,DE,AD,R,CTX)
        for w in c.get("janelas",[]):
            q=w.get("pacote",{}).get("revisao_assistida")
            if q:q["provedor"]="local_qwen3_vl_shadow"
        if not any(w.get("pacote",{}).get("revisao_assistida") for w in c.get("janelas",[])):
            raise ValueError("E412-LOCAL-NO-VALID-VIDEO-REVIEW "+str(ev.get("status")))
    return c

def evaluate(root,modeldir):
    from src.v4.formatos import ponte_cobertura_filme as P
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    out=root/"result";out.mkdir(exist_ok=True)
    state={"publish":False,"coverage_credit":False,"model":MODEL,"model_sha256":MODEL_SHA,"vision_sha256":VISION_SHA,
           "status":"STARTED","cloud_vision_calls":0,"voice":False,"production_authorized":False,"controls":[],"targeted":[]}
    ask=LocalVision(modeldir,out,max_calls=12)
    from scripts.e412_local_vision import PROFILE
    state["profile"]=PROFILE
    state["objective_controls"]=[]
    def persist():save(out/"summary.json",state)
    persist()
    try:
        restored=recover(SOURCE,root/"checkpoint")
        old=recover_report(root/"prior",PRIOR)
        case,tri,rows,blocked=jobs(restored);alts=alternate_rows(restored,case,tri,rows)
        stage_review_sources(restored,root/"review",rows+alts)
        candidates,_,_=prior_candidates(old,case,tri,rows+alts)
        needs=P.necessidades_com_referentes({"triagem":tri},case)
        controls=select_controls(candidates,needs)
        # Retest the three unresolved controls and the earlier direct control;
        # retain the three valid observations in the earlier authenticated archive.
        failed={"2c845381c4ca095383d96e6c1a6820830dd67dda012e03fbc439458b7026a4d1","b2b1bae6970be5e9f6a8694a6d9ce211a509dc7f4f94d66599dc791e98a3cf36","8e2b683bef95ab7c594053495a868c62d0878ab2dcc5e1860c155d16c3784ce1"}
        controls=[r for r in controls if r[1]["aquisicao"]["sha256"] in failed]
        # Add another actual direct positive, if present, rather than simply
        # calibrating a reviewer that rejects everything.
        for nid,items in candidates.items():
            other=next((c for c in items if c["tipo"]=="foto" and label(c.get("decisao") or {})=="DIRECT" and c["aquisicao"]["sha256"] not in failed),None)
            if other:
                controls.append((nid,other,None,"DIRECT"));break
        state["prior_shadow_tag"]="review-e412-local-vision-49642472145-1"
        state["experiment"]="QWEN4B_MATCHED_CONTROLS_PLUS_OBJECTIVE" if PROFILE=="4B" else "BOUNDED_JSON_V2_UNRESOLVED_AND_NEW_POSITIVE"
        if not controls:raise ValueError("E412-LOCAL-NO-CONTROLS")
        targets=restore_targeted(PRIOR,root/"targeted")
        ask.start()
        if PROFILE=="4B":
            from scripts.e412_objective_controls import evaluate_objective
            for control in evaluate_objective(ask,out/"objective"):
                state["objective_controls"].append(control);persist()
                print("E412 LOCAL OBJECTIVE",json.dumps({k:v for k,v in control.items() if k not in ("response","samples")}),flush=True)
        def one(nid,c,start,expected):
            row={"need":nid,"sha256":c["aquisicao"]["sha256"],"source_in":start,"historical_assisted_label":expected,"type":c["tipo"]}
            try:
                r=inspect(needs[nid],c,start,ask);row.update(state="VALID_CANONICAL_FORMAT",local_label=label(r.get("decisao") or {}),candidate=r)
            except Exception as exc:row.update(state="UNRESOLVED",reason=type(exc).__name__+":"+str(exc)[:180])
            print("E412 LOCAL CONTROL",json.dumps({k:v for k,v in row.items() if k!="candidate"},ensure_ascii=False),flush=True)
            return row
        for nid,c,start,expected in controls:
            state["controls"].append(one(nid,c,start,expected));persist()
        for packet in targets["assets"]:
            c=copy.deepcopy(packet["candidate"]);c["local_source"]=str(root/"targeted"/c["local_source"])
            starts=[w["inicio_s"] for w in packet["windows"][:2]] if c["tipo"]=="video" else [None]
            for start in starts:
                if ask.calls>=ask.max_calls:break
                state["targeted"].append(one(packet["need"],c,start,None));persist()
        rows=state["controls"];valid=[r for r in rows if r["state"]=="VALID_CANONICAL_FORMAT"]
        negatives=[r for r in rows if r["historical_assisted_label"]=="REJECT"]
        positives=[r for r in rows if r["historical_assisted_label"]=="DIRECT"]
        false_direct=[r for r in negatives if r.get("local_label")=="DIRECT"]
        state["metrics"]={"controls":len(rows),"valid":len(valid),"agreement":sum(r.get("local_label")==r["historical_assisted_label"] for r in rows),
           "historical_rejects":len(negatives),"false_direct_against_historical":len(false_direct),"historical_direct":len(positives),
           "direct_recovered":sum(r.get("local_label")=="DIRECT" for r in positives),"local_calls":ask.calls}
        state["metrics"]["objective_total"]=len(state["objective_controls"])
        state["metrics"]["objective_pass"]=sum(r.get("pass") is True for r in state["objective_controls"])
        state["status"]="SHADOW_REVIEW_COMPLETE_PENDING_WIDER_VALIDATION"
        # No automatic production activation. A small historical corpus is
        # neither representative nor independently annotated.
    except Exception as exc:
        state.update(status="LOCAL_VALIDATION_FAILED",reason=type(exc).__name__+":"+str(exc)[:250]);persist();raise
    finally:
        ask.close();persist()
        print("E412 LOCAL SUMMARY",json.dumps({k:v for k,v in state.items() if k not in ("controls","targeted","objective_controls")}),flush=True)

if __name__=="__main__":
    import sys
    evaluate(sys.argv[1],sys.argv[2])
