import hashlib
import json
import zipfile
from pathlib import Path
import pytest
from scripts.e411_restore import unpack
from scripts.e411_source_checkpoint import checkpoint

def package(tmp_path):
    root=tmp_path/"original";root.mkdir()
    raw=root/"original.jpg";raw.write_bytes(b"fixture");d=hashlib.sha256(raw.read_bytes()).hexdigest()
    p={"schema":"coringa.e411.plano_compositor.v1","caso":"test","estado":"PLANO_EXECUTAVEL","publicar":False,"fps":30,"quadros":90,"duracao_s":3,"cenas":[{"unidade":"f1:1","texto":"Fato","mostrar":"imagem","passagens":["p"],"central":True,"de_q":0,"ate_q":90,"planos":[{"tipo":"photo","de_q":0,"ate_q":90,"sha256":d,"inicio_na_fonte_s":None,"capacidade_s":3.8,"nivel_triagem":"COMPATIVEL"}]}]}
    a={"publicar":False,"originais":[{"sha256":d,"janelas":[{"inicio_s":None,"cap":3.8}]}]}
    r={"caso":"test","publicar":False,"cobertura_por_metadado":False,"necessidades":{"n1_1":{"candidatos":[{"candidato":{"local_source":str(raw),"aquisicao":{"sha256":d,"bytes":7}}}]}}}
    for name,v in [("plano-compositor",p),("aquisicao",a),("revisao-dirigida-candidatos",r)]:
        (root/(name+".json")).write_text(json.dumps(v))
    selected=tmp_path/"selected";checkpoint(root,selected)
    for n in ("brief.json","resultado.json"):
        (root/n).write_text("{}")
    archive=tmp_path/"source.zip"
    with zipfile.ZipFile(archive,"w") as z:
        for p in root.glob("*.json"):z.write(p,p.name)
        for p in selected.iterdir():z.write(p,"selected/"+p.name)
    return archive,selected/"manifest.json",d

def test_restore_exact(tmp_path):
    archive,manifest,d=package(tmp_path)
    dest=tmp_path/"restored";q=unpack(archive,dest,manifest)
    assert q["originals"][d]["bytes"]==7 and (dest/"selected"/d).read_bytes()==b"fixture"
    assert not q["coverage_credit"]

def test_restore_zip_slip(tmp_path):
    archive,manifest,d=package(tmp_path)
    with zipfile.ZipFile(archive,"a") as z:z.writestr("../escape","bad")
    with pytest.raises(ValueError,match="UNEXPECTED-FILE"):unpack(archive,tmp_path/"restored",manifest)
    assert not (tmp_path/"escape").exists() and not (tmp_path/"restored").exists()

def test_restore_wrong_external_manifest(tmp_path):
    archive,manifest,d=package(tmp_path)
    m=json.loads(manifest.read_text());m["case"]="other";manifest.write_text(json.dumps(m))
    with pytest.raises(ValueError,match="MANIFEST-SHA"):unpack(archive,tmp_path/"restored",manifest)

def test_restore_wrong_source_bytes(tmp_path):
    archive,manifest,d=package(tmp_path)
    broken=tmp_path/"broken.zip"
    with zipfile.ZipFile(archive) as src,zipfile.ZipFile(broken,"w") as dest:
        for n in src.namelist():dest.writestr(n,b"changed" if n=="selected/"+d else src.read(n))
    with pytest.raises(ValueError,match="RESTORE-BYTES"):unpack(broken,tmp_path/"restored",manifest)

def test_reviewer_no_implicit_authorization(tmp_path):
    from scripts.e411_canonical_review import execute
    with pytest.raises(ValueError,match="AUTHORIZED-REVIEWER"):execute(tmp_path,tmp_path/"out",ask=None,max_calls=10)


def test_optional_producer_cache_not_extracted(tmp_path,monkeypatch):
    from scripts import e411_restore as R
    archive,manifest,d=package(tmp_path)
    # Real producer copies *.json, including compound cache names. Exercise
    # both dot-separated cache names and optional metadata over the limit.
    with zipfile.ZipFile(archive,"a") as z:
        z.writestr("portfolio.web-aberta.json",b"{}")
        z.writestr("portfolio_água.json",b"{}")
        z.writestr("portfolio.json",b"x"*4096)
    monkeypatch.setattr(R,"MAX_JSON",2048)
    dest=tmp_path/"restored"
    q=unpack(archive,dest,manifest)
    assert (dest/"resultado.json").is_file()
    assert not (dest/"portfolio.json").exists()
    assert len(json.loads((dest/"restore-inventory.json").read_text())["skipped_optional"])==3
    assert q["originals"][d]["bytes"]==7

def test_missing_core_result_rejected(tmp_path):
    archive,manifest,d=package(tmp_path)
    bad=tmp_path/"missing.zip"
    with zipfile.ZipFile(archive) as src,zipfile.ZipFile(bad,"w") as dst:
        for n in src.namelist():
            if n!="resultado.json":dst.writestr(n,src.read(n))
    with pytest.raises(ValueError,match="INCOMPLETE"):unpack(bad,tmp_path/"restored",manifest)

def test_unsafe_optional_json_rejected(tmp_path):
    archive,manifest,d=package(tmp_path)
    with zipfile.ZipFile(archive,"a") as z:z.writestr("a/../portfolio.json","{}")
    with pytest.raises(ValueError,match="UNEXPECTED-FILE"):unpack(archive,tmp_path/"restored",manifest)

def test_checkpoint_preserves_nonselected_admitted_original(tmp_path):
    from scripts.e411_source_checkpoint import verify
    archive,manifest,d=package(tmp_path)
    root=tmp_path/"original"
    extra=root/"extra.jpg";extra.write_bytes(b"new alternative")
    h=hashlib.sha256(extra.read_bytes()).hexdigest()
    a=json.loads((root/"aquisicao.json").read_text())
    a["originais"].append({"sha256":h,"janelas":[{"inicio_s":None,"cap":3.8}]})
    (root/"aquisicao.json").write_text(json.dumps(a))
    p={"publish":False,"coverage_credit":False,"case":"test","assets":[{"candidate":{"local_source":str(extra),"aquisicao":{"sha256":h,"bytes":extra.stat().st_size}}}]}
    (root/"portfolio-revisavel-e412.json").write_text(json.dumps(p))
    selected=tmp_path/"expanded";q=checkpoint(root,selected)
    assert set(q["originals"])=={d,h} and q["alternative_sha256"]==[h]
    assert verify(selected,root/"plano-compositor.json")["total_bytes"]==7+extra.stat().st_size
    zpath=tmp_path/"expanded.zip"
    with zipfile.ZipFile(zpath,"w") as z:
        for f in root.glob("*.json"):z.write(f,f.name)
        for f in selected.iterdir():z.write(f,"selected/"+f.name)
    dest=tmp_path/"expanded-restored"
    assert set(unpack(zpath,dest,selected/"manifest.json")["originals"])=={d,h}
    assert (dest/"selected"/h).read_bytes()==extra.read_bytes()
