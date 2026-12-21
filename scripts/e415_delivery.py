"""Automatic canonical private Telegram handoff; all reports must bind to the MP4."""
import hashlib,json,re,sys,subprocess
from pathlib import Path

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text())
def sound_gate(root,q,p,video,props):
    """New E444 receipts are mandatory once the new path has run.
    Legacy packages without either marker retain their established gate."""
    path=root/'sound-design-e444.json'
    if not path.exists() and 'sound_design_status' not in q and 'sound_design_sha256' not in q:
        return None
    if not path.is_file() or q.get('sound_design_sha256')!=sha(path):
        return 'BLOCKED_SOUND_DESIGN_BINDING'
    try:
        from scripts.sound_design_e444 import visual_events,SCHEMA,RATE,FPS
        sound=read(path)
        wav=root/'narracao48k.wav'
        narration=read(root/'narracao.json')
        sound_status=sound.get('status')
        if (sound.get('schema')!=SCHEMA or sound.get('publish') is not False or
            sound_status!=q.get('sound_design_status') or sound.get('video_sha256')!=video or
            sound.get('props_sha256')!=props or
            not wav.is_file() or sound.get('narration_sha256')!=sha(wav) or
            sound.get('narration_sha256')!=narration.get('audio_sha256') or
            narration.get('publish') is not False or sound.get('original_procedural_sfx') is not True or
            sound.get('financial_cost_brl')!=0):
            return 'BLOCKED_SOUND_DESIGN_BINDING'
        charts=read(root/'chart-probe.json') if (root/'chart-probe.json').is_file() else []
        expected,rejected=visual_events(p,rendered_charts=charts)
        if sound.get('requested_events')!=expected or sound.get('rejected_events')!=rejected:
            return 'BLOCKED_SOUND_DESIGN_EVENT_BINDING'
        mixed=sound.get('mixed_events')
        if sound_status=='NO_JUSTIFIED_EVENTS':
            if expected or mixed!=[] or sound.get('source_video_sha256')!=video or sound.get('attempts')!=[]:
                return 'BLOCKED_SOUND_DESIGN_EVENT_BINDING'
            return None
        if sound_status!='MIXED_MEASURED_PASS':
            return 'BLOCKED_SOUND_DESIGN_MIX'
        attempts=sound.get('attempts')
        if not isinstance(mixed,list) or not mixed or not isinstance(attempts,list) or not 1<=len(attempts)<=2:
            return 'BLOCKED_SOUND_DESIGN_MIX'
        if not any(type(event.get('peak')) in (float,int) and event['peak']>.0001 for event in mixed):
            return 'BLOCKED_SOUND_DESIGN_MIX'
        for event in mixed:
            if not any(all(event.get(k)==v for k,v in wanted.items()) for wanted in expected):
                return 'BLOCKED_SOUND_DESIGN_EVENT_BINDING'
            if (event.get('sample')!=round(event['frame']*RATE/FPS) or
                type(event.get('peak')) not in (float,int) or not 0<=event['peak']<=.034001 or
                type(event.get('effect_rms')) not in (float,int) or not 0<=event['effect_rms']<=.034001):
                return 'BLOCKED_SOUND_DESIGN_MIX'
        last=attempts[-1]
        a=last.get('audio') or {}; sync=last.get('sync') or {}
        from scripts.audio_integral_e405 import errors
        if ('error' in last or errors(a) or
            not 0<=sync.get('max_offset_ms',999)<=1000/30 or not .85<=sync.get('min_correlation',0)<=1.000001 or
            not sync.get('active_windows',0)>0 or
            not re.fullmatch(r'SHA256=[a-f0-9]{64}',sound.get('video_packet_digest',''))):
            return 'BLOCKED_SOUND_DESIGN_MIX'
        return None
    except (OSError,ValueError,KeyError,TypeError,AttributeError,ImportError):
        return 'BLOCKED_SOUND_DESIGN_BINDING'

def rejected_art_in_props(props,video_sha=None):
    from src.v4.formatos.art_rejection_e446 import is_rejected
    if is_rejected(video_sha):
        return True
    for shot in props.get('shots',[]):
        if not isinstance(shot,dict):
            continue
        # Canonical props stage the exact source by its SHA filename.
        asset=shot.get('asset')
        if isinstance(asset,str) and is_rejected(Path(asset).stem):
            return True
        for key in ('documentary_recovery_preview','animation_proof','atlas_proof'):
            proof=shot.get(key)
            if not isinstance(proof,dict):
                continue
            for field in ('sha256','video_sha256','master_sha256'):
                if is_rejected(proof.get(field)):
                    return True
            asset=proof.get('asset')
            if isinstance(asset,str) and is_rejected(Path(asset).stem):
                return True
    return False

def gate(root):
    root=Path(root)
    q=read(root/"qa.json");p=read(root/"props.json")
    if q.get("publish") is not False or p.get("private_review_only") is not True or p.get("preview") is not True:
        raise ValueError("E415-ENTREGA-ESCOPO")
    video=sha(root/"filme.mp4");props=sha(root/"props.json")
    if q.get("video_sha256")!=video or q.get("props_sha256")!=props:raise ValueError("E415-ENTREGA-VINCULO")
    if rejected_art_in_props(p,video):return "BLOCKED_OWNER_ART_REJECTION"
    if (q.get("width"),q.get("height"))!=(1080,1920) or not 60<=float(q.get("duration",0))<=360:
        return "BLOCKED_FORMAT"
    for k in ("deterministic_status","pixel_review_status","audio_status"):
        if q.get(k)!=("MEASURED_PASS" if k=="audio_status" else "PASS"):return "BLOCKED_"+k.upper()
    sound_status=sound_gate(root,q,p,video,props)
    if sound_status:return sound_status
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
    from src.v4.formatos import geo_temporal_intake_e448 as GT
    for shot in p.get("shots",[]):
        a=shot.get("animation_proof") or {}
        if shot.get("type")=="animation_clip" and quarantined(a.get("renderer"),a.get("sha256")):return "BLOCKED_ART_QUARANTINE"
        if GT.is_shot(shot):
            # Valid audio/screen receipts do not excuse an altered/missing
            # temporal source or independent review at delivery.
            try:GT.verify_shot(shot)
            except (ValueError,KeyError,TypeError,OSError,RuntimeError,subprocess.SubprocessError):return 'BLOCKED_GEO_TEMPORAL_PROOF'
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

