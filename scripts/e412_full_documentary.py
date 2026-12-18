"""Private full documentary checkpoint: exact prior evidence -> canonical preflight -> one approved GPU voice.
No source acquisition, Gemini calls, automatic publication or duplicate GPU work.
The next stage must reuse the same plan hash and exact WAV; a preflight is not a film.
"""
import hashlib,json,os,re,sys,time
from pathlib import Path

CASE="hidro_reversivel"
SOURCE_RUN=48420396631
SOURCE_COMMIT="cedf6d623e9b"
PLAN=Path("stage_documental/e412-full/request.json")
REPORT=Path("stage_documental/e412-full/status.json")

def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()

def read(p):
    return json.loads(Path(p).read_text())

def write(p,row):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(row,ensure_ascii=False,indent=2))

def status(**kw):
    row={"case":CASE,"source_run":SOURCE_RUN,"source_commit":SOURCE_COMMIT,"publish":False,"cost_usd":0,**kw}
    write(REPORT,row);print("E412_FULL_DOCUMENTARY",json.dumps(row,ensure_ascii=False),flush=True)

def plan_identity(case,chosen):
    # Do not include mutable absolute filesystem paths, only selected evidence,
    # exact ordered chapters, and stable reviewed source identity.
    ids=[i for ch in case["chapters"] for i in ch["needs"]]
    if len(ids)!=len(set(ids)) or any(i not in chosen for i in ids):raise ValueError("E412_FULL_PLAN_IDS")
    rows=[]
    for i in ids:
        x=chosen[i]
        rows.append({"id":i,"kind":x.get("kind"),"cap":x.get("cap"),"min":x.get("min"),
                     "evidence":sha_bytes(json.dumps(x,sort_keys=True,ensure_ascii=False,default=str).encode())})
    return sha_bytes(json.dumps({"case":case["id"],"chapters":case["chapters"],"shots":rows},sort_keys=True,ensure_ascii=False,default=str).encode())

