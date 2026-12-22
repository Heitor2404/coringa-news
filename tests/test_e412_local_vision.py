import base64,pytest
from scripts.e412_local_vision import request_body
def test_only_embedded_jpeg_no_remote_media():
    im=b"\xff\xd8fixture"
    x=request_body("real obligation",[im])
    assert x["messages"][0]["content"][1]["image_url"]["url"]=="data:image/jpeg;base64,"+base64.b64encode(im).decode()
    assert x["response_format"]["type"]=="json_object" and x["response_format"]["schema"]["additionalProperties"] is False
    with pytest.raises(ValueError):request_body("p",[b"https://external.example/image"])
    with pytest.raises(ValueError):request_body("p",[im]*4)
def test_semantic_label_does_not_promote_context():
    from scripts.e412_local_lab import label
    assert label({"estado":"PERTINENTE_PRIVADO","grau_evidencia":"contexto"})=="CONTEXT"
    assert label({"estado":"INSUFICIENTE"})=="REJECT"
    assert label({})=="UNKNOWN"

def test_video_schema_bounded_one_window_and_no_forced_positive():
    from scripts.e412_local_schema import response_schema
    s=response_schema("REGRAS POR JANELA: evidencia_direta correspondencia_acao sujeito_visivel",3)
    rows=s["properties"]["janelas"]
    assert rows["minItems"]==rows["maxItems"]==1
    p=rows["prefixItems"][0]["properties"]["resposta"]["properties"]
    assert "insuficiente" in p["veredito"]["enum"] and p["pontos"]["minItems"]==3
    assert [x["properties"]["indice"]["const"] for x in p["pontos"]["prefixItems"]]==[0,1,2]
    assert p["pontos"]["prefixItems"][0]["properties"]["elementos"]["maxItems"]==2
    assert {"type":"null"} in p["evidencia_direta"]["anyOf"]
    assert "ancoragem_visual" not in p

def test_objective_controls_distinguish_known_relative_motion():
    from scripts.e412_objective_controls import fixtures,score
    q=list(fixtures())
    assert [x[:2] for x in q]==[("object_crosses_post",True),("camera_translation_only",False)]
    assert all(len(set(x[2]))==3 for x in q)
    positive={"veredito":"pertinente","natureza_visual":"ilustracao","correspondencia_acao":{"estado":"direta"}}
    negative={"veredito":"insuficiente","natureza_visual":"ilustracao","correspondencia_acao":{"estado":"nao_corresponde"}}
    assert score(positive,True)["pass"] and score(negative,False)["pass"]
    assert not score(positive,False)["pass"] and not score(negative,True)["pass"]
    assert not score({},False)["pass"]


def test_relative_motion_v2_schema_and_strict_score():
    from scripts.e412_relative_motion_lab import fixtures,score,PROMPT
    from scripts.e412_local_schema import response_schema
    from jsonschema import validate,ValidationError
    schema=response_schema(PROMPT,3)
    cases=list(fixtures())
    assert len(cases)==4 and all(len(set(images))==3 for _,images,_ in cases)
    for _,_,expected in cases:
        answer={**expected,"explanation":"The relative positions are visible."}
        validate(answer,schema)
        assert score(answer,expected)
        wrong={**answer,"positions":["uncertain"]*3}
        assert not score(wrong,expected)
        with pytest.raises(ValidationError):
            validate({**answer,"bbox_xy":[0,0,200,300]},schema)
    with pytest.raises(ValueError):
        response_schema(PROMPT,1)
    assert not score({},cases[0][2])


def test_contact_sheet_and_temporal_derivation():
    from scripts.e412_relative_motion_lab import fixtures,sheet,derive_action,SHEET_PROMPT
    from scripts.e412_local_schema import response_schema
    from jsonschema import validate
    from PIL import Image
    import io
    schema=response_schema(SHEET_PROMPT,1)
    for _,images,expected in fixtures():
        with Image.open(io.BytesIO(sheet(images))) as im:
            assert im.size==(680,1116)
        validate({"positions":expected["positions"]},schema)
        assert derive_action(expected["positions"])==expected["action"]
    assert derive_action(["left","right","left"])=="uncertain"
    assert derive_action(["uncertain"]*3)=="uncertain"
