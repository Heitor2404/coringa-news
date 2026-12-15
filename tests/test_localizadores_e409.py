from scripts.qa_e409_localizadores import unwrap,viewport,merc
import pytest

def test_pacific_uses_continuous_longitude():
    assert unwrap(-175.3841,60,300)==pytest.approx(184.6159)
    assert unwrap(-152,60,300)==208
    points=[{'lon':-175.3841,'lat':-20.5532},{'lon':-152,'lat':63.8333}]
    b,p=viewport(points,(60,-85,300,85),85)
    assert p[0][1]>p[1][1] and p[0][0]<p[1][0]
    assert (b[2]-b[0])*360<180

def test_reject_missing_base():
    with pytest.raises(ValueError):unwrap(-30,60,300)
    with pytest.raises(ValueError):merc(90)
