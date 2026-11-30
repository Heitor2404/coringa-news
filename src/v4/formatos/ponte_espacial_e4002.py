"""E400.2: independently validate optical focus against reviewed asset hierarchy.
Uses E400.1 selection/pose contract; no autonomous role inference."""
from copy import deepcopy
from src.v4.formatos.ponte_espacial_e400 import select_and_compile
def descendant(nodes,child,parent):
    byname={n['name']:n for n in nodes if n.get('unique_name')}
    byindex={n['index']:n for n in nodes}
    if child not in byname or parent not in byname:return False
    n=byname[child];seen=set()
    while n:
        if n['index']==byname[parent]['index']:return True
        if n['index'] in seen:return False
        seen.add(n['index']);n=byindex.get(n.get('parent'))
    return False
def direct(request,facts,candidates):
    # Keep input bindings and candidate ordering stable; reject invalid optical evidence.
    rejects=[]
    for c in candidates:
        r=select_and_compile(request,facts,[c])
        if r['route']!='spatial_candidate':
            rejects.extend(r['rejected']);continue
        plan=r['plan'];ok=True
        for beat,shot,source in zip(plan['beats'],plan['timeline']['shots'],request['scene']['beats']):
            role=request['actors'][source['camera']['foco']];binding=c['roles'][role]
            optical=binding.get('camera_detail') if beat['mode']=='detail' else None
            if optical:
                part=optical.get('part');padding=optical.get('padding')
                if not optical.get('evidence') or not descendant(c['passport']['nodes'],part,shot['part']) or type(padding) not in (int,float) or not 1<=padding<=6:
                    ok=False;break
                beat['part']=part;beat['padding']=padding
            shot['optical_part']=beat['part']
        if ok:
            r['rejected']=rejects;return r
        rejects.append({'id':c['asset']['id'],'reason':'OPTICAL_FOCUS_UNVERIFIED'})
    return {'route':'replan_real_media_or_2d','rejected':rejects,'publish':False}
