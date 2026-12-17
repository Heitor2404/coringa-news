import json,zipfile
import pytest
from scripts import e414_voice_delta as D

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

def test_exact_and_changed(tmp_path):
    p=tmp_path/"chunks.zip";req,old,rows=fixture(p)
    a=D.analyze(p,req(old),req(old),expected_audio="test")
    assert a["reused_chunks"]==len(rows) and a["new_chunks"]==0
    assert not a["new_synthesis"] and not a["real_duration_verified"]
    b=D.analyze(p,req("Um roteiro totalmente novo."),req(old),expected_audio="test")
    assert b["reused_chunks"]==0 and b["new_chunks"]>0

def test_hash_binding(tmp_path):
    p=tmp_path/"chunks.zip";req,old,_=fixture(p)
    with pytest.raises(ValueError,match="ARCHIVE_BINDING"):
        D.analyze(p,req(old),req(old),expected_audio="wrong")
    with pytest.raises(ValueError,match="REQUEST_BINDING"):
        D.analyze(p,{**req(old),"text_sha256":"wrong"},req(old),expected_audio="test")
