"""E400 opt-in bridge: choose from reviewed candidates, compile E399, attach approved art.
No inferred capability from name or free-text; no claim of autonomous semantic search."""
from copy import deepcopy
from src.v4.formatos.gramatica_espacial_e399 import route_scene
def select_and_compile(request,facts,candidates):
    rejects=[]
    roles=request['actors']
    for c in candidates:
        p=c['passport'];asset=c['asset'];profile=c['art'];registry=c['roles']
        if p.get('sha256')!=asset.get('sha256') or profile.get('id')!=asset.get('id') or asset.get('commercial_clearance')!='pending':
            rejects.append({'id':asset.get('id'),'reason':'ASSET_IDENTITY'});continue
        if any(role not in registry for role in roles.values()):
            rejects.append({'id':asset['id'],'reason':'ROLE_UNSUPPORTED'});continue
        bindings={actor:deepcopy(registry[role]) for actor,role in roles.items()}
        if any(b.get('asset_sha256')!=asset['sha256'] for b in bindings.values()):
            rejects.append({'id':asset['id'],'reason':'BINDING_HASH'});continue
        result=route_scene(request['scene'],facts,p,bindings,request['durations'])
        if result['route']!='spatial_candidate':
            rejects.append({'id':asset['id'],'reason':result['reason']});continue
        timeline=result['plan'];beats=[]
        # Camera values are reviewed registry defaults, not generated from geometry by AI.
        for shot,source in zip(timeline['shots'],request['scene']['beats']):
            b=bindings[source['camera']['foco']]
            view=b.get('view',[.55,.35])
            if len(view)!=2 or not(-3.15<=view[0]<=3.15 and -.15<=view[1]<=1.35):
                raise ValueError('VIEW_INVALID')
            caption=source.get('etapa') or shot['speech']
            if not isinstance(caption,str) or not 0<len(caption)<=80:raise ValueError('CAPTION_INVALID')
            beats.append({'mode':shot['mode'],'part':shot['part'],'caption':caption,'yellow':caption.split()[-1],'yaw':view[0],'elev':view[1],'padding':b.get('padding',1.6)})
        plan={k:deepcopy(v) for k,v in profile.items() if k in ('id','title','environment','support')}
        plan.update({'beats':beats,'timeline':timeline,'axisEvidence':[deepcopy(b['axis_evidence']) for b in bindings.values() if b.get('axis_evidence')],'publish':False})
        return {'route':'spatial_candidate','plan':plan,'rejected':rejects,'publish':False}
    return {'route':'replan_real_media_or_2d','rejected':rejects,'publish':False}
