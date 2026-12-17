import json, wave
import pytest
from scripts import e414_voice_delta as D
from scripts.e414_voice_assembly import assemble, pcm
from src.voz_voxcpm_e412 import MODEL_ID
import zipfile
def fixture(path):
    old="Uma frase de exemplo. Outra frase para a narração."
    req=lambda text: {"text":text,"text_sha256":D.sha(text.encode()),"plan_sha256":"p","publish":False,"voice_profile":"CORINGA_VOXCPM2_PTBR_V1"}
    rows=[];parts=[]
    for i,t in enumerate(D.split_script(old)):
        b=bytes([i+1,0])*D.REFERENCE_RATE
        parts.append(b);rows.append({"index":i,"text":t,"key":D.key(t),"frames":D.REFERENCE_RATE,"pcm_sha256":D.sha(b)})
    gap=b"\0"*(2*round(.18*D.REFERENCE_RATE))
    m={"publish":False,"audio_sha256":"test","sample_rate":D.REFERENCE_RATE,"source_text_sha256":D.sha(old.encode()),"pcm_sha256":D.sha(gap.join(parts)),"rows":rows}
    with zipfile.ZipFile(path,"w") as z:
        z.writestr("manifest.json",json.dumps(m))
        for r,b in zip(rows,parts):z.writestr(r["key"]+".pcm",b)
    return req,old,rows



def test_reuse_exact_and_no_padding(tmp_path):
    archive = tmp_path / "chunks.zip"
    req, old, _ = fixture(archive)
    gen = tmp_path / "gen"; gen.mkdir()
    out = tmp_path / "out"
    result = assemble(archive, req(old), req(old), gen, out, expected_audio="test")
    assert result["reused_chunks"] == 1 and result["new_chunks"] == 0
    assert result["duration_s"] == 1 and not result["minimum_met"]
    assert pcm(out / "voz.wav") == bytes([1,0]) * D.REFERENCE_RATE
    assert result["status"] == "BLOCKED_REAL_VOICE_UNDER_60"

def test_new_chunk_binding_and_pcm(tmp_path):
    archive = tmp_path / "chunks.zip"
    req, old, _ = fixture(archive)
    new = "Um roteiro novo."
    gen = tmp_path / "gen"; gen.mkdir()
    folder = gen / D.key(new); folder.mkdir()
    wav = folder / "voz.wav"
    with wave.open(str(wav), "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(D.REFERENCE_RATE)
        f.writeframes(bytes([2,0]) * D.REFERENCE_RATE)
    common = dict(publish=False,audio_sha256=D.sha(wav.read_bytes()),duration_s=1,
                  revision=D.REVISION,reference_sha256=D.REFERENCE_SHA)
    r = dict(**common,text=new,text_sha256=D.sha(new.encode()),model=MODEL_ID,device="cuda",
             reference_conditioning=True,inference_steps=10,tempo_multiplier=1,experimental_profile=False,
             rate=D.REFERENCE_RATE,chunks=[dict(index=0,text=new,duration_s=1,inference_s=2)])
    s = dict(**common,status="SYNTHESIS_COMPLETE_PENDING_ASR")
    (folder/"voz.json").write_text(json.dumps(r)); (folder/"summary.json").write_text(json.dumps(s))
    result = assemble(archive,req(new),req(old),gen,tmp_path/"out",expected_audio="test")
    assert result["new_chunks"] == 1 and result["reused_chunks"] == 0
    assert pcm(tmp_path/"out"/"voz.wav") == bytes([2,0]) * D.REFERENCE_RATE
    r["text"] = "Outra frase."
    (folder/"voz.json").write_text(json.dumps(r))
    with pytest.raises(ValueError,match="NEW_BINDING"):
        assemble(archive,req(new),req(old),gen,tmp_path/"bad",expected_audio="test")

def test_unexpected_files_rejected(tmp_path):
    archive = tmp_path / "chunks.zip"
    req, old, _ = fixture(archive)
    gen = tmp_path / "gen"; gen.mkdir(); (gen/"unexpected").mkdir()
    with pytest.raises(ValueError,match="NEW_SET"):
        assemble(archive,req(old),req(old),gen,tmp_path/"out",expected_audio="test")
