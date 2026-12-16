"""New script with reference-conditioned voice; validate real timing through canonical API."""
import json,sys
from pathlib import Path
from src.voz_voxcpm_e412 import synthesize
from scripts.e412_voice_asr import wer
from scripts.modelo_whisper_e407 import REPO_HF,REVISAO_APROVADA,ARQUIVOS
TEXT="Uma turbina transforma o movimento da água em rotação. A água passa por canais cuidadosamente projetados e pressiona as pás, fazendo o eixo girar. O gerador aproveita esse movimento para produzir eletricidade. Em uma usina reversível, o mesmo princípio pode funcionar no sentido contrário. Quando sobra energia na rede, a água é bombeada para um reservatório mais alto. Depois, ela desce novamente para ajudar a atender ao aumento da demanda."
def run(ref,out):
    from huggingface_hub import snapshot_download
    from faster_whisper import WhisperModel
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    wav=out/"voz.wav";r=synthesize(TEXT,wav,ref)
    folder=snapshot_download(REPO_HF,revision=REVISAO_APROVADA,allow_patterns=list(ARQUIVOS),token=False)
    model=WhisperModel(folder,device="cpu",compute_type="int8",cpu_threads=4)
    seg,_=model.transcribe(str(wav),language="pt",beam_size=5,word_timestamps=True,condition_on_previous_text=False)
    seg=list(seg);transcript=" ".join(s.text.strip() for s in seg);error=wer(TEXT,transcript)
    words=[{"word":w.word,"start":w.start,"end":w.end} for s in seg for w in (s.words or [])]
    report={"status":"PASS_PENDING_VOICE_CONSISTENCY_LISTENING" if error<=.12 and words else "REVIEW_REQUIRED","wer":error,"transcript":transcript,"words":words,"duration_s":r["duration_s"],"chunks":len(r["chunks"]),"reference_sha256":r["reference_sha256"],"audio_sha256":r["audio_sha256"],"publish":False}
    (out/"asr.json").write_text(json.dumps(report,ensure_ascii=False,indent=2));print("E412_REFERENCE_VOICE",json.dumps({k:v for k,v in report.items() if k!="words"},ensure_ascii=False),flush=True)
    if error>.12 or not words:raise ValueError("VOICE_ASR_REVIEW")
if __name__=="__main__":run(*sys.argv[1:])
