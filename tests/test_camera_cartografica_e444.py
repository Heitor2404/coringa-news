import copy
from src.v4.formatos.camera_cartografica_e444 import request

def fixture():
    pts=[{"name":"Ilha A","lonlat":[170.,22.],"source":"https://example.org/a"},
         {"name":"Ilha B","lonlat":[-175.,21.],"source":"https://example.org/b"}]
    rel={"schema":"coringa.geo.relation.e422.v1","publish":False,
         "scope":"GEOGRAPHIC_RELATION_NOT_MEASURED_PATH","points":pts}
    props={"documentary_layout":True,"palco":[{"tipo":"mapa"}],
           "rasters":[{"nome":"registered"}],
           "rotulos":[{"nome":p["name"],"lonlat":p["lonlat"],"estilo":"ponto"} for p in pts]}
    return props,rel

def test_request_source_bound_and_wrap():
    p,r=fixture();q=request(p,r,start=0,duration=5)
    assert q["bearing"]==12 and q["pitch"]==18
    assert q["scope"]=="CAMERA_STYLE_NOT_TRAJECTORY" and q["publication"] is False
    assert "route" not in q and "distance" not in q
    r["points"].reverse()
    assert request(p,r,start=0,duration=5)["bearing"]==-12

def test_exact_endpoint_and_source_are_mandatory():
    for mutate in (
        lambda p,r:r["points"][0].update(source="unknown"),
        lambda p,r:r["points"][0].update(lonlat=[1.,2.]),
        lambda p,r:r.update(scope="MEASURED_ROUTE"),
        lambda p,r:r.update(publish=True),
    ):
        p,r=fixture();mutate(p,r)
        assert request(p,r,start=0,duration=5) is None

def test_preserve_geographic_proofs_and_duration():
    for flag,value in (("neo_benchmark",True),("facility_clean_layout",True),
                       ("e409_river_reveals",[{}]),("e409_wide_panel",{"box":[0,0,10,10]}),
                       ("rotas",[{}]),("destaques",[{}])):
        p,r=fixture();p[flag]=value
        assert request(p,r,start=0,duration=5) is None
    p,r=fixture()
    assert request(p,r,start=.1,duration=5) is None
    assert request(p,r,start=0,duration=2) is None
    assert request(p,r,start=0,duration=float("nan")) is None

def test_actual_receipt_authentication_and_fail_closed():
    from src.v4.formatos.camera_cartografica_e444 import validate_render
    p,r=fixture();q=request(p,r,start=0,duration=5)
    rows=[{"frame":i,"pitch":0,"bearing":0,"strength":0} for i in range(150)]
    proof={"schema":"coringa.cartography.camera-render.e444.v1","publish":False,
           "semantic_approval":False,"human_approval":"PENDING","props_sha256":"p","video_sha256":"v",
           "strength":0,"mode":"PLANAR_FALLBACK","max_pitch":0,"max_abs_bearing":0,"frames":rows}
    assert validate_render(q,proof,props_sha="p",video_sha="v",expected=150)=="PLANAR_FALLBACK"
    for bad in ({"video_sha256":"other"},{"mode":"PERSPECTIVE"},{"frames":rows[1:]}):
        b={**proof,**bad}
        try:validate_render(q,b,props_sha="p",video_sha="v",expected=150)
        except ValueError:pass
        else:raise AssertionError("accepted mismatched receipt")
    b=copy.deepcopy(proof);b["frames"][75]["pitch"]=12
    try:validate_render(q,b,props_sha="p",video_sha="v",expected=150)
    except ValueError:pass
    else:raise AssertionError("camera drift accepted")
