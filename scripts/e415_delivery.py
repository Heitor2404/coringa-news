"""Automatic canonical private Telegram handoff; all reports must bind to the MP4."""
import hashlib,json,sys
from pathlib import Path

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text())
def gate(root):
    root=Path(root)
    q=read(root/"qa.json");p=read(root/"props.json")
    if q.get("publish") is not False or p.get("private_review_only") is not True or p.get("preview") is not True:
        raise ValueError("E415-ENTREGA-ESCOPO")
    video=sha(root/"filme.mp4");props=sha(root/"props.json")
    if q.get("video_sha256")!=video or q.get("props_sha256")!=props:raise ValueError("E415-ENTREGA-VINCULO")
    if (q.get("width"),q.get("height"))!=(1080,1920) or not 60<=float(q.get("duration",0))<=360:
        return "BLOCKED_FORMAT"
    for k in ("deterministic_status","pixel_review_status","audio_status"):
        if q.get(k)!=("MEASURED_PASS" if k=="audio_status" else "PASS"):return "BLOCKED_"+k.upper()
    screen=root/"qa-tela-e414.json"
    if not screen.is_file():return "BLOCKED_SCREEN_MISSING"
    s=read(screen)
    if s.get("publicar") is not False or s.get("video_sha256")!=video or s.get("props_sha256")!=props or q.get("screen_sha256")!=sha(screen):
        return "BLOCKED_SCREEN_BINDING"
    if s.get("aprovada") is not True:return "BLOCKED_SCREEN"
    proof=root/'sincronia-final-e428.json'
    if q.get('final_sync_status')!='PASS' or not proof.is_file() or sha(proof)!=q.get('final_sync_sha256'):
        return 'BLOCKED_FINAL_SYNC'
    sync=read(proof)
    narration=root/'narracao.json'
    if (sync.get('status')!='PASS' or sync.get('publish') is not False or sync.get('video_sha256')!=video
        or not narration.is_file() or sync.get('narration_sha256')!=sha(narration)
        or not sync.get('audio_sha256') or sync['audio_sha256']!=read(narration).get('audio_sha256')
        or not 0<=sync.get('max_offset_ms',999)<=1000/30 or not sync.get('min_correlation',0)>=.85
        or not sync.get('active_windows',0)>0):
        return 'BLOCKED_FINAL_SYNC_BINDING'
    if not p.get('shots'):return 'BLOCKED_EMPTY_FILM'
    from src.v4.formatos.politica_animacao import quarantined
    from src.v4.formatos.direcao_visual_e422 import sequence_findings
    for shot in p.get("shots",[]):
        a=shot.get("animation_proof") or {}
        if shot.get("type")=="animation_clip" and quarantined(a.get("renderer"),a.get("sha256")):return "BLOCKED_ART_QUARANTINE"
    if sequence_findings(p.get("shots",[])):return "BLOCKED_MAP_DIRECTION"
    return "READY_PRIVATE_CANONICAL"

def deliver(root,title):
    from scripts.documentario_telegram import entregar
    state=gate(root)
    if state!="READY_PRIVATE_CANONICAL":return {"publish":False,"status":state,"enviado":False}
    receipt=entregar(root,title,canonical=True)
    return {"publish":False,"status":"PRIVATE_TELEGRAM_CONFIRMED","enviado":True,"message_id":receipt["message_id"]}

if __name__=="__main__":
    root=Path(sys.argv[1]);result=deliver(root,sys.argv[2])
    (root/"delivery-e415-status.json").write_text(json.dumps(result,indent=2))
    print("E415_DELIVERY",json.dumps(result),flush=True)
