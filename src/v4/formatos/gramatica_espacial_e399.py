"""E399: compile E202-style beats into a private, deterministic spatial motion contract.
A reviewed binding is an input, not inferred from a node name. No renderer promotion.
"""
import math,re
from collections import defaultdict
class SpatialUnavailable(ValueError): pass
def require(ok,code):
    if not ok: raise SpatialUnavailable(code)
def num(x):
    return type(x) in (int,float) and math.isfinite(x)
def compile_scene(scene,facts,passport,bindings,durations):
    require(passport.get('publish') is False and passport.get('schema')=='coringa.spatial.passport.inventory.v1','PASSPORT')
    sha=passport.get('sha256','')
    require(isinstance(sha,str) and re.fullmatch(r'[a-f0-9]{64}',sha) is not None,'HASH')
    known={f['id'] for f in facts if f.get('id') and f.get('texto') and f.get('fonte')}
    nodes={n['name']:n for n in passport['nodes'] if n.get('unique_name') and n.get('name')}
    beats=scene.get('beats',[])
    require(0<len(beats)<=32 and len(beats)==len(durations),'BEAT_COUNT')
    require(all(num(d) and .2<=d<=30 for d in durations) and sum(durations)<=180,'DURATION')
    def resolve(actor,ids):
        b=bindings.get(actor,{})
        require(b.get('asset_sha256')==sha and b.get('verified') is True and isinstance(b.get('evidence'),str) and bool(b['evidence'].strip()),'UNREVIEWED_BINDING')
        require(b.get('part') in nodes,'PART_MISSING_OR_AMBIGUOUS')
        refs=b.get('fact_ids',[])
        require(bool(refs) and set(refs)<=known and bool(set(refs)&set(ids)),'BINDING_FACT')
        return b
    tracks=defaultdict(list);shots=[];t=0.0
    for beat,d in zip(beats,durations):
        ids=beat.get('fatos',[])
        require(bool(ids) and set(ids)<=known,'FACTS')
        camera=beat.get('camera',{})
        focus=resolve(camera.get('foco'),ids)
        mode={'geral':'overview','medio':'detail','detalhe':'detail'}.get(camera.get('enquadramento'))
        require(mode is not None and bool(camera.get('motivo')),'CAMERA')
        actions=beat.get('acoes',[])
        require(bool(actions),'NO_VISIBLE_ACTION')
        highlights=[]
        for a in actions:
            verb=a.get('verbo');b=resolve(a.get('alvo'),ids)
            require(verb in ('destacar','girar','transladar','articular'),'ACTION_UNSUPPORTED')
            start,end=a.get('inicio'),a.get('fim')
            require(num(start) and num(end) and 0<=start<end<=1,'ACTION_TIME')
            ts,te=t+d*start,t+d*end
            if verb=='destacar':
                require('destacar' in b.get('visual_capabilities',[]),'HIGHLIGHT_UNVERIFIED')
                highlights.append({'part':b['part'],'start':ts,'end':te})
                continue
            channel='translation' if verb=='transladar' else 'rotation'
            cap=b.get('motion_capabilities',{}).get(verb,{})
            require(cap.get('verified') is True and cap.get('evidence') and cap.get('space')=='parent_local','MOTION_UNVERIFIED')
            axis=cap.get('axis');lo,hi=cap.get('min'),cap.get('max')
            require(isinstance(axis,list) and len(axis)==3 and all(num(x) for x in axis) and abs(sum(x*x for x in axis)-1)<1e-5,'AXIS')
            require(num(lo) and num(hi) and lo<=0<=hi and lo<hi,'LIMITS')
            # Rotation offsets are radians; translation offsets are parent-local model units.
            require(cap.get('unit')==('radian' if channel=='rotation' else 'parent_local_unit'),'UNIT')
            v0,v1=a.get('de'),a.get('para')
            require(num(v0) and num(v1) and lo<=v0<=hi and lo<=v1<=hi and v0!=v1,'MOTION_RANGE')
            rate=cap.get('max_rate')
            require(num(rate) and rate>0 and abs(v1-v0)/(te-ts)<=rate+1e-8,'MOTION_RATE')
            tracks[(b['part'],channel)].append({'start':ts,'end':te,'from':v0,'to':v1,'axis':axis,'min':lo,'max':hi,'max_rate':rate})
        require(any(a.get('alvo')==camera.get('foco') for a in actions),'FOCUS_NOT_ACTION')
        speech=beat.get('fala')
        require(isinstance(speech,str) and bool(speech.strip()),'NARRATION')
        shots.append({'start':t,'end':t+d,'mode':mode,'part':focus['part'],'reason':camera['motivo'],'speech':speech,'fact_ids':ids,'highlights':highlights})
        t+=d
    result=[]
    for (part,channel),segments in sorted(tracks.items()):
        segments.sort(key=lambda x:x['start']);prev=0.;last=0.;axis=segments[0]['axis']
        for s in segments:
            require(s['start']>=prev-1e-8,'OVERLAP')
            require(abs(s['from']-last)<1e-8 and s['axis']==axis,'DISCONTINUITY')
            prev,last=s['end'],s['to']
        result.append({'part':part,'channel':channel,'segments':segments})
    return {'schema':'coringa.spatial.timeline.v1','asset_sha256':sha,'duration':t,'shots':shots,'tracks':result,'publish':False,'commercial_clearance':'pending','visual_approval':'PENDING'}
def route_scene(*args,**kwargs):
    try:return {'route':'spatial_candidate','plan':compile_scene(*args,**kwargs),'publish':False}
    except SpatialUnavailable as e:return {'route':'replan_real_media_or_2d','reason':str(e),'publish':False}
