"""Source-bound cinematic camera request; no fabricated geography.

Only a previously verified two-place relationship can enable this camera
in the canonical bridge. Existing facility, river, raster and terrain proofs
retain their original projection. The renderer independently decides whether
the requested movement fits the actual MapLibre projection and raster.
"""
from math import isfinite

SCHEMA = "coringa.cartography.camera.e444.v1"

def request(props, relation, *, start, duration):
    if (not relation or relation.get("schema") != "coringa.geo.relation.e422.v1"
        or relation.get("publish") is not False
        or relation.get("scope") != "GEOGRAPHIC_RELATION_NOT_MEASURED_PATH"
        or not props.get("documentary_layout") or props.get("facility_clean_layout")
        or props.get("e409_river_reveals") or props.get("e409_wide_panel")
        or props.get("neo_benchmark") or props.get("rotas")
        or props.get("destaques") or not props.get("rasters")
        or len(props.get("palco", [])) != 1
        or props["palco"][0].get("tipo") != "mapa"
        or not all(type(x) in (int, float) and isfinite(x) for x in (start, duration))
        or start != 0 or duration < 3.5):
        return None
    pts=relation.get("points") or []
    if len(pts)!=2:
        return None
    labels={r["nome"]: r for r in props.get("rotulos", [])}
    names=[p.get("name") for p in pts]
    if (len(labels)!=2 or len(set(names))!=2
        or any(n not in labels or labels[n].get("estilo")!="ponto"
               or labels[n].get("lonlat")!=p.get("lonlat")
               or not str(p.get("source","")).startswith("https://")
               for n,p in zip(names,pts))):
        return None
    for p in pts:
        xy=p.get("lonlat")
        if not isinstance(xy,list) or len(xy)!=2 or not all(type(x) in (int,float) and isfinite(x) for x in xy):
            return None
    # The geographic endpoints only determine direction of camera rotation; the
    # magnitude is a stylistic preset, never a factual course/bearing.
    delta=(pts[1]["lonlat"][0]-pts[0]["lonlat"][0]+180)%360-180
    return {"schema":SCHEMA,"start":start,"duration":duration,
            "pitch":18,"bearing":12 if delta>=0 else -12,
            "names":names,"scope":"CAMERA_STYLE_NOT_TRAJECTORY",
            "publication":False,"fallback":"PLANAR_IF_ANY_FRAME_INVALID"}

def validate_render(camera, receipt, *, props_sha, video_sha, expected):
    """Exact receipt from the captured MapLibre frames, or reject."""
    if (not isinstance(receipt,dict) or receipt.get("schema")!="coringa.cartography.camera-render.e444.v1"
        or receipt.get("publish") is not False or receipt.get("semantic_approval") is not False
        or receipt.get("human_approval")!="PENDING"
        or receipt.get("props_sha256")!=props_sha or receipt.get("video_sha256")!=video_sha
        or receipt.get("strength") not in (0,.35,.65,1)):
        raise ValueError("E444-CAMERA-RECEIPT")
    strength=receipt["strength"]
    rows=receipt.get("frames",[])
    if len(rows)!=expected or [r.get("frame") for r in rows]!=list(range(expected)):
        raise ValueError("E444-CAMERA-FRAMES")
    def smooth(v):
        x=max(0,min(1,v))
        return x*x*x*(x*(x*6-15)+10)
    pitch=[];bearing=[]
    for r in rows:
        t=r["frame"]/30
        u=(t-camera["start"])/camera["duration"]
        a=smooth((u-.10)/.38)*smooth((.96-u)/.40)*strength
        if (r.get("strength")!=strength or
            any(type(r.get(k)) not in (int,float) or not isfinite(r[k]) for k in ("pitch","bearing")) or
            abs(r["pitch"]-camera["pitch"]*a)>.02 or abs(r["bearing"]-camera["bearing"]*a)>.02):
            raise ValueError("E444-CAMERA-POSE")
        pitch.append(r["pitch"]);bearing.append(abs(r["bearing"]))
    expected_mode="PERSPECTIVE" if strength else "PLANAR_FALLBACK"
    if (receipt.get("mode")!=expected_mode
        or receipt.get("max_pitch")!=max(pitch) or receipt.get("max_abs_bearing")!=max(bearing)
        or (strength>0 and (max(pitch)<4 or max(bearing)<2))):
        raise ValueError("E444-CAMERA-MODE")
    return expected_mode
