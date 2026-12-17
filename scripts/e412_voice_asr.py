"""Independent ASR of the exact successful VoxCPM2 sample, no synthesis."""
import hashlib,json,os,re,subprocess,sys,unicodedata,wave
from pathlib import Path
from scripts.modelo_whisper_e407 import REPO_HF,REVISAO_APROVADA,ARQUIVOS

def norm(s):
    return re.findall(r"[a-z0-9]+",unicodedata.normalize("NFKD",s.casefold()).encode("ascii","ignore").decode())

def wer(a,b):
    a,b=norm(a),norm(b);d=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        e=[i]
        for j,y in enumerate(b,1):e.append(min(d[j]+1,e[j-1]+1,d[j-1]+(x!=y)))
        d=e
    return d[-1]/max(1,len(a))

def pcm_for_asr(wav):
    # Bypass PyAV's version-dependent file-opening API; pass an explicit
    # float32 16 kHz mono array to faster-whisper, no speed alteration.
    import numpy as np
    with wave.open(str(wav),"rb") as f:
        if (f.getnchannels(),f.getsampwidth(),f.getframerate())!=(1,2,48000):raise ValueError("ASR_PCM_CONTRACT")
        frames=f.getnframes()
    raw=subprocess.check_output(["ffmpeg","-v","error","-nostdin","-i",str(wav),"-ac","1","-ar","16000","-f","f32le","-"],timeout=90)
    audio=np.frombuffer(raw,dtype="<f4").copy()
    if abs(len(audio)-frames/3)>1 or not np.isfinite(audio).all() or not len(audio):raise ValueError("ASR_RESAMPLE_CONTRACT")
    return audio

def run(root,out):
    from faster_whisper import WhisperModel
    from huggingface_hub import snapshot_download
    root,out=Path(root),Path(out);out.mkdir(parents=True,exist_ok=False)
    if (root/"voz.json").is_file():
        receipt=json.loads((root/"voz.json").read_text());wav=root/"voz.wav"
        if receipt.get("device")!="cuda" or receipt.get("reference_conditioning") is not True:raise ValueError("GPU_VOICE_RECEIPT")
        expected_sha=receipt["audio_sha256"]
        summary=json.loads((root/"summary.json").read_text())
        if summary.get("status")!="SYNTHESIS_COMPLETE_PENDING_ASR" or summary.get("audio_sha256")!=expected_sha:raise ValueError("GPU_SUMMARY_BINDING")
    else:
        receipt=json.loads((root/"receipt.json").read_text());wav=root/"voxcpm2-ptbr.wav"
        expected_sha=receipt["sha256"]
    if hashlib.sha256(wav.read_bytes()).hexdigest()!=expected_sha:raise ValueError("AUDIO_HASH")
    folder=snapshot_download(REPO_HF,revision=REVISAO_APROVADA,allow_patterns=list(ARQUIVOS),token=False)
    model=WhisperModel(folder,device="cpu",compute_type="int8",cpu_threads=4)
    audio=pcm_for_asr(wav) if receipt.get("device")=="cuda" else str(wav)
    segments,info=model.transcribe(audio,language="pt",beam_size=5,word_timestamps=True,condition_on_previous_text=False)
    segments=list(segments);transcript=" ".join(s.text.strip() for s in segments)
    words=[{"word":w.word,"start":w.start,"end":w.end} for s in segments for w in (s.words or [])]
    error=wer(receipt["text"],transcript)
    row={"status":"ASR_PASS_PENDING_LISTENING" if error<=.12 and words else "ASR_REVIEW_REQUIRED","audio_sha256":expected_sha,"whisper_revision":REVISAO_APROVADA,"expected":receipt["text"],"transcript":transcript,"wer":error,"words":words,"production_authorized":False,"publish":False}
    (out/"report.json").write_text(json.dumps(row,ensure_ascii=False,indent=2));print("E412_VOICE_ASR",json.dumps({k:v for k,v in row.items() if k!="words" and (os.getenv("CORINGA_ASR_PRIVATE")!="1" or k not in ("expected","transcript"))},ensure_ascii=False),flush=True)
    if row["status"]!="ASR_PASS_PENDING_LISTENING":raise ValueError("VOICE_ASR_REVIEW_REQUIRED")
if __name__=="__main__":run(*sys.argv[1:])
