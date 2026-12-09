import json
import pytest
from scripts import qa_replay_artistico_e406 as A
from scripts import integral_preservado_e406 as I

def test_only_exact_source_and_negative_baseline():
    p={'schema':I.SCHEMA,'id':'e406-artistica-jubartes-48272780955','case':'jubartes','run_id':A.SOURCE_RUN,'commit':A.SOURCE_COMMIT,'publish':False}
    A.validar_pedido(I.validar(p))
    for k,v in [('run_id',A.BASELINE_RUN),('case','estuario'),('publish',True),('commit','a'*12)]:
        with pytest.raises(ValueError):A.validar_pedido({**p,k:v})

def test_voice_must_be_same_pcm(tmp_path,monkeypatch):
    (tmp_path/'origem-replay-artistico.json').write_text(json.dumps({'raw_voice_pcm_sha256':'raw','baseline_master_pcm_sha256':'master','publish':False}))
    (tmp_path/'voz-reaproveitamento-e406.json').write_text(json.dumps({'reaproveitada':True}))
    monkeypatch.setattr(A,'pcm_sha',lambda p:'raw' if p.name.endswith('-raw.wav') else 'master')
    A.confirmar_voz(tmp_path)
    assert A.ler(tmp_path/'origem-replay-artistico.json')['raw_voice_unchanged']
    monkeypatch.setattr(A,'pcm_sha',lambda p:'different')
    with pytest.raises(ValueError,match='VOZ-ALTERADA'):A.confirmar_voz(tmp_path)
