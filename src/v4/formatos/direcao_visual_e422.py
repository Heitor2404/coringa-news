"""E422: fail closed on repeated geographic exposition and unproven visual claims.
The returned obligations are for the existing planner/reviewer, not coverage.
"""
from .escala_cartografica_e409 import norm
import re

# A moving camera between two pins is not a time-evolving physical field.
# Recognize the mapped action before interpreting "between" as relation.
_PROPAGATION=re.compile(r'\b(?:propag\w*|se espalh\w*|se alastr\w*|dissemin\w*|spreading|spread|propagat\w*)\b')
_PHENOMENON=re.compile(r'\b(?:tsunamis?|ondas?|waves?|estrondo|sonic boom|choque|shock|som|sound|pressao atmosferica|atmospheric pressure|incendios?|wildfires?|fogo|fire|fumaca|smoke|lava|cinzas?|ash|enchentes?|floods?|inundacoes?|radioatividade|radiation|derramamento|oil spill|mancha de oleo|virus|contagio|epidemia|disease|avalanche|pluma|plume)\b')
_MOTION=re.compile(r'\b(?:cruz\w*|atravess\w*|percorr\w*|viaj\w*|avanc\w*|alcanc\w*|ating\w*|cheg\w*|espalh\w*|alastr\w*|dispers\w*|desloc\w*|expand\w*|carreg\w*|migr\w*|cross\w*|travel\w*|reach\w*|advanc\w*|arriv\w*|mov\w*|expand\w*|dispers\w*)\b')
_SOUND_DISTANCE=re.compile(r'\b(?:ouvid\w*|heard)\b.{0,60}\b(?:ate|as far|across)\b')
_PHYSICAL_OBJECTIVES={'propagacao','propagation','simulacao fisica','physical simulation','campo espaciotemporal','spatiotemporal field'}

def phenomenon_propagation(text):
    """Detection is conservative and semantic, not a source or a simulation."""
    t=norm(text or '')
    return bool(_PROPAGATION.search(t) or
                (_PHENOMENON.search(t) and (_MOTION.search(t) or _SOUND_DISTANCE.search(t))))

def propagation_requirement(need,case=None):
    """Bind a geographic visual assignment to its actual factual claim.

    The registering brief can say "localizar A em relação a B" while the
    associated fact says that a tsunami crossed the ocean. The apparent
    geographic relation does not satisfy that physical claim. An independent
    location fact (where an object is located) remains an ordinary map.
    No case-specific IDs, coordinates or event assumptions are used.
    """
    if not isinstance(need,dict):return False
    objectives=(need.get('objetivo_geografico'),(need.get('solicitacao_atlas') or {}).get('objetivo'))
    if need.get('map_required_action')=='PROPAGATION' or any(norm(v) in _PHYSICAL_OBJECTIVES for v in objectives):
        return True
    if phenomenon_propagation(need.get('mostrar')):return True
    if not isinstance(case,dict):return False
    facts=set(need.get('fatos') or [])
    for f in case.get('fatos') or []:
        if not isinstance(f,dict) or f.get('id') not in facts:continue
        reviewed=f.get('curadoria_documental') or {}
        if any(phenomenon_propagation(v) for v in (f.get('descricao'),f.get('texto'),f.get('text'),f.get('afirmacao'),f.get('speech'),reviewed.get('texto_revisado'))):
            return True
    # Newer chapter plans also bind claim text directly to visual needs.
    # Do not classify the whole chapter: a distinct location-only claim may
    # coexist with a separate physical propagation lesson in the same chapter.
    for ch in case.get('chapters') or []:
        for cl in ch.get('claims') or []:
            if need.get('id') not in (cl.get('needs') or []):continue
            if any(phenomenon_propagation(cl.get(k)) for k in ('text','texto','speech','descricao','afirmacao')):return True
    return False

PROPAGATION_ROUTE='REQUIRE_SOURCE_BOUND_SPATIOTEMPORAL_ANIMATION'
PROPAGATION_ERROR='E447-ATLAS-PROPAGATION-NO-SIMULATION'

def map_intent(text):
    t=norm(text)
    if phenomenon_propagation(t):return 'PROPAGATION' 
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
    # A point/route/relief map cannot mint PROPAGATION by metadata.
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
        if required=='PROPAGATION' or d.get('required_action')=='PROPAGATION' or actual=='PROPAGATION':
            rows.append({'codigo':PROPAGATION_ERROR,'ids':[s['id']],
                         'required':'PROPAGATION','actual':actual,'action':PROPAGATION_ROUTE})
            continue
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
