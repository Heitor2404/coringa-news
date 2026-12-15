from src.v4.autonomia_e411.admissao import admit
from scripts.e411_rights_repair import delivery_ok,select,exact_candidate

def test_ambiguous_inaturalist_code_not_inferred():
    c={"fonte":"inaturalist","pagina":"https://www.inaturalist.org/observations/12","credito":"Author","licenca":"CC-BY"}
    assert admit(c,{"sha256":"a"*64})==(None,"PHOTO_LICENSE_VERSION_UNVERIFIED")

def test_canonical_license_admits_but_does_not_clear():
    c={"fonte":"commons","pagina":"https://commons.wikimedia.org/wiki/File:Test.jpg","credito":"Author","licenca":"Public domain"}
    asset,error=admit(c,{"sha256":"a"*64})
    assert error is None and asset["rights_status"]=="REVIEW_PENDING"
    assert delivery_ok(c,asset)
    c["licenca"]="CC BY 4.0"
    asset,error=admit(c,{"sha256":"a"*64})
    assert error is None and not delivery_ok(c,asset)

def test_selection_never_includes_blocked():
    r={"frames":[0,90],"credit":"Author","license":"Public domain","page":"https://example.org/a","private_excerpt_eligible":True}
    rows=[r,{**r,"frames":[90,180],"private_excerpt_eligible":False},{**r,"frames":[180,270]}]
    chosen,credits=select(rows)
    assert chosen==[rows[0],rows[2]] and len(credits)==1

def test_exact_page_and_window():
    c={"aquisicao":{"sha256":"a"*64},"pagina":"https://example.org/a"}
    refs={"necessidades":{"n2_1":{"candidatos":[{"candidato":c,"inicios":[0.0]}]}}}
    p={"sha256":"a"*64,"pagina":c["pagina"],"inicio_na_fonte_s":None}
    assert exact_candidate(refs,{"unidade":"f2:1"},p)==c
    assert exact_candidate(refs,{"unidade":"f2:1"},{**p,"pagina":"https://example.org/b"}) is None

def test_real_discontinuous_cfr_excerpt(tmp_path):
    import subprocess
    from scripts.e411_rights_repair import encode_excerpt
    from scripts.e411_private_reel import video_stream
    from fractions import Fraction
    # Nonadjacent windows with an awkward frame count expose the MP4
    # final-frame duration and timestamp quantization regression.
    source=tmp_path/"source.mp4";dest=tmp_path/"excerpt.mp4"
    subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=s=160x284:r=30","-t","3",
                    "-c:v","libx264","-threads","1",str(source)],check=True)
    assert encode_excerpt(source,dest,[(0,15),(40,63)])==38
    v,q=video_stream(dest,count=True)
    assert int(v["nb_read_frames"])==38 and Fraction(v["avg_frame_rate"])==30
    assert abs(float(v["duration"])-38/30)<.001
    assert not any(s["codec_type"]=="audio" for s in q["streams"])

def test_excerpt_rejects_overlapping_ranges(tmp_path):
    import pytest
    from scripts.e411_rights_repair import encode_excerpt
    with pytest.raises(ValueError,match="RANGES"):
        encode_excerpt(tmp_path/"unused.mp4",tmp_path/"out.mp4",[(0,20),(15,30)])
