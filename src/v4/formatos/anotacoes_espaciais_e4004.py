"""E400.4: reviewed, fact-timed annotation input; never infer hidden mechanisms."""
from copy import deepcopy
import re
from src.v4.formatos.ponte_espacial_e4002 import descendant
def need(x,code):
    if not x:raise ValueError(code)
def compile_annotations(plan,passport,facts,registry):
    tl=plan['timeline'];items=registry['items'];known={f['id'] for f in facts if f.get('texto') and f.get('fonte')}
    need(registry['asset_sha256']==passport['sha256']==tl['asset_sha256'],'ANNOTATION_HASH')
    names={n['name'] for n in passport['nodes'] if n.get('unique_name')}
    seen=set();out=[]
    for a in items:
        id=a['id'];need(re.fullmatch('[a-z0-9-]{1,40}',id) and id not in seen,'ANNOTATION_ID');seen.add(id)
        need(a['kind'] in ('callout','rotation') and a['lane'] in ('left','right'),'ANNOTATION_KIND')
        need(a['part'] in names and a['anchor'] in names and descendant(passport['nodes'],a['anchor'],a['part']),'ANNOTATION_TARGET')
        need(isinstance(a['label'],str) and 1<=len(a['label'])<=24 and isinstance(a['evidence'],str) and bool(a['evidence'].strip()),'ANNOTATION_EVIDENCE')
        i=a['shot'];start,end=a['start_frame'],a['end_frame']
        need(type(i) is int and 0<=i<len(tl['shots']) and type(start) is int and type(end) is int,'ANNOTATION_TIME')
        s=tl['shots'][i];need(round(s['start']*30)<=start<end<=round(s['end']*30),'ANNOTATION_TIME')
        need(a['fact_id'] in known and a['fact_id'] in s['fact_ids'],'ANNOTATION_FACT')
        need(all(end<=b['start_frame'] or start>=b['end_frame'] for b in out),'ANNOTATION_COLLISION')
        a=deepcopy(a)
        if a['kind']=='rotation':
            segments=[seg for tr in tl['tracks'] if tr['part']==a['part'] and tr['channel']=='rotation' for seg in tr['segments'] if seg['start']*30<=start+1e-6 and seg['end']*30>=end-1e-6]
            need(len(segments)==1 and segments[0]['to']!=segments[0]['from'],'ANNOTATION_MOTION')
            a['axis']=segments[0]['axis'];a['sign']=1 if segments[0]['to']>segments[0]['from'] else -1
        out.append(a)
    need(bool(out),'ANNOTATION_EMPTY')
    return out
