"""Experimental adapter from existing E202 camera beats to the shared E397F plan.

No AI call, no automatic approval, no fallback to an invented part.
The input bindings must have been verified by a separate semantic review.
The laboratory renderer currently uses exactly three four-second beats.
"""
from __future__ import annotations
import re
class SpatialPlanUnavailable(ValueError):pass
def require(condition,reason):
    if not condition:raise SpatialPlanUnavailable(reason)
def compile_plan(scene, facts, asset, bindings, *, title, environment='studio'):
    known={f['id']:f for f in facts if f.get('id') and f.get('fonte') and f.get('texto')}
    require(asset.get('publish') is False and asset.get('sha256') and asset.get('provider_metadata'),'ASSET_UNVERIFIED')
    meta=asset['provider_metadata']
    require(meta.get('license')=='CC0-1.0','LICENSE_UNSUPPORTED_IN_LAB')
    require(re.fullmatch('[a-f0-9]{64}',asset['sha256']) is not None,'ASSET_HASH')
    require(environment=='studio','ENVIRONMENT_NOT_IMPLEMENTED')
    beats=scene.get('beats') or []
    require(len(beats)==3,'LAB_REQUIRES_THREE_BEATS')
    nodes=set(asset.get('nodes',[]));shots=[];motions={}
    for beat in beats:
        camera=beat.get('camera') or {};focus=camera.get('foco')
        require(focus in bindings,'UNVERIFIED_ACTOR_BINDING')
        binding=bindings[focus]
        require(binding.get('verified') is True and binding.get('evidence'),'UNVERIFIED_ACTOR_BINDING')
        ids=beat.get('fatos') or []
        require(bool(ids) and all(i in known for i in ids),'UNVERIFIED_FACT')
        require(set(binding.get('fact_ids',[])).issubset(known),'UNVERIFIED_BINDING_FACT')
        mode={'geral':'overview','medio':'detail','detalhe':'detail'}.get(camera.get('enquadramento'))
        require(mode is not None,'CAMERA_MODE_UNSUPPORTED')
        if binding.get('reference')=='human_scale':
            require(meta.get('units')=='meters' and all(meta.get('dimensions',{}).get(k,0)>0 for k in 'xyz'),'SCALE_UNVERIFIED')
            mode='scale'
        part=binding.get('part')
        if mode!='overview':require(part in nodes,'MISSING_PART')
        caption=beat.get('etapa')
        require(isinstance(caption,str) and 0<len(caption)<=80,'CAPTION_INVALID')
        yaw,elev=binding.get('view',[.55,.35])
        require(-3.15<=yaw<=3.15 and -.15<=elev<=1.35,'VIEW_INVALID')
        shot={'mode':mode,'caption':caption,'yaw':yaw,'elev':elev,'fact_ids':ids,'camera_reason':camera.get('motivo','')}
        if mode!='overview':shot['part']=part
        if mode=='detail':shot['padding']=binding.get('padding',1.5)
        shots.append(shot)
        for action in beat.get('acoes') or []:
            verb=action.get('verbo')
            require(verb in {'destacar','girar'},'ACTION_UNSUPPORTED:'+str(verb))
            if verb=='girar':
                target=bindings.get(action.get('alvo'),{})
                m=target.get('motion')
                require(target.get('verified') is True and m and m.get('part') in nodes and target.get('evidence'),'MOTION_UNVERIFIED')
                require(m.get('axis') and len(m['axis'])==3 and 0<abs(m.get('speed',0))<=2,'MOTION_INVALID')
                require(set(m.get('children',[])).issubset(nodes),'MOTION_CHILD_MISSING')
                # Renderer supports a persistent rotation across the lab proof, not timed mechanisms.
                require(action.get('continuous') is True,'TIMED_MOTION_UNSUPPORTED')
                motions[m['part']]=m
    identity=asset.get('catalog',{})
    file=next((x for x in meta.get('files',[]) if x.get('sha256')==asset['sha256']),None)
    require(file is not None,'METADATA_HASH')
    return {'id':identity.get('id') or meta['slug'],'title':title,'environment':environment,
            'asset':{'id':identity.get('id') or meta['slug'],'slug':meta['slug'],'version':meta['version'],'sha256':asset['sha256'],'bytes':file['bytes']},
            'shots':shots,'motion':list(motions.values()),'publish':False,'commercial_clearance':'pending'}
