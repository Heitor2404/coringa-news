import hashlib
import json
import pytest
from scripts.e411_private_reel import ready,prepare
from scripts.e411_source_checkpoint import checkpoint

def sample(tmp_path,kind="photo",state="PLANO_EXECUTAVEL",frames=1800):
    from PIL import Image
    root=tmp_path/"root";root.mkdir()
    source=root/"img.jpg";Image.new("RGB",(1280,720),(31,90,122)).save(source)
    d=hashlib.sha256(source.read_bytes()).hexdigest()
    scenes=[]
    # Real contract uses distinct original windows, but still photos have
    # null source offsets. This fixture is only a preparation test.
    for i in range(frames//90):
        a=i*90;b=a+90
        scenes.append({"unidade":f"f{i+1}:1","ordem":i+1,"texto":"Frase de teste.","mostrar":"test","central":True,"passagens":["p"],
          "de_q":a,"ate_q":b,"planos":[{"tipo":kind,"sha256":d,"inicio_na_fonte_s":None,"capacidade_s":3.8,
              "de_q":a,"ate_q":b,"nivel_triagem":"COMPATIVEL","pagina":"https://example.org","fonte":"test"}]})
    plan={"schema":"coringa.e411.plano_compositor.v1","caso":"test","titulo":"Teste","estado":state,"publicar":False,
          "fps":30,"quadros":frames,"duracao_s":frames/30,"cenas":scenes}
    acq={"publicar":False,"originais":[{"sha256":d,"janelas":[{"inicio_s":None,"cap":3.8}]}]}
    refs={"caso":"test","publicar":False,"cobertura_por_metadado":False,"necessidades":{"n1_1":{"candidatos":[{"candidato":{"local_source":str(source),"aquisicao":{"sha256":d,"bytes":source.stat().st_size}}}]}}}
    for name,value in [("plano-compositor",plan),("aquisicao",acq),("revisao-dirigida-candidatos",refs)]:
        (root/(name+".json")).write_text(json.dumps(value))
    return root,plan,acq,d

def test_real_photo_preparation_no_fake_roi(tmp_path):
    root,p,a,d=sample(tmp_path)
    selected=tmp_path/"selected";checkpoint(root,selected)
    out=tmp_path/"out";q=prepare(root,selected,out,tmp_path/"public")
    assert q["status"]=="READY_FOR_SILENT_DIAGNOSTIC" and q["frames"]==1800
    props=json.loads((out/"props.json").read_text())
    assert props["private_review_only"] and not props.get("scene_narration_asset")
    assert all(s["photo_framing"]=="integral" and "photo_crop_preview" not in s for s in props["shots"])
    assert len(list((tmp_path/"public").iterdir()))==1
    assert not q["coverage_credit"]

def test_blocked_not_promoted(tmp_path):
    root,p,a,d=sample(tmp_path,state="BLOQUEADO")
    assert ready(p,a,{"missing":[]})=="EDITORIAL_PLAN_BLOCKED"

def test_below_60(tmp_path):
    root,p,a,d=sample(tmp_path,frames=1710)
    assert ready(p,a,{"missing":[]})=="BELOW_60_SECONDS"

def test_missing_source(tmp_path):
    root,p,a,d=sample(tmp_path)
    assert ready(p,a,{"missing":[d]})=="MISSING_ORIGINAL_BYTES"

def test_native_not_silently_dropped(tmp_path):
    root,p,a,d=sample(tmp_path)
    p["cenas"][0]["planos"][0]["tipo"]="esquema"
    assert ready(p,a,{"missing":[]})=="NATIVE_COMPLEMENTS_PENDING"


def test_target_shortfall_only():
    from scripts.e411_private_reel import target_shortfall_only
    plan={"caso":"test","estado":"BLOQUEADO","quadros":1889,"duracao_s":62.97,"cenas":[{"planos":[{"tipo":"video"}]}]}
    result={"caso":"test","estado":"BLOQUEADO","publicar":False,"credito_cobertura_canonica":False,
        "brief_canonico":{"valido":True},"plano":{"duracao_s":62.97,"cenas":1,"planos":1,"real_s":63.03,"direto_s":56.49},
        "bloqueios":[{"causa":"LIMITACAO_TEMPORAL","motivo":"fala com imagem soma 63.46 s de 65.0 s"}]}
    assert target_shortfall_only(plan,result)
    assert plan["estado"]=="BLOQUEADO"
    result["bloqueios"].append({"causa":"LIMITACAO_TEMPORAL","motivo":"frase central sem imagem"})
    assert not target_shortfall_only(plan,result)
    result["bloqueios"].pop()
    plan["quadros"]=1799
    assert not target_shortfall_only(plan,result)
    plan["quadros"]=1889
    result["plano"]["direto_s"]=10
    assert not target_shortfall_only(plan,result)
