import pytest
from scripts.e414_render_private import validate

def test_exact_private_render_scope():
    d={"schema":"coringa.e414.render-private.v1","publish":False,"voice_tag":"review-e414-delta-voice-123-1",
       "plan_sha256":"a"*64,"text_sha256":"b"*64}
    assert validate(d)==d
    for change in ({"publish":True},{"voice_tag":"untrusted"},{"plan_sha256":"bad"},{"new_voice":True}):
        with pytest.raises(ValueError):validate({**d,**change})
