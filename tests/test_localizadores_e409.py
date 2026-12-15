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

def test_four_pacific_labels_fit_simultaneously():
    import json
    from pathlib import Path
    from PIL import Image,ImageDraw,ImageFont
    from scripts.qa_e409_localizadores import layout_labels,W,H,TOP,BOTTOM
    q=json.loads(Path('benchmarks/e409/localizadores_comerciais_20261214.json').read_text())
    s=next(x for x in q['cases'] if x['id']=='tonga_pacifico_registros')
    _,pixels=viewport(s['points'],(60,-85,300,85),s['min_width_deg'])
    draw=ImageDraw.Draw(Image.new('RGB',(W,H)))
    font=ImageFont.truetype('DejaVuSans-Bold.ttf',29)
    r=layout_labels(s['points'],pixels,font,draw)
    assert len(r)==4
    for i,a in enumerate(r):
        assert 12<=a[0]<a[2]<=W-12 and TOP+12<=a[1]<a[3]<=BOTTOM-12
        assert all(not a[0]-24<=x<=a[2]+24 or not a[1]-24<=y<=a[3]+24 for x,y in pixels)
        for b in r[:i]:
            assert a[2]+6<b[0] or a[0]-6>b[2] or a[3]+6<b[1] or a[1]-6>b[3]
