"""Contract for reusable integrated explanatory relations. Explicit reviewed anchors only.
This module does not infer physics or render an overlay."""
from math import isfinite
from src.v4.formatos.ponte_espacial_e4002 import descendant

def compile_relations(plan,passport,facts,items):
    tl=plan['timeline'];known={f['id'] for f in facts if f.get('texto') and f.get('fonte')}
    names={n['name'] for n in passport['nodes'] if n.get('unique_name')}
    if tl['asset_sha256']!=passport['sha256']:raise ValueError('RELATION_HASH')
    out=[];seen=set()
    for item in items:
        i=item.get('shot');start=item.get('start_frame');end=item.get('end_frame')
        if type(i) is not int or not 0<=i<len(tl['shots']) or type(start) is not int or type(end) is not int:raise ValueError('RELATION_TIME')
        shot=tl['shots'][i]
        if not round(shot['start']*30)<=start<end<=round(shot['end']*30):raise ValueError('RELATION_TIME')
        if item.get('fact_id') not in known or item['fact_id'] not in shot['fact_ids']:raise ValueError('RELATION_FACT')
        if not isinstance(item.get('id'),str) or not item['id'] or item['id'] in seen:raise ValueError('RELATION_ID')
        seen.add(item['id'])
        if item.get('kind') not in ('direction','relation','flow','dimension'):raise ValueError('RELATION_KIND')
        if not isinstance(item.get('evidence'),str) or not item['evidence'].strip():raise ValueError('RELATION_EVIDENCE')
        pts=item.get('anchors')
        if not isinstance(pts,list) or not 2<=len(pts)<=8:raise ValueError('RELATION_ANCHORS')
        for pt in pts:
            v=pt.get('local')
            if pt.get('mesh') not in names or not descendant(passport['nodes'],pt.get('mesh'),pt.get('part')) or not isinstance(v,list) or len(v)!=3 or not all(type(x) in (float,int) and isfinite(x) for x in v):raise ValueError('RELATION_ANCHOR')
        if len({(pt['mesh'],tuple(pt['local'])) for pt in pts})!=len(pts):raise ValueError('RELATION_DEGENERATE')
        # Flows and arrows may be schematic; no claim of measured physics.
        if item['kind'] in ('direction','flow') and item.get('representation')!='schematic':raise ValueError('RELATION_PHYSICS_UNSUPPORTED')
        if item['kind']=='dimension':
            if item.get('representation')!='verified_measurement' or not isinstance(item.get('measurement_source'),str) or not item['measurement_source'] or type(item.get('value')) not in (int,float) or not isfinite(item['value']) or item['value']<=0 or item.get('unit') not in ('m','cm','mm','km'):raise ValueError('RELATION_MEASUREMENT')
        if item['kind']=='relation' and item.get('representation')!='schematic':raise ValueError('RELATION_REPRESENTATION')
        if not isinstance(item.get('label'),str) or not 1<=len(item['label'])<=36:raise ValueError('RELATION_LABEL')
        out.append(dict(item))
    return out
