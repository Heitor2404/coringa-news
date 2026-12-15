import json
import hashlib
from pathlib import Path
import pytest
from scripts.e411_proportion import propose
from scripts.e411_source_checkpoint import checkpoint,verify

def fact(text,anchor):
    return {"id":"f1","descricao":text,"curadoria_documental":{"texto_revisado":text,"fontes":[{"url":"https://example.org","ancoras":[anchor]}]}}
def scene(text):return {"unidade":"f1:1","texto":text}

def test_fraction_anchor():
    t="Cerca de dois terços da população."
    p=propose(scene(t),fact(t,"Approximately two-thirds of the population."),138)
    assert (p["numerator"],p["denominator"],p["approximate"])==(2,3,True)
    assert p["semantic_review"]=="PENDING" and not p["coverage_credit"]

@pytest.mark.parametrize("t,anchor",[("Dois terços da população.","One third of the population."),("Mais de dois terços da população.","Two-thirds"),("Não foi metade.","Half"),("Uma relação abstrata.","Half")])
def test_refuses_unanchored_or_ambiguous(t,anchor):
    assert propose(scene(t),fact(t,anchor),138) is None

def fixture(root):
    root.mkdir()
    raw=root/"original.jpg";raw.write_bytes(b"fixture")
    d=hashlib.sha256(raw.read_bytes()).hexdigest()
    p={"schema":"coringa.e411.plano_compositor.v1","caso":"test","estado":"PLANO_EXECUTAVEL","publicar":False,"fps":30,"quadros":90,"duracao_s":3,"cenas":[{"unidade":"f1:1","texto":"Fato","mostrar":"imagem","passagens":["p"],"central":True,"de_q":0,"ate_q":90,"planos":[{"tipo":"photo","de_q":0,"ate_q":90,"sha256":d,"inicio_na_fonte_s":None,"capacidade_s":3.8,"nivel_triagem":"COMPATIVEL"}]}]}
    a={"publicar":False,"originais":[{"sha256":d,"janelas":[{"inicio_s":None,"cap":3.8}]}]}
    r={"caso":"test","publicar":False,"cobertura_por_metadado":False,"necessidades":{"n1_1":{"candidatos":[{"candidato":{"local_source":str(raw),"aquisicao":{"sha256":d,"bytes":7}}}]}}}
    for name,v in [("plano-compositor",p),("aquisicao",a),("revisao-dirigida-candidatos",r)]:
        (root/(name+".json")).write_text(json.dumps(v))
    return d,raw

def test_checkpoint_reuse_and_tamper(tmp_path):
    root=tmp_path/"in";out=tmp_path/"out";d,raw=fixture(root)
    assert len(checkpoint(root,out)["originals"])==1
    assert checkpoint(root,out)["missing"]==[]
    assert verify(out,root/"plano-compositor.json")["missing"]==[]
    (out/d).write_bytes(b"changed")
    with pytest.raises(ValueError,match="RESTORE-BYTES"):verify(out,root/"plano-compositor.json")

def test_checkpoint_does_not_accept_outside_root(tmp_path):
    root=tmp_path/"in";out=tmp_path/"out";d,raw=fixture(root)
    outside=tmp_path/"elsewhere";raw.rename(outside);raw.symlink_to(outside)
    assert checkpoint(root,out)["missing"]==[d]


def test_partial_checkpoint_preserves_verified_subset(tmp_path):
    root=tmp_path/"in";out=tmp_path/"out";d,raw=fixture(root)
    raw.unlink()
    m=checkpoint(root,out)
    assert m["missing"]==[d] and m["originals"]=={}
    assert verify(out,root/"plano-compositor.json")["missing"]==[d]

def test_checkpoint_rejects_parent_output(tmp_path):
    root=tmp_path/"in";d,raw=fixture(root)
    with pytest.raises(ValueError,match="OUTPUT-SEPARATE"):
        checkpoint(root,tmp_path)
