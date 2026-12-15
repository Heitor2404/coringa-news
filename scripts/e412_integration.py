"""E412: one exact-source review -> canonical planner -> canonical renderer.
No visual approval by local scores. Free-only accounted review, no narration,
no origin media acquisition. Render only actual reviewed material; a partial
proof is not a 60s documentary. Preserve failure evidence before exit.
"""
import copy,json,math,os,shutil,subprocess,time
from pathlib import Path
from fractions import Fraction
from scripts.e411_source_checkpoint import read,sha,verify
from scripts.e411_private_reel import video_stream

BOOK="e412-corais-integracao-20261215"
LIMIT=32

def save(path,data):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    Path(path).write_text(json.dumps(data,ensure_ascii=False,indent=2,default=str))

def stage_review_sources(root,out,rows):
    manifest=verify(root/"selected",root/"plano-compositor.json")
    stage=out/"originais";stage.mkdir(parents=True,exist_ok=True)
    rel=stage.resolve().relative_to(Path.cwd().resolve())
    if rel.parts[:1]!=("stage_documental",):raise ValueError("E412-STAGE-SCOPE")
    for row in rows:
        c=row["candidate"];a=c["aquisicao"];d=a["sha256"];record=manifest["originals"][d]
        suffix=Path(record["original_name"]).suffix.lower()
        if suffix not in (".jpg",".jpeg",".png",".webp",".mp4",".webm",".mov",".mkv",".ogv",".m4v"):raise ValueError("E412-SOURCE-FORMAT")
        dst=stage/(d+suffix);src=root/"selected"/d
        if dst.is_symlink():raise ValueError("E412-STAGE-SYMLINK")
        if not dst.exists():
            try:os.link(src,dst)
            except OSError:shutil.copyfile(src,dst)
        if dst.stat().st_size!=record["bytes"] or sha(dst)!=d:raise ValueError("E412-STAGE-SHA")
        c["local_source"]=str(rel/dst.name)

def authorize():
    from src import caixa
    from src.v4 import orcamento_visao as O
    if caixa.faturamento("gemini")!="cota" or not os.getenv("CORINGA_ORCAMENTO_TOKEN"):
        raise ValueError("E412-FREE-ONLY-RESOURCE")
    # Authorization from the owner: execute the consolidated audit corrections now,
    # single recovered case, no paid calls. Local and durable logical cap.
    def init(lv):
        if lv is not None:
            if lv.get("teto_usd")!=0 or lv.get("limite_logico")!=LIMIT or lv.get("max_operacoes_por_chamada")!=1 or lv.get("politica")!="CONTABILIZACAO_SEM_COTA":raise ValueError("E412-BOOK-SCOPE")
            return None,"EXISTING"
        return {"autorizacao":BOOK,"limite_logico":LIMIT,"limite_operacoes":LIMIT,"max_operacoes_por_chamada":1,
                "teto_usd":0,"criado_em":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),"eventos":[],
                "politica":"CONTABILIZACAO_SEM_COTA","autorizacao_titular":"Heitor 2026-12-15: executar E412 em conjunto, US$0, corais, sem nova voz"},"CREATED"
    O.armazem_padrao(BOOK).aplicar(init)
    os.environ["CORINGA_AUTORIZACAO_VISAO"]=BOOK
    balance=O.saldo(BOOK)
    if balance["reservas_nao_liquidadas"]:raise ValueError("E412-BOOK-UNSETTLED")
    return max(0,min(LIMIT-balance["logicas_consumidas"],LIMIT-balance["operacoes_consumidas"]))

def frames_for(case,chosen):
    """Estimated silent proof only. Respect each canonical reviewed window."""
    cursor=0;ends=[]
    for ch in case["chapters"]:
        # use whole reviewed windows for silent review, not simulated voice timing
        n=sum(math.floor(chosen[i]["cap"]*30+1e-6) for i in ch["needs"])
        if n<=0:raise ValueError("E412-EMPTY-CHAPTER")
        cursor+=n;ends.append(cursor)
    return ends

def partial(case,chosen,limit=540):
    """Only complete reviewed chapters, in order. Never fill a missing fact with
    a thematic visual or re-label the clip as a full documentary."""
    c=copy.deepcopy(case);chapters=[];ids=set();q=0
    for ch in c["chapters"]:
        if not ch["needs"] or not all(i in chosen for i in ch["needs"]):continue
        if any(chosen[i]["kind"] not in ("photo","video") for i in ch["needs"]):continue
        n=sum(math.floor(chosen[i]["cap"]*30+1e-6) for i in ch["needs"])
        if q+n>limit:continue
        chapters.append(ch);ids.update(ch["needs"]);q+=n
    c["chapters"]=chapters;c["necessidades"]=[n for n in c["necessidades"] if n["id"] in ids]
    fids={f for n in c["necessidades"] for f in n["fatos"]}
    c["fatos"]=[f for f in c["fatos"] if f["id"] in fids]
    c["atlas_reviews"]=[]
    c.pop("editorial_asset_first",None)
    return c,{i:chosen[i] for i in ids}