def prepare(*,return_context=False,review_existing=None):
    from scripts.qa_recuperar_cofre_e405 import LeituraExata,C
    from scripts.replay_planejamento_e406 import restaurar
    from scripts.integral_preservado_e406 import alinhar_brief
    from src.v4 import reuso_nativos_e406 as NR
    from scripts import qa_documentario_integral_e254 as E
    from src import voz
    client=LeituraExata()
    meta=client.get("/repos/"+C.REPO)
    if meta.get("private") is not True or meta.get("id")!=1454059520:raise ValueError("E412_FULL_VAULT")
    doc={"schema":"coringa.e406.replay.v1","id":"E412_FULL_HYDRO","case":CASE,"run_id":SOURCE_RUN,"commit":SOURCE_COMMIT,"publish":False}
    status(status="RESTORING_EXACT_CHECKPOINT")
    stage,n=restaurar(client,doc);stage=Path(os.path.relpath(stage))
    op=read(stage/"operacao.json")
    if op.get("case_id")!=CASE or op.get("publish") is not False:raise ValueError("E412_FULL_SOURCE_SCOPE")
    brief=alinhar_brief(client,stage,SOURCE_COMMIT)
    ent=read(stage/"entregas_verificadas.json")
    from src.v4.formatos import politica_animacao as PA
    registered=[];rejected=[];kept=[]
    for p in ent.get("complementos_revisados") or []:
        if PA.quarantined(p.get("renderer"),p.get("sha256")):
            rejected.append({"need":p.get("necessidade_id"),"reason":"E422-QUARENTENA-ARTISTICA","sha256":p.get("sha256")});continue
        if not str(p.get("renderer","")).startswith("native_e405_"):
            kept.append(p);continue
        try:
            clip=Path(p["local_source"])
            if clip.is_absolute() or not clip.as_posix().startswith("stage_documental/e254/complementos-autonomos/"):raise ValueError("E412_FULL_NATIVE_PATH")
            proof=clip.parent/"proof.json"
            pr=read(proof) if proof.is_file() else None
            entry=NR.validar_prova(pr,p,clip) if pr and pr.get("packet")==p else NR.entrada_de_pacote(p,clip,SOURCE_RUN)
            registered.append({"packet":p,"entry":entry,"proof":pr if pr and pr.get("packet")==p else None})
            kept.append(p)
        except (ValueError,OSError,KeyError) as e:
            rejected.append({"need":p.get("necessidade_id"),"reason":str(e)[:180]})
    # Archived native proofs outside the final checkpoint's selected delivery
    # list are still candidates for their EXACT current obligation. Retrieve
    # only the three known missing units, never the entire release history.
    if os.getenv("CORINGA_E412_RECUPERAR_NATIVOS")=="1" and PA.native_generation_allowed():
        from scripts.qa_recuperar_cofre_e405 import TransporteHistorico
        from scripts.retomar_lancamento_e406 import localizar_por_tag
        from src.v4.formatos import narrativa_evidencia_e406 as NE
        missing={"dyn-exp-f7-2","dyn-exp-f9-1","n5_2"}
        derived=NE.aplicar_derivados(read(stage/"revisao.json"),NE.migrar_consultas_derivadas_legadas(read(stage/"revisao.json"),NE.ler_derivados(stage))[0])
        needs={x["id"]:x for x in derived["triagem"]}
        existing={x["packet"]["necessidade_id"] for x in registered}
        for need in sorted(missing-existing):
            if need not in needs:continue
            tag=f"review-e405-native-hidro-reversivel-{need.replace('_','-')}-{SOURCE_RUN}-1"
            try:
                rel=localizar_por_tag(client,tag,paginas=10)
                t=TransporteHistorico(client,rel,tag)
                if not t.existe("proof.json") or not t.existe("portrait.mp4"):raise ValueError("NO_APPROVED_NATIVE_PROOF")
                import tempfile
                with tempfile.TemporaryDirectory() as tmp:
                    temp=Path(tmp)
                    pr=read(t.baixar("proof.json",temp/"proof.json"))
                    p=pr["packet"];need_row=needs[need]
                    if p.get("necessidade_id")!=need or p.get("fatos")!=need_row["fatos"] or p.get("acao")!=need_row["mostrar"] or p.get("lacuna")!=need_row.get("lacuna"):raise ValueError("NATIVE_SCOPE_DIVERGENCE")
                    clip=Path(p["local_source"])
                    if clip.is_absolute() or ".." in clip.parts or not clip.as_posix().startswith("stage_documental/e254/complementos-autonomos/"):raise ValueError("NATIVE_PATH")
                    tmpclip=t.baixar("portrait.mp4",temp/"portrait.mp4")
                    entry=NR.validar_prova(pr,p,tmpclip)
                    if clip.exists() and sha_bytes(clip.read_bytes())!=p["sha256"]:raise ValueError("NATIVE_EXISTING_CONFLICT")
                    clip.parent.mkdir(parents=True,exist_ok=True)
                    if not clip.exists():clip.write_bytes(tmpclip.read_bytes())
                    registered.append({"packet":p,"entry":entry,"proof":pr})
                    kept=[q for q in kept if q.get("necessidade_id")!=need]+[p]
            except (ValueError,KeyError,OSError,RuntimeError) as exc:
                rejected.append({"need":need,"reason":str(exc)[:180]})
    NR.registrar({"itens":registered})
    if "complementos_revisados" in ent or registered:
        ent["complementos_revisados"]=kept;write(stage/"entregas_verificadas.json",ent)
    os.environ.update(CORINGA_E405_CANONICAL="1",CORINGA_SEM_COTA_DOCUMENTAL="1",CAIXA_TETO_USD="0",USAR_CLAUDE="0")
    from src.v4.formatos import narrativa_evidencia_e406 as NE
    legacy=NE.ler_derivados(stage)
    migrated,changed=NE.migrar_consultas_derivadas_legadas(read(stage/"revisao.json"),legacy)
    if changed:
        p=stage/"complementos-derivados-e406.json"
        original=p.read_bytes()
        (stage/"complementos-derivados-e406-original.json").write_bytes(original)
        write(p,migrated)
        receipt={"ids":changed,"original_sha256":sha_bytes(original),"migrated_sha256":sha_bytes(p.read_bytes()),"changed_field":"pesquisa","publish":False}
        write(stage/"migracao-derivados-e412.json",receipt)
        print("E412_LEGACY_METADATA_MIGRATED",json.dumps(receipt),flush=True)
    if os.getenv("CORINGA_E412_RECUPERAR_NATIVOS")!="1":os.environ["CORINGA_E412_MEDIR_PROXIMO_MINIMO"]="1"
    else:os.environ.pop("CORINGA_E412_MEDIR_PROXIMO_MINIMO",None)
    # E415: registered factual/territorial amendments, through the same factual and ATLAS gates.
    from scripts.e415_emendar_estagio import emendar
    from src.v4.aquisicao_documental import Transporte
    emendar(stage,transporte=lambda:Transporte(max_bytes=128_000_000,max_http=180,max_wait=30,max_elapsed=480))
    if review_existing is not None:review_existing(stage)
    ctx=E.pre_voz(stage)
    gate=read(stage/"integral.json")
    editorial=read(stage/"plano-adaptativo-e405.json") if (stage/"plano-adaptativo-e405.json").is_file() else {}
    common={"restored_objects":n,"brief":brief,"native_reused":len(registered),"native_ids":[x["packet"]["necessidade_id"] for x in registered],"native_rejected":rejected,
            "coverage_gate":gate.get("pronto_para_tts"),"capacity_s":gate.get("capacidade_s") or editorial.get("feasible_capacity_s"),
            "speech_words":editorial.get("speech_words"),"required_words":editorial.get("palavras_necessarias"),"speech_estimated_s":editorial.get("fala_estimada_s"),"selected_units":editorial.get("selected_units"),"skipped_units":editorial.get("skipped_units"),
            "measurement_pending":editorial.get("medicao_real_pendente_e412"),"missing_core":editorial.get("missing_core_units"),"reason":gate.get("motivo") or editorial.get("reason")}
    if ctx is None:
        if os.getenv("CORINGA_E412_RECUPERAR_NATIVOS")=="1":
            from scripts.replay_planejamento_e406 import tabela
            table=tabela(stage)
            missing={"f7:2","f5:2","f9:1"}
            ids=[k for k,v in table["necessidades"].items() if v.get("unit") in missing]
            diagnostic={"needs":{k:table["necessidades"][k] for k in ids},"options":{k:table["opcoes"].get(k) for k in ids},"rejections":{k:table["rejeicoes"].get(k) for k in ids},"native":{k:v for k,v in table["nativos"].items() if k in ids} if isinstance(table["nativos"],dict) else table["nativos"]}
            write(PLAN.parent/"missing-diagnostic.json",diagnostic)
        status(status="BLOCKED_CANONICAL_PREFLIGHT",**common)
        return False
    case,chosen=ctx["case"],ctx["chosen"]
    text=" ".join(voz.pronuncia(ch["speech"]) for ch in case["chapters"])
    from src.voz_voxcpm_e412 import split_script
    chunks=split_script(text)
    ident=plan_identity(case,chosen)
    write(PLAN,{"publish":False,"case":CASE,"source_run":SOURCE_RUN,"plan_sha256":ident,
                "text":text,"text_sha256":sha_bytes(text.encode()),"voice_profile":"CORINGA_VOXCPM2_PTBR_V1","chapters":case["chapters"]})
    status(status="READY_FOR_APPROVED_VOICE",**common,plan_sha256=ident,text_sha256=sha_bytes(text.encode()),
           words=len(text.split()),chunks=len(chunks),estimated_s=round(len(text.split())/(154/55.28),2))
    return ctx if return_context else True

