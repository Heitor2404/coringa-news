import json,zipfile
from pathlib import Path
import pytest
from PIL import Image
from scripts.e411_reel_audit import timeline,metrics,sample_frames,unpack,FIXED

def fixture():
    r={"status":"SILENT_PRIVATE_REEL_TECHNICAL","publish":False,"coverage_credit":False,"voice":False,"frames":1800,"duration_s":60,"shots":1}
    b={"publish":False,"coverage_credit":False,"bindings":[{"frames":[0,1800],"shot":"s1","source_sha256":"a"*64,"coverage_credit":False}]}
    p={"private_review_only":True,"shots":[{"id":"s1","start":0,"end":60}]}
    return r,b,p

def test_timeline():
    r,b,p=fixture()
    assert len(timeline(r,b,p))==1
    b["bindings"][0]["frames"][0]=1
    with pytest.raises(ValueError,match="TIMELINE"):timeline(r,b,p)

def test_no_approval():
    r,b,p=fixture();r["coverage_credit"]=True
    with pytest.raises(ValueError,match="SCOPE"):timeline(r,b,p)

def test_pixel_proxy():
    assert metrics(Image.new("RGB",(20,30),"black"))["dark_fraction"]==1
    assert metrics(Image.new("RGB",(20,30),"white"))["middle_dark_fraction"]==0
    assert sample_frames(0,1)==[0,0,0]

def test_archive_rejects_traversal(tmp_path):
    z=tmp_path/"x.zip"
    with zipfile.ZipFile(z,"w") as f:
        for n in FIXED:f.writestr(n,"abc")
        f.writestr("../unsafe","x")
    with pytest.raises(ValueError,match="UNSAFE"):unpack(z,tmp_path/"out")

def test_archive_selective(tmp_path):
    z=tmp_path/"x.zip"
    with zipfile.ZipFile(z,"w") as f:
        for n in FIXED:f.writestr(n,"abc")
        f.writestr("e411-review-ready/samples/001-00-0.png","x")
        f.writestr("irrelevant.json","x")
    root=unpack(z,tmp_path/"out")
    assert all((root/n).is_file() for n in FIXED)
    assert not (root/"irrelevant.json").exists()
