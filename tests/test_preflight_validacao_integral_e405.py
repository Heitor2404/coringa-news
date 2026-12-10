import copy,json
from pathlib import Path
import pytest
from scripts.preflight_validacao_integral_e405 import preflight
def spec():return json.loads(Path('benchmarks/e405/validacao_integral_nova.json').read_text())
def test_fresh_drafts_never_claim_coverage():
    q=preflight(spec())
    assert len(q['cases'])>=3 and q['production_hold'] and not q['voice_authorized']
    assert all(x['verified_media_s']==0 and x['measured_duration_s'] is None and x['ordinary_shot_envelope_s']>=60 for x in q['cases'])
def test_reject_stale_or_repeated_obligations():
    s=spec();s['cases'][0]['necessidades'][0]['candidatos_historicos']=[{'sha256':'old'}]
    with pytest.raises(ValueError,match='HISTORICO'):preflight(s)
    s=spec();s['cases'][0]['chapters'][1]['needs'][0]=s['cases'][0]['chapters'][0]['needs'][0]
    with pytest.raises(ValueError,match='CAPITULOS'):preflight(s)


def test_reject_format_only_query_variants():
    s=spec()
    s['cases'][0]['necessidades'][0]['consultas_en']=['river mouth vertical','river mouth vertical footage']
    with pytest.raises(ValueError,match='CONSULTAS-DUPLICADAS'):preflight(s)