def submit(reference):
    from scripts import e412_gpu_voice as V
    from scripts.prepare_kaggle_vace import prepare as package
    from scripts.submit_kaggle_vace_smoke import cli,owner,remaining_hours
    req=read(PLAN);base=read(REPORT)
    if base.get("status")!="READY_FOR_APPROVED_VOICE" or req["case"]!=CASE or req["publish"] is not False or sha_bytes(req["text"].encode())!=req["text_sha256"] or base.get("plan_sha256")!=req["plan_sha256"]:raise ValueError("E412_FULL_VOICE_PLAN_BINDING")
    if V.other_gpu_active():
        status(**{**base,"status":"DEFERRED_CLAUDE_GPU_ACTIVE"});return
    user=owner()
    prior=V.kernel_state(cli("kernels","status",user+"/"+V.RETRY_SLUG))
    if prior!="COMPLETE":raise RuntimeError("E412_FULL_PRIOR_GPU_NOT_COMPLETE")
    quota=remaining_hours(cli("quota","-v"))
    if quota<2:raise RuntimeError("E412_FULL_GPU_QUOTA")
    slug="coringa-e412-hidro-"+req["text_sha256"][:16]
    if slug in cli("kernels","list","--mine","--page-size","100","--csv"):raise RuntimeError("E412_FULL_KERNEL_EXISTS_COLLECT_ONLY")
    folder=PLAN.parent/"gpu-submission"
    nb=PLAN.parent/"voice.ipynb"
    write(nb,V.notebook(reference,req["text"]))
    package(user,folder,nb)
    md=folder/"kernel-metadata.json";m=read(md);m.update(id=user+"/"+slug,title=slug);write(md,m)
    if V.other_gpu_active():
        status(**{**base,"status":"DEFERRED_CLAUDE_GPU_ACTIVE"});return
    status(**{**base,"status":"PUSH_ATTEMPTED_DO_NOT_REPEAT","slug":slug,"quota_before_h":quota})
    raw=cli("kernels","push","-p",str(folder),"--timeout","3600","--accelerator","NvidiaTeslaT4")
    urls=re.findall(r"https://www\.kaggle\.com/code/([A-Za-z0-9_-]+/[A-Za-z0-9_-]+)",raw)
    if "error" in raw.lower() or len(set(urls))!=1 or urls[0].lower()!=(user+"/"+slug).lower():raise RuntimeError("E412_FULL_PUSH_UNCERTAIN_DO_NOT_REPEAT")
    status(**{**base,"status":"VOICE_SUBMITTED_NOT_VERIFIED","slug":slug,"quota_before_h":quota})