def compile_render(review,out):
    from src.v4.formatos import ponte_cobertura_filme as P, filme_editorial as F
    from src.v4.formatos.plano_adaptativo_e405 import choose
    report=read(review/"revisao.json");case=report["case"]
    _,c,chosen,gate,editorial=choose(report,case,P.preparar_cobertura)
    save(out/"strict-gate.json",gate);save(out/"editorial.json",editorial)
    full=bool(gate.get("pronto_para_tts") and c.get("chapters") and all(i in chosen for ch in c["chapters"] for i in ch["needs"]))
    if not full:
        # The canonical bridge still supplies the only eligible choices.
        # Partial proof can omit unresolved chapters, never claim the hook passed.
        eligible,diagnostic=P.preparar_cobertura(report,case)
        save(out/"partial-gate.json",diagnostic)
        c,chosen=partial(case,eligible)
    if not c.get("chapters"):
        return {"status":"BLOCKED_NO_CANONICAL_REVIEWED_CHAPTER","publish":False,"coverage_credit":False}
    ends=frames_for(c,chosen)
    if full and ends[-1]<1800:raise ValueError("E412-FULL-BELOW-60")
    plan=P.plano(c,chosen,ends)
    save(out/"plano.json",plan)
    def no_download(*args,**kwargs):raise ValueError("E412-ORIGIN-DOWNLOAD-FORBIDDEN")
    F.preparar(plan,out,Path("motor4/remotion/public"),downloader=no_download,fragmento_misto=not full)
    props=read(out/"props.json")
    props["documentary_hide_closed_captions"]=True
    save(out/"props.json",props)
    # Exact canonical renderer, not the old integral-only diagnostic adapter.
    video=out/"candidate.mp4";n=round(props["duracao"]*30)
    subprocess.run(["npx","--no-install","remotion","render","remotion/src/index.ts","FilmeEditorial",str(video.resolve()),
        "--props="+str((out/"props.json").resolve()),"--frames=0-"+str(n-1),"--codec=h264","--crf=21","--concurrency=2",
        "--public-dir=remotion/public","--log=error"],cwd="motor4",check=True,timeout=1200)
    v,q=video_stream(video,count=True)
    if (v["width"],v["height"],Fraction(v["avg_frame_rate"]),int(v["nb_read_frames"]))!=(1080,1920,Fraction(30),n) or any(s["codec_type"]=="audio" for s in q["streams"]):raise ValueError("E412-VIDEO-CONTRACT")
    from scripts.e411_silent_reflow import sample_reel
    from PIL import Image,ImageDraw
    samples=[min(n-1,round((s["start"]+s["end"])*15)) for s in props["shots"]]
    ims=sample_reel(video,samples,out/"frames")
    sheet=Image.new("RGB",(270*min(5,len(samples)),510*math.ceil(len(samples)/5)),(18,18,18));d=ImageDraw.Draw(sheet)
    for j,(s,k) in enumerate(zip(props["shots"],samples)):
        x=(j%5)*270;y=(j//5)*510;d.text((x+5,y+5),s["id"],fill="white");sheet.paste(ims[k],(x,y+25))
    sheet.save(out/"contact.jpg",quality=90)
    return {"status":"CANONICAL_SILENT_FULL_PENDING_ART_APPROVAL" if full else "CANONICAL_SILENT_PARTIAL_PENDING_ART_APPROVAL",
            "publish":False,"coverage_credit":False,"voice":False,"duration_s":n/30,"frames":n,"video_sha256":sha(video),
            "props_sha256":sha(out/"props.json"),"plan_sha256":sha(out/"plano.json"),"review_sha256":sha(review/"revisao.json"),
            "shots":len(props["shots"]),"human_approval":"PENDING","rights":"PENDING","artistic_review":"PENDING"}

def run(root):
    from scripts.e411_restore import recover
    from scripts.e411_canonical_review import execute
    from scripts.qa_pixels_finais_e405 import accounted_ask
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    out=root/"result";out.mkdir(exist_ok=True);review=root/"review"
    state={"status":"STARTED","publish":False,"coverage_credit":False,"voice":False,"origin_requests":0,"cost_usd":0}
    try:
        recovered=recover("review-e411-integrated-sources-49576173688-1",root/"checkpoint")
        budget=authorize()
        if not budget:raise ValueError("E412-BOOK-CAP-EXHAUSTED")
        state["canonical_review"]=execute(recovered,review,ask=accounted_ask,max_calls=budget)
        save(out/"summary.json",state)
        state.update(compile_render(review,out))
    except Exception as exc:
        state.update(status="BLOCKED",reason=type(exc).__name__+":"+str(exc)[:1000])
        save(out/"summary.json",state);print("E412 RESULT",json.dumps(state,ensure_ascii=False),flush=True)
        raise
    save(out/"summary.json",state);print("E412 RESULT",json.dumps(state,ensure_ascii=False),flush=True)
    if state["status"].startswith("BLOCKED"):raise SystemExit(1)

if __name__=="__main__":
    import sys
    run(Path(sys.argv[1]))
