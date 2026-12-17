"""Exact factual obligation -> independently rendered named source geometry.
A reviewed river course is not a generic locator, a guessed straight line,
or a claim about historical discharge. Missing evidence stays a gap.
"""
import json
from pathlib import Path
from .escala_cartografica_e409 import norm
ROOT=Path(__file__).resolve().parents[3]
REGISTRY=ROOT/'benchmarks/e426/geometrias.json'
def match(n,m):
    if n.get('necessidade')!='territorio' or m.get('objective')!='localizacao':return None
    for r in json.loads(REGISTRY.read_text())['entries']:
        if (r['case']==m.get('case_id') and r['need']==n.get('id')
            and r['facts']==n.get('fatos') and norm(r['show'])==norm(n.get('mostrar',''))):
            return r
    return None

def resolve(n,m,store):
    r=match(n,m)
    if r is None:return None
    from . import ponte_mapa_atlas as B
    d=Path(store)/r['key'];clip=d/'mapa.mp4';proof=d/'comprovante_atlas.json'
    if not clip.is_file() or not proof.is_file():raise ValueError('E426-GEOMETRIA-NAO-DISPONIVEL')
    q=json.loads(proof.read_text())
    river=q.get('river_context') or {};pixels=q.get('river_pixel_proof') or {}
    from .rio_documental_e409 import DESTINATION
    target=q.get('destination_pixel_proof') or {}
    if (river.get('destination')!=DESTINATION or target.get('source')!=DESTINATION
        or target.get('video_sha256')!=q.get('video_sha256') or target.get('props_sha256')!=q.get('props_sha256')
        or target.get('yellow_pixels',0)<12 or target.get('visible_at_s')!=4.6):
        raise ValueError('E426-GEOMETRIA-RECIBO-DESTINO')
    if (river.get('source_sha256')!=r['geometry_sha256'] or river.get('names')!=r['names']
        or pixels.get('video_sha256')!=q.get('video_sha256') or pixels.get('props_sha256')!=q.get('props_sha256')
        or pixels.get('source_pixels',{}).get('pass') is not True
        or [x.get('name') for x in pixels.get('line_pixels',[])]!=r['names']
        or any(x.get('tested',0)<10 or x.get('ratio',0)<.65 for x in pixels.get('line_pixels',[]))
        or q.get('geographic_obligation')!={k:r[k] for k in ('case','need','facts','show')}):
        raise ValueError('E426-GEOMETRIA-RECIBO')
    d={'necessidade_id':n['id'],'fatos':n['fatos'],'mostrar':n['mostrar'],'origem':'CURADORIA_GEOGRAFICA_VERIFICADA',
       'local_source':str(clip),'atlas_proof':str(proof),'expected_sha256':B.sha256(clip)}
    errors=B.validar_comprovante(d)
    if errors:raise ValueError('E426-GEOMETRIA-COMPROVANTE: '+str(errors)[:300])
    return d
