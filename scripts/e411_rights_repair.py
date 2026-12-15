"""Recover exact original evidence, diagnose rejected plans, and deliver
a limited private excerpt only from individually declared Commons PD/CC0.
No semantic promotion, origin requests, new render, voice, or public delivery.
"""
import json,os,subprocess
from pathlib import Path
from urllib.parse import urlsplit
from fractions import Fraction
from scripts.e411_restore import recover as recover_sources
from scripts.e411_reel_audit import recover as recover_reel,timeline,sources,binding_key
from scripts.e411_private_reel import video_stream
from scripts.e411_source_checkpoint import read,sha,verify
from src.v4.autonomia_e411.admissao import admit

def exact_candidate(refs,scene,shot):
    fid=scene["unidade"].split(":")[0]
    nid="n"+fid[1:]+"_1"
    expected=shot["inicio_na_fonte_s"] or 0.0
    found=[x["candidato"] for x in refs["necessidades"].get(nid,{}).get("candidatos",[])
           if x["candidato"]["aquisicao"]["sha256"]==shot["sha256"] and x["candidato"].get("pagina")==shot.get("pagina")
           and any(abs(v-expected)<.001 for v in x["inicios"])]
    if len(found)!=1:return None
    return found[0]

def delivery_ok(c,asset):
    if not asset or c.get("fonte") not in ("commons","commons_video"):return False
    if asset.get("license") not in ("Public domain","CC0"):return False
    u=urlsplit(c.get("pagina") or "")
    return u.scheme=="https" and u.hostname=="commons.wikimedia.org" and u.path.startswith("/wiki/File:") and bool(c.get("credito"))

def select(rows,max_frames=450):
    # Keep original chronological order and no more than 15 seconds.
    chosen=[];credits=[];n=0
    for r in rows:
        if not r["private_excerpt_eligible"]:continue
        a,b=r["frames"];d=b-a
        if n+d>max_frames:continue
        credit=r["credit"]+" | "+r["license"]+" | "+r["page"]
        cs=credits+([credit] if credit not in credits else [])
        if len("\n".join(cs))>720:continue
        chosen.append(r);credits=cs;n+=d
    return chosen,credits

def encode_excerpt(source,dest,ranges):
    """Select exact nonoverlapping input frame ranges and rebuild integer 30Hz PTS.
    Keep CFR explicit: MP4 muxers otherwise infer a last-sample duration from
    the source time base, and a valid frame count can still have wrong avg FPS.
    """
    if not ranges or any(type(a) is not int or type(b) is not int or a<0 or b<=a for a,b in ranges) or any(b>c for (_,b),(c,_) in zip(ranges,ranges[1:])):
        raise ValueError("E411-EXCERPT-RANGES")
    st,probe=video_stream(source)
    if Fraction(st["avg_frame_rate"])!=30 or any(s["codec_type"]=="audio" for s in probe["streams"]):raise ValueError("E411-EXCERPT-INPUT")
    n=sum(b-a for a,b in ranges)
    expr="+".join(f"between(n\\,{a}\\,{b-1})" for a,b in ranges)
    dest=Path(dest);tmp=dest.with_name(dest.stem+".partial.mp4")
    try:
        subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(source),"-map","0:v:0",
                        "-vf","select="+expr+",settb=1/30,setpts=N","-an","-c:v","libx264",
                        "-preset","fast","-crf","22","-maxrate","4M","-bufsize","8M","-threads","1",
                        "-r","30","-fps_mode","cfr","-enc_time_base","1:30","-video_track_timescale","90000",
                        "-map_metadata","-1","-movflags","+faststart",str(tmp)],check=True,timeout=300)
        v,info=video_stream(tmp,count=True)
        actual={"width":v["width"],"height":v["height"],"fps":v["avg_frame_rate"],"frames":int(v["nb_read_frames"]),"duration_s":float(v["duration"]),"audio":any(s["codec_type"]=="audio" for s in info["streams"])}
        print("E411 EXCERPT PROBE",json.dumps({"expected_frames":n,"actual":actual}),flush=True)
        if (actual["width"],actual["height"])!=(st["width"],st["height"]) or Fraction(actual["fps"])!=30 or actual["frames"]!=n or actual["audio"] or abs(actual["duration_s"]-n/30)>.001:
            raise ValueError("E411-EXCERPT-OUTPUT "+json.dumps(actual))
        tmp.replace(dest)
        return n
    finally:
        tmp.unlink(missing_ok=True)