def collect_voice(request_path,receipt_path,out):
    from scripts import e412_gpu_voice as V
    req,rec=read(request_path),read(receipt_path)
    if (req.get("publish") is not False or rec.get("publish") is not False or req.get("case")!=CASE or req.get("source_run")!=SOURCE_RUN
        or rec.get("status") not in ("VOICE_SUBMITTED_NOT_VERIFIED","PUSH_ATTEMPTED_DO_NOT_REPEAT")
        or req.get("plan_sha256")!=rec.get("plan_sha256") or sha_bytes(req["text"].encode())!=req.get("text_sha256")
        or req["text_sha256"]!=rec.get("text_sha256")):raise ValueError("E412_FULL_COLLECT_BINDING")
    slug="coringa-e412-hidro-"+req["text_sha256"][:16]
    if rec.get("slug")!=slug:raise ValueError("E412_FULL_COLLECT_SLUG")
    out=Path(out)
    V.collect(out/"raw-private",out/"verified",kernel=V.owner()+"/"+slug,
              expected_text=req["text"],min_duration=12,max_duration=180)
    # Collect a short real voice too, to diagnose it without repeating synthesis.
    # The canonical post-voice stage independently enforces actual >=60s.
    return read(out/"verified"/"collection.json")

def restore_request():
    """Read the already archived exact plan; no restoration of source media."""
    from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,C
    from scripts.retomar_lancamento_e406 import localizar_por_tag
    client=LeituraExata()
    meta=client.get("/repos/"+C.REPO)
    if meta.get("private") is not True or meta.get("id")!=1454059520:raise ValueError("E412_FULL_VAULT")
    tag="review-e412-full-hydro-plan-49942200526-1"
    t=TransporteHistorico(client,localizar_por_tag(client,tag,paginas=10),tag)
    PLAN.parent.mkdir(parents=True,exist_ok=True)
    t.baixar("request.json",PLAN)
    req=read(PLAN)
    if req.get("text_sha256")!="25b1ce62bd457c4028dfd885119b56a955220401377ef27e1370ed7cb2852b75" or req.get("plan_sha256")!="cd78cc689fb8a4d38bdad56f613e055e64f5a8734ddf8342c3bdaa828268e5c8" or sha_bytes(req["text"].encode())!=req["text_sha256"]:raise ValueError("E412_FULL_ARCHIVE_BINDING")
    print("E412_FULL_ARCHIVED_PLAN_VERIFIED",flush=True)

