import pytest
from scripts.e414_delta_operation import validate
from scripts.e414_delta_transport import PLAN_TAG,PLAN_SHA,TEXT_SHA

def test_verify_and_submit_bound():
    d={"schema":"coringa.e414.delta-operation.v1","mode":"verify","publish":False,
       "plan_tag":PLAN_TAG,"plan_sha256":PLAN_SHA,"text_sha256":TEXT_SHA}
    assert validate(d)==d
    assert validate({**d,"mode":"submit"})["mode"]=="submit"
    for bad in ({"publish":True},{"plan_tag":"other"},{"text_sha256":"bad"},{"extra":1}):
        with pytest.raises(ValueError):validate({**d,**bad})

def test_collect_only_exact_receipt():
    d={"schema":"coringa.e414.delta-operation.v1","mode":"collect","publish":False,
       "submission_tag":"review-e414-delta-submission-123-1"}
    assert validate(d)==d
    with pytest.raises(ValueError):validate({**d,"submission_tag":"untrusted"})
    with pytest.raises(ValueError):validate({**d,"mode":"submit"})
