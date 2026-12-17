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

def failure_kind(exc):
    """Report actionable failure classes, never credentials or raw provider payloads."""
    m=str(exc).lower()
    if type(exc).__name__ in ("OperacaoNegada","SaldoEsgotado"):return "BUDGET_OR_POLICY"
    if "429" in m or "resource_exhausted" in m:return "QUOTA"
    if "503" in m or "unavailable" in m or "overloaded" in m or "500" in m:return "PROVIDER_OVERLOAD"
    if "504" in m or "deadline" in m or "timeout" in m:return "PROVIDER_TIMEOUT"
    if "404" in m or "not_found" in m:return "MODEL_UNAVAILABLE"
    if "gemini indisponível: none" in m:return "ROUTE_UNAVAILABLE"
    return "OTHER"

class AccountedRoutes:
    """Retry only different configured routes, each with its own one-operation
    reservation in the SAME book. No reset, no wider limits, no paid fallback.
    Stop after at most four distinct failures for a request. Persist the
    actual route outcome so provider failure is never mislabeled as missing media.
    """
    RETRY={"QUOTA","PROVIDER_OVERLOAD","PROVIDER_TIMEOUT","MODEL_UNAVAILABLE","ROUTE_UNAVAILABLE"}
    def __init__(self,routes,ask,remaining,events_path):
        self.routes=list(dict.fromkeys(routes));self.ask=ask;self.remaining=remaining
        self.events_path=events_path;self.events=[];self.failed=set()
    def __call__(self,prompt,images):
        tries=0
        for route in self.routes:
            if route in self.failed:continue
            if tries>=4 or self.remaining()<=0:break
            tries+=1
            ev={"key_slot":route[0]+1,"model":route[1]}
            try:
                result=self.ask(prompt,images,rota=route)
            except Exception as exc:
                ev.update(status="FAILED",reason=failure_kind(exc))
                self.events.append(ev);save(self.events_path,{"publish":False,"events":self.events})
                print("E412 REVIEW ROUTE",json.dumps(ev),flush=True)
                if ev["reason"] not in self.RETRY:raise
                self.failed.add(route)
                # Provider overload is model-wide; don't retry the same
                # overloaded model using another configured credential.
                if ev["reason"] in ("PROVIDER_OVERLOAD","MODEL_UNAVAILABLE","PROVIDER_TIMEOUT"):
                    self.failed.update(x for x in self.routes if x[1]==route[1])
                continue
            ev.update(status="RESPONSE")
            self.events.append(ev);save(self.events_path,{"publish":False,"events":self.events})
            print("E412 REVIEW ROUTE",json.dumps(ev),flush=True)
            # Prefer last responding route for subsequent review requests.
            self.routes.remove(route);self.routes.insert(0,route)
            return result
        raise RuntimeError("E412-REVIEW-PROVIDER-OR-AUTHORIZED-OPERATIONS-UNAVAILABLE")

def remaining():
    from src.v4 import orcamento_visao as O
    b=O.saldo(BOOK)
    if b["reservas_nao_liquidadas"]:raise ValueError("E412-BOOK-UNSETTLED")
    return max(0,min(LIMIT-b["logicas_consumidas"],LIMIT-b["operacoes_consumidas"]))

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
        policy=c.get("editorial_asset_first")
        if not policy:
            if not ch["needs"] or not all(i in chosen for i in ch["needs"]):continue
            keep=[i for i in ch["needs"] if chosen[i]["kind"] in ("photo","video")]
            if keep!=ch["needs"]:continue
        else:
            # E411 chapters list mutually alternative needs; requiring BOTH
            # would prevent a partial proof even when one directly proves the
            # complete fact. Preserve action obligations and all fact IDs.
            allneeds={n["id"]:n for n in c["necessidades"]}
            required={f for i in ch["needs"] for f in allneeds[i]["fatos"]}
            # E413: a reviewed, proof-validated map is native evidence of a territorial fact.
            keep=[i for i in ch["needs"] if i in chosen and (chosen[i]["kind"]=="atlas_map" or chosen[i]["kind"] in ("photo","video") and chosen[i].get("grau_evidencia")=="direta")]
            if not keep or {f for i in keep for f in allneeds[i]["fatos"]}!=required:continue
            motion=set(policy["motion_units"])
            if any(policy["review_units"].get(i) in motion for i in ch["needs"]) and not any(chosen[i]["kind"]=="video" for i in keep):continue
        n=sum(math.floor(chosen[i]["cap"]*30+1e-6) for i in keep)
        if q+n>limit:continue
        chapters.append({**ch,"needs":keep});ids.update(keep);q+=n
    c["chapters"]=chapters;c["necessidades"]=[n for n in c["necessidades"] if n["id"] in ids]
    fids={f for n in c["necessidades"] for f in n["fatos"]}
    c["fatos"]=[f for f in c["fatos"] if f["id"] in fids]
    c["atlas_reviews"]=[]
    c.pop("editorial_asset_first",None)
    return c,{i:chosen[i] for i in ids}

