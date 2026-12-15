import copy
import pytest
from scripts.e411_art_handoff import audit, locator_spec

SHA = "a" * 64
def case():
    media = {"tipo": "video", "de_q": 0, "ate_q": 90, "sha256": SHA,
             "inicio_na_fonte_s": 2, "capacidade_s": 3, "nivel_triagem": "COMPATIVEL"}
    native = {"tipo": "atlas_map", "de_q": 90, "ate_q": 240,
              "lugar": {"titulo": "Local de teste", "lonlat": [10, 20], "fonte": "https://example.org/location"}}
    scene = {"unidade": "f1:1", "de_q": 0, "ate_q": 240, "texto": "Teste", "passagens": ["p1"],
             "central": True, "planos": [media, native]}
    return ({"schema": "coringa.e411.plano_compositor.v1", "publicar": False, "fps": 30,
             "quadros": 240, "duracao_s": 8, "cenas": [scene]},
            {"publicar": False, "originais": [{"sha256": SHA, "janelas": [{"inicio_s": 2, "cap": 3}]}]})

def test_real_contract_no_credit():
    p, a = case()
    q = audit(p, a)
    assert [r["action"] for r in q["rows"]] == ["REVIEW_CANONICAL_PIXELS_AND_RIGHTS", "NATIVE_LOCATOR"]
    assert q["canonical_coverage_seconds"] is None and not q["coverage_credit"]

@pytest.mark.parametrize("delta", [-1, 1])
def test_reject_gap_overlap(delta):
    p, a = case()
    p["cenas"][0]["planos"][1]["de_q"] += delta
    with pytest.raises(ValueError, match="TIMELINE"):
        audit(p, a)

def test_missing_receipt():
    p, a = case()
    a["originais"] = []
    assert audit(p, a)["rows"][0]["action"] == "RECOVER_AUTHENTICATED_WINDOW"

def test_context_not_central():
    p, a = case()
    p["cenas"][0]["planos"][0]["nivel_triagem"] = "CONTEXTO"
    assert audit(p, a)["rows"][0]["action"] == "REVIEW_CENTRAL_CONTEXT_ONLY"

def test_scheme_not_invented():
    p, a = case()
    p["cenas"][0]["planos"][1]["tipo"] = "esquema"
    assert audit(p, a)["rows"][1]["action"] == "REQUEST_FACT_BOUND_SCHEME"

@pytest.mark.parametrize("xy,source", [([180, 90], "https://example.org"), ([float("nan"), 20], "https://example.org"), ([0, 0], "http://example.org"), ([0, 0], "https://user:secret@example.org")])
def test_bad_geography(xy, source):
    with pytest.raises(ValueError):
        locator_spec({"titulo": "Local", "lonlat": xy, "fonte": source})

def test_public_plan_rejected():
    p, a = case()
    p["publicar"] = True
    with pytest.raises(ValueError, match="SCOPE"):
        audit(p, a)
