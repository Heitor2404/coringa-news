import copy
import pytest
from scripts.e411_art_handoff import audit
from scripts.e411_art_review_queue import packet

SHA = "a" * 64
def data():
    p = {"schema": "coringa.e411.plano_compositor.v1", "caso": "sample", "estado": "BLOQUEADO",
         "publicar": False, "fps": 30, "quadros": 180, "duracao_s": 6,
         "cenas": [{"unidade": "f1:1", "texto": "Uma explicação", "mostrar": "subject",
         "passagens": ["p1"], "central": True, "de_q": 0, "ate_q": 180,
         "planos": [{"tipo": "photo", "de_q": 0, "ate_q": 90, "sha256": SHA,
         "inicio_na_fonte_s": None, "capacidade_s": 3.8, "pagina": "https://example.org/photo",
         "nivel_triagem": "COMPATIVEL"}, {"tipo": "esquema", "de_q": 90, "ate_q": 180}]}]}
    a = {"publicar": False, "originais": [{"sha256": SHA, "janelas": [{"inicio_s": None, "cap": 3.8}]}]}
    b = {"publicar": False, "caso": {"id": "sample", "fatos": [{"id": "f1", "descricao": "Uma explicação",
        "curadoria_documental": {"estado": "AUTOMATICA_PENDENTE_REVISAO", "texto_revisado": "Uma explicação",
        "fontes": [{"url": "https://example.org/fact", "ancoras": ["Source passage"]}]}}],
        "necessidades": [{"id": "n1_1", "fatos": ["f1"], "mostrar": "subject"}],
        "editorial_asset_first": {"review_units": {"n1_1": "f1:1"}, "complement_units": {}}}}
    c = {"publicar": False, "cobertura_por_metadado": False, "caso": "sample",
         "necessidades": {"n1_1": {"candidatos": [{"inicios": [0.0], "candidato": {
         "aquisicao": {"sha256": SHA, "bytes": 42}, "local_source": "/tmp/image.jpg",
         "pagina": "https://example.org/photo", "url": "https://example.org/image.jpg"}}]}}}
    h = audit(p, a)
    h["case"] = "sample"
    return p, a, b, c, h

def test_exact_media_and_scheme():
    q = packet(*data())
    assert len(q["unique_originals"]) == 1
    assert q["jobs"][0]["need"] == "n1_1"
    assert q["jobs"][1]["action"] == "BUILD_FACT_BOUND_SCHEME"
    assert q["jobs"][1]["source_anchors"][0]["anchors"] == ["Source passage"]
    assert not q["coverage_credit"]

def test_wrong_need_does_not_recover():
    p, a, b, c, h = data()
    b["caso"]["editorial_asset_first"]["review_units"]["n1_1"] = "f2:1"
    assert packet(p, a, b, c, h)["jobs"][0]["action"] == "RECOVER_EXACT_CANDIDATE_BINDING"

def test_wrong_fact_rejected():
    p, a, b, c, h = data()
    b["caso"]["fatos"][0]["descricao"] = "Changed"
    with pytest.raises(ValueError, match="FACT-DIVERGENCE"):
        packet(p, a, b, c, h)

def test_handoff_cannot_change_actions():
    p, a, b, c, h = data()
    h["rows"][0]["action"] = "APPROVED"
    with pytest.raises(ValueError, match="HANDOFF-DIVERGENCE"):
        packet(p, a, b, c, h)

def test_no_anchors_rejected():
    p, a, b, c, h = data()
    b["caso"]["fatos"][0]["curadoria_documental"]["fontes"] = []
    with pytest.raises(ValueError, match="NO-SOURCE"):
        packet(p, a, b, c, h)
