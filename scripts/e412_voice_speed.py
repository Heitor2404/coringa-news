"""Compare short voice candidates with identical text; no automatic promotion."""
import json,sys,time
from pathlib import Path
from scripts.e412_voxcpm_cpu import load_model,TEXT
from src.voz_voxcpm_e412 import synthesize
from scripts.e412_voice_asr import wer
from scripts.modelo_whisper_e407 import REPO_HF,REVISAO_APROVADA,ARQUIVOS
def run(ref,out):
    from faster_whisper import WhisperModel
    from huggingface_hub import snapshot_download
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    start=time.monotonic();model=load_model(out/"inventory.json");load_s=time.monotonic()-start
    results=[]
    for name,use_ref,steps in [("seeded-style-6",False,6),("reference-6",True,6)]:
        p=out/(name+".wav")
        r=synthesize(TEXT,p,ref,model=model,experimental_reference=use_ref,experimental_steps=steps,chunk_cache=out/"cache")
        seconds=sum(x["inference_s"] for x in r["chunks"])
        results.append({"profile":name,"audio":p.name,"duration_s":r["duration_s"],"inference_s":seconds,"rtf":seconds/r["duration_s"]})
        (out/"report.json").write_text(json.dumps({"load_s":load_s,"results":results,"production_authorized":False},indent=2))
    replay=synthesize(TEXT,out/"cache-replay.wav",ref,model=model,experimental_reference=False,experimental_steps=6,chunk_cache=out/"cache")
    if not all(x["cache_hit"] for x in replay["chunks"]):raise ValueError("VOICE_CACHE_NOT_REUSED")
    del model
    folder=snapshot_download(REPO_HF,revision=REVISAO_APROVADA,allow_patterns=list(ARQUIVOS),token=False)
    asr=WhisperModel(folder,device="cpu",compute_type="int8",cpu_threads=4)
    for r in results:
        seg,_=asr.transcribe(str(out/r["audio"]),language="pt",beam_size=5,condition_on_previous_text=False)
        tr=" ".join(s.text.strip() for s in seg)
        r.update(transcript=tr,wer=wer(TEXT,tr),review="PENDING_LISTENING")
    report={"load_s":load_s,"results":results,"cache_replay_s":sum(x["inference_s"] for x in replay["chunks"]),"production_authorized":False,"status":"COMPARISON_ONLY"}
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2));print("E412_VOICE_SPEED",json.dumps(report,ensure_ascii=False),flush=True)
if __name__=="__main__":run(*sys.argv[1:])
