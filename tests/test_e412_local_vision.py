import base64,pytest
from scripts.e412_local_vision import request_body
def test_only_embedded_jpeg_no_remote_media():
    im=b"\xff\xd8fixture"
    x=request_body("real obligation",[im])
    assert x["messages"][0]["content"][1]["image_url"]["url"]=="data:image/jpeg;base64,"+base64.b64encode(im).decode()
    assert x["response_format"]=={"type":"json_object"}
    with pytest.raises(ValueError):request_body("p",[b"https://external.example/image"])
    with pytest.raises(ValueError):request_body("p",[im]*4)
def test_semantic_label_does_not_promote_context():
    from scripts.e412_local_lab import label
    assert label({"estado":"PERTINENTE_PRIVADO","grau_evidencia":"contexto"})=="CONTEXT"
    assert label({"estado":"INSUFICIENTE"})=="REJECT"
    assert label({})=="UNKNOWN"
