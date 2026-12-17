"""E422: fail closed on repeated geographic exposition and unproven visual claims.
The returned obligations are for the existing planner/reviewer, not coverage.
"""
from .escala_cartografica_e409 import norm
import re

def map_intent(text):
    t=norm(text)
    if re.search(r'\b(em relacao|entre|relative to|between|in relation to)\b',t):
        return 'RELATION'
    if re.search(r'\b(percurso|trajeto|curso|contorno|extensao|tracado|flow|course|route|outline)\b',t) and re.search(r'\b(rio|rios|canal|canais|river|rivers|channel|canal|montanha|cordilheira|mountain)\b',t):
        return 'GEOMETRY'
    if re.search(r'\b(rio|rios|river|rivers|canal|canais|channel)\b',t) and re.search(r'\b(chegando|desaguando|desagua|desaguam|confluencia|mouth|flows into|flowing into)\b',t):
        return 'GEOMETRY'
    if re.search(r'\b(relevo|altitude|elevacao|terrain|elevation)\b',t):
        return 'RELIEF'
    return 'LOCATE'

def map_action(proof):
    if proof.get('river_context') or proof.get('route_geometry_receipt'):return 'GEOMETRY'
    if proof.get('relief_comparison'):return 'RELIEF'
    if proof.get('relation_context'):return 'RELATION'
    if proof.get('facility_detail'):return 'DETAIL'
    return 'LOCATE'

def sequence_findings(shots):
    rows=[];run=[]
    def check():
        if len(run)<3:return
        # Different sourced lessons (relief, real geometry, detail or relation)
        # can justify successive maps; different pins on the same generic
        # locator are NOT different visual languages.
        actions=[(s.get('atlas_direcao') or {}).get('visual_action','LOCATE') for s in run]
        if len(set(actions))<2 or actions.count('LOCATE')>=3:
            rows.append({'codigo':'E422-MAPAS-REPETITIVOS','ids':[s['id'] for s in run],
                         'duracao_s':round(sum(s['end']-s['start'] for s in run),3),
                         'action':'REPLAN_WITH_REVIEWED_FOOTAGE_OR_DISTINCT_GEOGRAPHIC_LESSON'})
    for s in shots:
        if s['type']!='atlas_map':check();run=[];continue
        run.append(s)
        d=s.get('atlas_direcao') or {}
        required=map_intent(s.get('headline',''))
        actual=d.get('visual_action','LOCATE')
        if required in ('GEOMETRY','RELATION','RELIEF') and actual!=required:
            rows.append({'codigo':'E422-MAPA-SEM-ACAO-COMPROVADA','ids':[s['id']],
                         'required':required,'actual':actual,'action':'SOURCE_BOUND_MAP_REPLAN'})
    check()
    return rows

def relation_context(points):
    from urllib.parse import urlsplit
    if not isinstance(points,list) or not 2<=len(points)<=4:return None
    out=[]
    for p in points:
        u=urlsplit(str(p.get('source','')))
        if not p.get('name') or not p.get('scope') or u.scheme!='https' or not u.hostname:return None
        if any(type(p.get(k)) not in (float,int) for k in ('lon','lat')) or not -540<=p['lon']<=540 or not -84<=p['lat']<=84:return None
        out.append({'name':p['name'],'lonlat':[p['lon'],p['lat']],'source':p['source'],'scope':p['scope']})
    if len({p['name'] for p in out})!=len(out):return None
    return {'schema':'coringa.geo.relation.e422.v1','publish':False,'scope':'GEOGRAPHIC_RELATION_NOT_MEASURED_PATH','points':out}

def bind_relation(props,receipt):
    if receipt.get('schema')!='coringa.geo.relation.e422.v1' or receipt.get('publish') is not False or receipt.get('scope')!='GEOGRAPHIC_RELATION_NOT_MEASURED_PATH':
        raise ValueError('E422-MAPA-RELACAO-RECIBO')
    pts=receipt.get('points') or []
    if len(pts)<2 or len(pts)>4 or props.get('documentary_layout') is not True:raise ValueError('E422-MAPA-RELACAO-ESCOPO')
    labels={r['nome']:r['lonlat'] for r in props.get('rotulos') or []}
    if any(labels.get(p['name'])!=p['lonlat'] for p in pts):raise ValueError('E422-MAPA-RELACAO-PINOS')
    props['e422_relation']={'names':[p['name'] for p in pts]}
    return receipt

def relation_overlap(plan,receipt):
    """A connector cannot explain a relation if the two names never coexist."""
    names=[p['name'] for p in receipt['points']]
    labels={x['nome']:x for x in plan.get('rotulos',[])}
    if any(n not in labels for n in names):raise ValueError('E424-RELATION-LABELS')
    source=labels[names[0]]
    overlaps=[max(0.,min(source['t1'],labels[n]['t1'])-max(source['t0'],labels[n]['t0'])) for n in names[1:]]
    if any(x<1.1-1e-6 for x in overlaps):raise ValueError('E424-RELATION-NO-SIMULTANEOUS-LABELS')
    return overlaps

def arrival_event(plan):
    """One real visual event for a verified point-to-point camera, not a
    generic exception to the informational progression rule."""
    from . import plano as A
    a=plan.get('e425_arrival')
    if not isinstance(a,dict) or plan.get('formato')!='atlas' or len(plan.get('palco') or [])!=1:return None
    labels={r.get('nome'):r for r in plan.get('rotulos') or []}
    if set(labels)!={a.get('origin'),a.get('nome')} or len(labels)!=2:return None
    origin=labels[a['origin']];dest=labels[a['nome']]
    t=a.get('t');span=plan['duracao']
    if (type(t) not in (float,int) or not .4*span<=t<=.75*span or t<origin['t1'] or span-t<1.0
        or dest['lonlat']!=a.get('lonlat') or not dest['t0']<=t<dest['t1']
        or min(origin['t1'],dest['t1'])-max(origin['t0'],dest['t0'])<1.1-1e-6):return None
    b=A.camera_em(plan['palco'],0);cam=A.camera_em(plan['palco'],t)
    if cam['zoom']-b['zoom']<.5:return None
    x,y=A.projetar(cam,*dest['lonlat'])
    if not (80<=x<=1000 and 160<=y<=1710):return None
    return t