def compile_render(review,out,*,recovery_candidates=(),atlas=None,complementos=None,indice=None,limite_parcial=540,render=True):
    from src.v4.formatos import ponte_cobertura_filme as P, filme_editorial as F
    from src.v4.formatos.plano_adaptativo_e405 import choose
    report=read(review/"revisao.json");case=report["case"]
    # E413: maps, reviewed complements and finished expansions reach the SAME
    # canonical planner; before, every territorial need was blocked here.
    def preparar(r,c,**kw):return P.preparar_cobertura(r,c,atlas=atlas,complementos_revisados=complementos,expansoes=indice,**kw)
    _,c,chosen,gate,editorial=choose(report,case,preparar)
    save(out/"strict-gate.json",gate);save(out/"editorial.json",editorial)
    from scripts.e412_recovery_tasks import recovery_tasks
    save(out/"recovery-tasks.json",{**recovery_tasks(case,editorial,read(review/"strict-capacity.json") if (review/"strict-capacity.json").is_file() else {}),
        "expansion_requests":gate.get("pedidos_expansao",[])})
    full=bool(gate.get("pronto_para_tts") and c.get("chapters") and all(i in chosen for ch in c["chapters"] for i in ch["needs"]))
    if not full:
        # The canonical bridge still supplies the only eligible choices.
        # Partial proof can omit unresolved chapters, never claim the hook passed.
        eligible,diagnostic=preparar(report,case)
        save(out/"partial-gate.json",diagnostic)
        c,chosen=partial(case,eligible,limite_parcial)
    if not c.get("chapters"):
        print('E412 CANONICAL GAPS',json.dumps({'missing_core':editorial.get('missing_core_units'),'lacunas':gate.get('lacunas',[])},ensure_ascii=False,default=str)[:8000],flush=True)
        return {"status":"BLOCKED_NO_CANONICAL_REVIEWED_CHAPTER","publish":False,"coverage_credit":False}
    ends=frames_for(c,chosen)
    if full and ends[-1]<1800:raise ValueError("E412-FULL-BELOW-60")
    # Use the existing observed crop solver and actual detail ROI, not a
    # synthetic zoom. Mark reviewed detail needs so F.preparar compiles the
    # pointer; no overlay for whole-scene or movement-only subjects.
    c["composicao_documental"]="PRIVATE_V4"
    plan=P.plano(c,chosen,ends)
    for s in plan["shots"]:
        if s["type"]=="photo" and (s.get("photo_roi_candidate") or {}).get("bbox") and chosen[s["id"]].get("grau_evidencia")=="direta":
            b=s["photo_roi_candidate"]["bbox"]
            if (b[2]-b[0])*(b[3]-b[1])<=.35:s["documentary_detail_intent"]=True
    save(out/"plano.json",plan)
    def no_download(*args,**kwargs):raise ValueError("E412-ORIGIN-DOWNLOAD-FORBIDDEN")
    F.preparar(plan,out,Path("motor4/remotion/public"),downloader=no_download,fragmento_misto=not full)
    props=read(out/"props.json")
    props["documentary_hide_closed_captions"]=True
    from scripts.e413_master_bridge import attach_all
    masters=attach_all(props,Path("motor4/remotion/public"))
    if masters:save(out/"masters-e413.json",{"publish":False,"coverage_credit":False,"receipts":masters})
    if recovery_candidates:
        from scripts.e412_recovery_art_bridge import attach
        receipts=[attach(props,row["shot"],row["path"],Path("motor4/remotion/public"),row["sha256"],profile=row.get("profile","strict")) for row in recovery_candidates]
        save(out/"recovery-art-preview.json",{"publish":False,"coverage_credit":False,"receipts":receipts})
    save(out/"props.json",props)
    from scripts.e414_inspetor_tela import inspecionar
    tela=inspecionar(props);save(out/"inspecao-tela.json",tela)
    if not render:return {"status":"PREPARED","tela":tela["preenchimento_planejado"],"tela_aprovada":tela["aprovada"],"publish":False,"duration_s":props["duracao"],"shots":len(props["shots"]),"full":full}
    # Exact canonical renderer, not the old integral-only diagnostic adapter.
    video=out/"candidate.mp4";n=round(props["duracao"]*30)
    subprocess.run(["npx","--no-install","remotion","render","remotion/src/index.ts","FilmeEditorial",str(video.resolve()),
        "--props="+str((out/"props.json").resolve()),"--frames=0-"+str(n-1),"--codec=h264","--crf=21","--concurrency=2",
        "--public-dir=remotion/public","--log=error"],cwd="motor4",check=True,timeout=2400)
    v,q=video_stream(video,count=True)
    if (v["width"],v["height"],Fraction(v["avg_frame_rate"]),int(v["nb_read_frames"]))!=(1080,1920,Fraction(30),n) or any(s["codec_type"]=="audio" for s in q["streams"]):raise ValueError("E412-VIDEO-CONTRACT")
    from scripts.e411_silent_reflow import sample_reel
    from PIL import Image,ImageDraw
    tela=inspecionar(props,video);save(out/"inspecao-tela.json",tela)
    samples=[min(n-1,round((s["start"]+s["end"])*15)) for s in props["shots"]]
    import shutil;shutil.rmtree(out/"frames",ignore_errors=True)
    ims=sample_reel(video,samples,out/"frames")
    sheet=Image.new("RGB",(270*min(5,len(samples)),510*math.ceil(len(samples)/5)),(18,18,18));d=ImageDraw.Draw(sheet)
    for j,(s,k) in enumerate(zip(props["shots"],samples)):
        x=(j%5)*270;y=(j//5)*510;d.text((x+5,y+5),s["id"],fill="white");sheet.paste(ims[k],(x,y+25))
    sheet.save(out/"contact.jpg",quality=90)
    return {"status":"CANONICAL_SILENT_FULL_PENDING_ART_APPROVAL" if full else "CANONICAL_SILENT_PARTIAL_PENDING_ART_APPROVAL",
            "publish":False,"coverage_credit":False,"voice":False,"tela_aprovada":tela["aprovada"],"preenchimento_planejado":tela["preenchimento_planejado"],"vazio_medido":tela["vazio_medido"],"duration_s":n/30,"frames":n,"video_sha256":sha(video),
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
        from scripts.e412_resume import recover_report
        previous=recover_report(root/'prior-review',os.getenv('CORINGA_E412_PRIOR_TAG') or 'review-e412-integrated-49630672366-1')
        budget=authorize()
        # Zero remaining operations still allows authenticated prior evidence.
        from src import gemini
        # The previous attempt stopped at overload of the first configured model.
        # Start with the next already configured model; do not add credentials.
        models=list(dict.fromkeys(gemini.MODELOS_LEVES))
        routes=[(k,m) for k in range(len(gemini.CHAVES)) for m in models]
        # Last confirmed responding route in 49624151659; do not spend on
        # known exhausted first-key models first. Free budget unchanged.
        routes.sort(key=lambda x:(x!=(1,'gemini-3.6-flash'),x[0]!=1,x[1]))
        reviewer=AccountedRoutes(routes,accounted_ask,remaining,out/"provider-events.json")
        from scripts.e412_request_cache import ExactReviewCache
        cache_file=root/'prior-review'/'request-cache.json'
        cached=ExactReviewCache(out/'request-cache.json',reviewer,read(cache_file) if cache_file.is_file() else None)
        replay_only=budget==0 and not cached.rows
        state["canonical_review"]=execute(recovered,review,ask=cached,max_calls=budget+len(cached.rows),previous=previous,recover_alternatives=True,replay_only=replay_only)
        state["cache_hits"]=cached.hits
        state["cache_misses"]=cached.misses
        state["remaining_authorized_operations"]=remaining()
        save(out/"summary.json",state)
        state.update(compile_render(review,out))
        if state["status"]=="BLOCKED_NO_CANONICAL_REVIEWED_CHAPTER":
            missing=state["canonical_review"].get("missing_core") or []
            if missing and state["remaining_authorized_operations"]==0:
                state.update(status="BLOCKED_CORE_EVIDENCE_AND_REVIEW_BUDGET",reason="CORE_UNVERIFIED_AND_BOOK_EXHAUSTED")
            elif state["canonical_review"].get("provider_stopped"):
                state.update(status="BLOCKED_VISUAL_REVIEW_UNAVAILABLE",reason=state["canonical_review"].get("stop_reason"))
        save(out/"summary.json",state)
        # A depleted vision book does not prevent scoped, free media recovery.
        # No paid/text/vision requests are made by this route; the newly
        # acquired assets remain pending and do not increase strict capacity.
        if os.getenv("CORINGA_E412_TARGETED_RECOVERY")=="1" and (state["canonical_review"].get("missing_core") or []):
            from scripts.e412_targeted_recovery import acquire_gaps
            try:
                state["targeted_recovery"]=acquire_gaps(recovered,review,out,root/"targeted")
                state["origin_acquisition_attempts"]=state["targeted_recovery"]["origin_acquisition_attempts"]
                state["catalog_queries"]=state["targeted_recovery"]["catalog_queries"]
                # Actual HTTP requests are not counted by this adapter; do not
                # claim zero origin traffic when acquisition was attempted.
                state["origin_requests"]=None
            except Exception as exc:
                state["targeted_recovery"]={"status":"FAILED","reason":type(exc).__name__+":"+str(exc)[:250],"coverage_credit":False}
                print("E412 TARGETED FAILURE",json.dumps(state["targeted_recovery"]),flush=True)
    except Exception as exc:
        state.update(status="BLOCKED",reason=type(exc).__name__+":"+str(exc)[:1000])
        save(out/"summary.json",state);print("E412 RESULT",json.dumps(state,ensure_ascii=False),flush=True)
        raise
    save(out/"summary.json",state);print("E412 RESULT",json.dumps(state,ensure_ascii=False),flush=True)
    if state["status"].startswith("BLOCKED"):raise SystemExit(1)

if __name__=="__main__":
    import sys
    run(Path(sys.argv[1]))
