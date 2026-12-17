"""E414: exact PCM delta planning, without submitting or synthesizing audio.
A matching chunk is reusable only with the approved profile, source and hash.
The projection is diagnostic; only measured canonical audio can pass 60s.
"""
import json,zipfile,hashlib,math
from pathlib import Path
from src.voz_voxcpm_e412 import REFERENCE_RATE,REFERENCE_SHA,REVISION,STYLE,split_script

OLD_AUDIO="a71e81cc826914a175bb4d984ae7145985355dc3e84fca8a02edcc4828d1b3d8"
OLD_TEXT="25b1ce62bd457c4028dfd885119b56a955220401377ef27e1370ed7cb2852b75"
TAG="review-e412-full-hydro-measured-49952606091-1"

def sha(b):return hashlib.sha256(b).hexdigest()
def key(text):
    return sha(json.dumps([REVISION,REFERENCE_SHA,STYLE,text,"cuda",10,True,42,"voxcpm-2.0.3"],ensure_ascii=False).encode())

def analyze(archive,request,old_request,*,expected_audio=OLD_AUDIO):
    old=old_request["text"];new=request["text"]
    if (old_request.get("publish") is not False or request.get("publish") is not False
        or request.get("voice_profile")!="CORINGA_VOXCPM2_PTBR_V1"
        or old_request.get("voice_profile")!=request["voice_profile"]
        or sha(old.encode())!=old_request.get("text_sha256")
        or sha(new.encode())!=request.get("text_sha256")):raise ValueError("E414_DELTA_REQUEST_BINDING")
    with zipfile.ZipFile(archive) as z:
        if len(z.namelist())!=len(set(z.namelist())):raise ValueError("E414_DELTA_DUPLICATE_MEMBER")
        m=json.loads(z.read("manifest.json"));rows=m["rows"]
        if (m.get("publish") is not False or m.get("audio_sha256")!=expected_audio
            or m.get("sample_rate")!=REFERENCE_RATE or m.get("source_text_sha256")!=sha(old.encode())
            or [r["text"] for r in rows]!=split_script(old)):raise ValueError("E414_DELTA_ARCHIVE_BINDING")
        pcm=[];by={}
        for i,r in enumerate(rows):
            k=key(r["text"])
            if r["index"]!=i or r["key"]!=k or type(r["frames"]) is not int or r["frames"]<=0:
                raise ValueError("E414_DELTA_CHUNK_ID")
            b=z.read(k+".pcm")
            if len(b)!=r["frames"]*2 or sha(b)!=r["pcm_sha256"]:raise ValueError("E414_DELTA_PCM")
            pcm.append(b);by[k]=r
        gap=b"\0"*(2*round(.18*REFERENCE_RATE))
        if sha(gap.join(pcm))!=m["pcm_sha256"]:raise ValueError("E414_DELTA_REASSEMBLY")
    old_words=len(old.split());old_pcm_s=sum(len(b) for b in pcm)/2/REFERENCE_RATE
    if old_words<=0 or old_pcm_s<=0:raise ValueError("E414_DELTA_EMPTY")
    rate=old_words/old_pcm_s
    result=[];reused_frames=0;new_words=0
    for i,t in enumerate(split_script(new)):
        k=key(t);r=by.get(k)
        if r:
            reused_frames+=r["frames"]
            result.append({"index":i,"text":t,"key":k,"action":"REUSE_EXACT_PCM","frames":r["frames"],"pcm_sha256":r["pcm_sha256"]})
        else:
            new_words+=len(t.split())
            result.append({"index":i,"text":t,"key":k,"action":"SYNTHESIZE_ONLY_IF_APPROVED"})
    if not result:raise ValueError("E414_DELTA_EMPTY")
    projection=reused_frames/REFERENCE_RATE+new_words/rate+max(0,len(result)-1)*.18
    return {"publish":False,"new_synthesis":False,"text_sha256":request["text_sha256"],
            "plan_sha256":request["plan_sha256"],"reused_chunks":sum(r["action"]=="REUSE_EXACT_PCM" for r in result),
            "new_chunks":sum(r["action"]!="REUSE_EXACT_PCM" for r in result),
            "reused_seconds":round(reused_frames/REFERENCE_RATE,3),"projected_seconds":round(projection,3),
            "observed_old_words_per_pcm_second":round(rate,4),"real_duration_verified":False,
            "projection_status":"BELOW_60" if projection<60 else "LOW_MARGIN" if projection<63 else "MARGIN_PRESENT",
            "rows":result}

def main():
    from scripts.e412_full_documentary import PLAN
    from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,C
    from scripts.retomar_lancamento_e406 import localizar_por_tag
    client=LeituraExata()
    repo=client.get("/repos/"+C.REPO)
    if repo.get("private") is not True or repo.get("id")!=1454059520:raise ValueError("E414_DELTA_VAULT")
    root=PLAN.parent
    t=TransporteHistorico(client,localizar_por_tag(client,TAG,paginas=10),TAG)
    archive=t.baixar("chunks.zip",root/"original-chunks.zip")
    tag="review-e412-full-hydro-plan-49942200526-1"
    p=TransporteHistorico(client,localizar_por_tag(client,tag,paginas=10),tag)
    previous=json.loads(Path(p.baixar("request.json",root/"old-request.json")).read_text())
    if previous.get("text_sha256")!=OLD_TEXT:raise ValueError("E414_DELTA_OLD_TEXT")
    result=analyze(archive,json.loads(PLAN.read_text()),previous)
    (root/"voice-delta-private.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
    public={k:v for k,v in result.items() if k!="rows"}
    (root/"voice-delta-status.json").write_text(json.dumps(public,ensure_ascii=False,indent=2))
    print("E414_VOICE_DELTA",json.dumps(public),flush=True)

if __name__=="__main__":main()