def prepare(root,source_tag,reel_tag):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    original=recover_sources(source_tag,root/"original")
    restored=recover_reel(reel_tag,root/"reel")
    plan=read(original/"plano-compositor.json");refs=read(original/"revisao-dirigida-candidatos.json")
    m=verify(original/"selected",original/"plano-compositor.json")
    reel=restored/"e411-reel";result=read(reel/"result.json");props=read(reel/"props.json")
    bindings=read(reel/"bindings.json");rows=timeline(result,bindings,props)
    if m["plan_sha256"]!=bindings["plan_sha256"] or sha(reel/"reel-private.mp4")!=result["sha256"]:raise ValueError("E411-REPAIR-BINDING")
    index=read(restored/"e411-review-ready/sample-index.json");samples=sources(restored,index,rows)
    shots=[(s,p) for s in plan["cenas"] for p in s["planos"]]
    if len(shots)!=len(rows):raise ValueError("E411-REPAIR-COUNT")
    decisions=[]
    for (s,p),b in zip(shots,rows):
        if [p["de_q"],p["ate_q"]]!=b["frames"] or s["unidade"]!=b["unit"] or p["sha256"]!=b["source_sha256"]:raise ValueError("E411-REPAIR-PLAN")
        c=exact_candidate(refs,s,p)
        a,reason=admit(c,c["aquisicao"]) if c else (None,"EXACT_CANDIDATE_MISSING")
        if c and c["aquisicao"]["bytes"]!=m["originals"][p["sha256"]]["bytes"]:raise ValueError("E411-REPAIR-SIZE")
        tax=(c or {}).get("recibo_fonte") or {}
        decisions.append({"unit":b["unit"],"shot":b["shot"],"frames":b["frames"],"sha256":b["source_sha256"],
                          "speech":b["speech"],"show":s["mostrar"],"passages":s["passagens"],"central":s["central"],
                          "provider":(c or {}).get("fonte"),"page":(c or {}).get("pagina"),"title":(c or {}).get("titulo"),
                          "description":(c or {}).get("descricao"),"taxon_id":tax.get("taxon_id"),"requested_taxon_id":tax.get("requested_taxon_id"),
                          "license":(a or {}).get("license") or (c or {}).get("licenca"),"credit":(c or {}).get("credito"),
                          "receipt_state":reason or "STRUCTURE_ACCEPTED_RIGHTS_PENDING",
                          "action":"REPLAN_EXACT_FACT_WITH_DIFFERENT_VERIFIED_SOURCE" if reason else "CANONICAL_SEMANTIC_REVIEW_REQUIRED",
                          "private_excerpt_eligible":bool(c and delivery_ok(c,a) and binding_key(b) in samples)})
    blocked=[d for d in decisions if d["receipt_state"]!="STRUCTURE_ACCEPTED_RIGHTS_PENDING"]
    out=root/"output";out.mkdir()
    q={"schema":"coringa.e411.repair.v1","publish":False,"coverage_credit":False,"voice":False,"source_video_sha256":result["sha256"],
       "source_tag":source_tag,"reel_tag":reel_tag,"case":m["case"],"blocked":blocked,"rows":decisions,"excerpt":None}
    def save():(out/"repair.json").write_text(json.dumps(q,ensure_ascii=False,indent=2))
    save()
    print("E411 REPAIR BLOCKERS",json.dumps(blocked,ensure_ascii=False),flush=True)
    chosen,credits=select(decisions)
    if not chosen:
        print("E411 NO_EXCERPT_WITH_DOCUMENTED_PD",flush=True);return
    # Exact source-frame selection. No blocked pixels, no fabricated padding.
    v=out/"excerpt-private.mp4"
    n=encode_excerpt(reel/"reel-private.mp4",v,[tuple(r["frames"]) for r in chosen])
    st,_=video_stream(v)
    if (st["width"],st["height"])!=(1080,1920):raise ValueError("E411-EXCERPT-VERTICAL")
    q["excerpt"]={"sha256":sha(v),"frames":n,"duration_s":n/30,"shots":[r["shot"] for r in chosen],"credits":credits,"scope":"PD_ONLY_PRIVATE_DIAGNOSTIC"}
    save()
    print("E411 EXCERPT READY",json.dumps({k:x for k,x in q["excerpt"].items() if k!="credits"}),flush=True)

