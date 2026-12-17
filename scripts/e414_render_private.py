"""Resume the exact ASR-checked private take; never synthesize or publish."""
import json,re,sys,subprocess
from pathlib import Path
from scripts.e414_voice_assembly import read,write
from scripts.e414_voice_delta import sha

def validate(doc):
    if (not isinstance(doc,dict) or set(doc)!={"schema","publish","voice_tag","plan_sha256","text_sha256"}
        or doc.get("schema")!="coringa.e414.render-private.v1" or doc.get("publish") is not False
        or not re.fullmatch(r"review-e414-delta-voice-[0-9]+-[0-9]+",str(doc.get("voice_tag","")))
        or any(not re.fullmatch(r"[a-f0-9]{64}",str(doc.get(k,""))) for k in ("plan_sha256","text_sha256"))):
        raise ValueError("E414_RENDER_REQUEST")
    return doc

def restore(doc,root):
    from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,C
    from scripts.retomar_lancamento_e406 import localizar_por_tag
    validate(doc)
    client=LeituraExata();meta=client.get("/repos/"+C.REPO)
    if meta.get("private") is not True or meta.get("id")!=1454059520:raise ValueError("E414_RENDER_VAULT")
    tag=doc["voice_tag"]
    transport=TransporteHistorico(client,localizar_por_tag(client,tag,paginas=10),tag)
    root=Path(root);root.mkdir(parents=True,exist_ok=False);voice=root/"voice";voice.mkdir();(voice/"asr").mkdir()
    for filename,dest in (("request.json",root/"request.json"),("voz.wav",voice/"voz.wav"),
          ("voz.json",voice/"voz.json"),("summary.json",voice/"summary.json"),
          ("provenance.json",voice/"provenance.json"),("report.json",voice/"asr/report.json")):
        transport.baixar(filename,dest)
    req=read(root/"request.json");p=read(voice/"provenance.json");a=read(voice/"asr/report.json")
    actual=sha((voice/"voz.wav").read_bytes())
    if (req.get("publish") is not False or p.get("publish") is not False or a.get("publish") is not False
        or req.get("plan_sha256")!=doc["plan_sha256"] or p.get("plan_sha256")!=doc["plan_sha256"]
        or req.get("text_sha256")!=doc["text_sha256"] or p.get("text_sha256")!=doc["text_sha256"]
        or sha(req["text"].encode())!=doc["text_sha256"] or p.get("audio_sha256")!=actual
        or p.get("minimum_met") is not True or a.get("audio_sha256")!=actual
        or a.get("expected")!=req["text"] or a.get("status")!="ASR_PASS_PENDING_LISTENING"):
        raise ValueError("E414_RENDER_VOICE_BINDING")
    return voice,root/"request.json"

def main():
    from scripts.e412_full_documentary import resume_postvoice,REPORT
    root=Path("stage_documental/e414-render")
    doc=validate(read(sys.argv[1]))
    voice,request=restore(doc,root)
    resume_postvoice(voice,archived_request=request)
    status=read(REPORT)
    if status.get("status")!="POSTVOICE_READY_PRIVATE_RENDER":
        write(root/"render-status.json",{"publish":False,"status":"BLOCKED_POSTVOICE","reason":status.get("reason") or status.get("status")})
        return
    subprocess.run(["bash","scripts/render_integral_e254.sh"],check=True)
    qa=read("stage_documental/e254/qa.json")
    if (qa.get("publish") is not False or qa.get("width")!=1080 or qa.get("height")!=1920
        or qa.get("deterministic_status")!="PASS" or qa.get("audio_status")!="MEASURED_PASS"
        or qa.get("pixel_review_status") not in ("PENDING","PASS")):
        raise ValueError("E414_RENDER_TECHNICAL_CONTRACT")
    write(root/"render-status.json",{"publish":False,"status":"PRIVATE_CANONICAL_READY" if qa.get("pixel_review_status")=="PASS" and qa.get("screen_status")=="PASS" else "PRIVATE_CANDIDATE_PENDING_SEMANTIC_AND_HUMAN_REVIEW",
          "duration_s":qa["duration"],"video_sha256":qa["video_sha256"],"width":1080,"height":1920})

if __name__=="__main__":main()
