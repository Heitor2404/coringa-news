import pytest
from scripts import e414_delta_transport as T
from scripts import e414_voice_delta as D

def plan(seconds=66):
    s="Uma nova frase."
    return {"rows":[{"key":D.key(s),"text":s,"action":"SYNTHESIZE_ONLY_IF_APPROVED"},
                    {"key":"old","text":"preservada","action":"REUSE_EXACT_PCM"}],
            "projected_seconds":seconds,"projection_status":"MARGIN_PRESENT" if seconds>=63 else "LOW_MARGIN"}

def test_gate_blocks_low_margin(monkeypatch):
    monkeypatch.setenv("CORINGA_E414_GPU_SUBMIT","1")
    with pytest.raises(ValueError,match="INSUFFICIENT_NATURAL_MARGIN"):
        T.submission_gate(plan(61.109))

def test_gate_requires_authorization_and_no_retry(monkeypatch):
    monkeypatch.delenv("CORINGA_E414_GPU_SUBMIT",raising=False)
    with pytest.raises(ValueError,match="EXPLICIT_SUBMISSION"):
        T.submission_gate(plan())
    monkeypatch.setenv("CORINGA_E414_GPU_SUBMIT","1")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT","2")
    with pytest.raises(ValueError,match="RETRY_COLLECT_ONLY"):
        T.submission_gate(plan())
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT","1")
    T.submission_gate(plan())

def test_only_new_unique_and_bound():
    delta=plan()
    delta["rows"].append(dict(delta["rows"][0]))
    assert len(T.new_rows(delta))==1
    delta["rows"][0]["key"]="wrong"
    with pytest.raises(ValueError,match="ROW_BINDING"):T.new_rows(delta)

def test_slug_exact_binding():
    assert T.slug_for({"text_sha256":T.TEXT_SHA})=="coringa-e414-delta-"+T.TEXT_SHA[:20]
    with pytest.raises(ValueError,match="TEXT_HASH"):T.slug_for({"text_sha256":"bad"})