def send(out):
    from src.v3 import previa_telegram as T
    from src.v4 import entrega_estado_e405 as EE
    out=Path(out);q=read(out/"repair.json");e=q.get("excerpt")
    if not e:return
    if q.get("publish") is not False or q.get("coverage_credit") is not False or q.get("voice") is not False or e.get("scope")!="PD_ONLY_PRIVATE_DIAGNOSTIC":raise ValueError("E411-EXCERPT-SCOPE")
    v=out/"excerpt-private.mp4";d=sha(v)
    if d!=e["sha256"] or v.stat().st_size>T.LIMITE_MB*1048576:raise ValueError("E411-EXCERPT-SHA-SIZE")
    caption=f"CORINGA EXPLICA · PRÉVIA PRIVADA PARCIAL\nCorais · {e['duration_s']:.1f}s · sem voz\nSomente trechos selecionados; não homologado.\nMontagem/cortes; fontes declaradas PD/CC0:\n"+"\n".join(e["credits"])
    if len(caption)>1000:raise ValueError("E411-EXCERPT-CREDIT-LENGTH")
    if not os.getenv("CORINGA_ORCAMENTO_TOKEN"):raise ValueError("E411-EXCERPT-LEDGER")
    try:chat,_=T.chat_autorizado()
    except Exception:raise RuntimeError("E411-EXCERPT-DESTINO-NAO-CONFIRMADO") from None
    dest=EE.destino_sha(chat);key=EE.chave(d,dest);book=EE.Livro(EE.armazem(out,key),key,d,dest)
    state=book.registrar_intencao()
    if state["estado"] in EE.FINAIS_ENTREGUES:
        receipt=state.get("recibo") or {}
        if receipt.get("video_sha256")!=d or not receipt.get("message_id"):raise ValueError("E411-EXCERPT-RECEIPT")
    else:
        pre={"publicado":False,"publish":False,"coverage_credit":False,"video_sha256":d,"sent_sha256":d,"scope":e["scope"],"duration_s":e["duration_s"]}
        tid=book.iniciar_envio(pre)
        try:
            r=T._api("sendVideo",{"chat_id":chat,"caption":caption,"supports_streaming":"true"},("video",v),retry_ambiguous=False)
            if not isinstance(r,dict) or not r.get("message_id") or not r.get("video") or r.get("animation"):raise ValueError("E411-EXCERPT-NO-RECEIPT")
        except Exception as exc:
            try:book.ambigua(tid,type(exc).__name__)
            except Exception:pass
            raise RuntimeError("E411-EXCERPT-TELEGRAM-UNCONFIRMED") from None
        receipt={**pre,"enviado":True,"message_id":r["message_id"]}
        book.confirmar(tid,r["message_id"],receipt)
    (out/"delivery.json").write_text(json.dumps(receipt,ensure_ascii=False,indent=2))
    print("E411 EXCERPT TELEGRAM CONFIRMADO",flush=True)

if __name__=="__main__":
    import sys
    if sys.argv[1]=="send":send(sys.argv[2])
    else:prepare(Path(sys.argv[3]),sys.argv[1],sys.argv[2])