def restore_voice(out):
    """Restore the already generated take from its authenticated private release."""
    from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,C
    from scripts.retomar_lancamento_e406 import localizar_por_tag
    client=LeituraExata()
    meta=client.get("/repos/"+C.REPO)
    if meta.get("private") is not True or meta.get("id")!=1454059520:raise ValueError("E412_FULL_VAULT")
    tag="review-e412-full-hydro-voice-49952154232-1"
    t=TransporteHistorico(client,localizar_por_tag(client,tag,paginas=10),tag)
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    for name in ("voz.wav","voz.json","summary.json","collection.json"):
        t.baixar(name,out/name)
    summary,receipt=read(out/"summary.json"),read(out/"voz.json")
    expected="a71e81cc826914a175bb4d984ae7145985355dc3e84fca8a02edcc4828d1b3d8"
    if sha_bytes((out/"voz.wav").read_bytes())!=expected or summary.get("audio_sha256")!=expected or receipt.get("audio_sha256")!=expected or receipt.get("text_sha256")!="25b1ce62bd457c4028dfd885119b56a955220401377ef27e1370ed7cb2852b75":
        raise ValueError("E412_FULL_VOICE_ARCHIVE_BINDING")
    print("E412_FULL_ARCHIVED_VOICE_VERIFIED",flush=True)

def resume_postvoice(voice_dir, *, archived_request=None, review_existing=None):
    """Rebuild the same authenticated selection once and consume the exact
    measured GPU take. Never call TTS or silently substitute another plan."""
    import shutil,wave
    from src.voz_voxcpm_e412 import import_verified_gpu_voice
    from scripts import qa_documentario_integral_e254 as E
    if archived_request is None:
        restore_request()
        original=read(PLAN)
    else:
        original=read(archived_request)
        if original.get('publish') is not False or original.get('case')!=CASE or original.get('source_run')!=SOURCE_RUN or sha_bytes(original['text'].encode())!=original.get('text_sha256'):
            raise ValueError('E414_POSTVOICE_ARCHIVE_BINDING')
    voice_dir=Path(voice_dir)
    with wave.open(str(voice_dir/"voz.wav"),"rb") as f:
        dur=f.getnframes()/f.getframerate()
    if dur<60:
        status(status="BLOCKED_REAL_VOICE_UNDER_60",duration_s=dur,minimum_s=60,voice_preserved=True)
        return
    os.environ['CORINGA_E406_SEM_NOVA_VOZ']='1'
    ctx=prepare(return_context=True,review_existing=review_existing)
    if not ctx or read(PLAN)!=original:
        status(status="BLOCKED_EXACT_PLAN_DIVERGENCE",voice_preserved=True)
        return
    stage=Path("stage_documental/e254")
    target=stage/"voz-preservada"
    # The restored checkpoint may contain unrelated earlier takes. Never
    # overwrite them; isolate the approved GPU take in its own directory.
    target=stage/"voz-gpu-e412"
    target.mkdir(exist_ok=True)
    wav=import_verified_gpu_voice(original["text"],voice_dir,target/"narracao48k-raw.wav")
    os.environ["CORINGA_E406_SEM_NOVA_VOZ"]="1"
    E.main(root=stage,ctx=ctx,preserved_audio=wav)
    gate=read(stage/"integral.json")
    status(status="POSTVOICE_READY_PRIVATE_RENDER" if gate.get("pronto_para_render_privado") is True else "BLOCKED_POSTVOICE",duration_s=dur,voice_preserved=True,reason=gate.get("motivo"),plan_sha256=original["plan_sha256"])

if __name__=="__main__":
    if sys.argv[1:]==["prepare"]:
        try:ready=prepare()
        except Exception as exc:
            status(status="PREFLIGHT_ERROR",error_class=type(exc).__name__,reason=str(exc)[:180] if isinstance(exc,ValueError) else None)
            raise
        if os.getenv("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"],"a") as f:f.write("ready="+str(ready).lower()+"\n")
    elif len(sys.argv)==3 and sys.argv[1]=="submit":submit(sys.argv[2])
    elif len(sys.argv)==5 and sys.argv[1]=="collect":collect_voice(*sys.argv[2:])
    elif sys.argv[1:]==["restore-request"]:restore_request()
    elif len(sys.argv)==3 and sys.argv[1]=="restore-voice":restore_voice(sys.argv[2])
    elif len(sys.argv)==3 and sys.argv[1]=="resume-postvoice":resume_postvoice(sys.argv[2])
    else:raise SystemExit("E412_FULL_COMMAND")
