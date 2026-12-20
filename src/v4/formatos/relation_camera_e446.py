"""E446: source-bound, readable two-point overview, then an intentional planar push.

No new datasets or implied paths. Pin-relative labels retain a single orientation
for the whole shot. The actual idle MapLibre frames must reproduce the checked
projection, camera and label boxes; this is technical proof, not artistic approval.
"""
import math

SCHEMA='coringa.cartography.relation.e446.v1'
SIDES=('above','below','left','right')
GAP=28
HEIGHT=48

def safe_area():
    from .qa_area_segura import carregar
    x,y,r,b=carregar()['universal']
    return {'esq':x,'topo':y+240,'base':b-200,'dir_max':r,'direita':[]}

def width(name):
    return max(108,len(name.upper())*27+24)

def box(pin,name,side):
    x,y=pin;w=width(name);h=HEIGHT
    if side=='above':return [x-w/2,y-GAP-h,w,h]
    if side=='below':return [x-w/2,y+GAP,w,h]
    if side=='left':return [x-GAP-w,y-h/2,w,h]
    if side=='right':return [x+GAP,y-h/2,w,h]
    raise ValueError('E446-RELATION-LABEL-SIDE')

def separated(a,b,pad=8):
    x,y,w,h=a;u,v,z,k=b
    return x+w+pad<=u or u+z+pad<=x or y+h+pad<=v or v+k+pad<=y

def legal(rows,safe):
    for a in rows:
        x,y,w,h=a['box']
        if not (safe['esq']<=x<=x+w<=safe['dir_max'] and safe['topo']<=y<=y+h<=safe['base']):return False
        for p in rows:
            px,py=p['pin']
            if not (safe['esq']+16<=px<=safe['dir_max']-16 and safe['topo']+16<=py<=safe['base']-16):return False
            if not separated(a['box'],[px-16,py-16,32,32],pad=6):return False
        if any(a is not b and not separated(a['box'],b['box']) for b in rows):return False
    return True

def _rows(labels,sides,at,project):
    return [{'name':r['nome'],'pin':list(project(r['lonlat'])),'box':box(project(r['lonlat']),r['nome'],sides[r['nome']])}
            for r in labels if r['t0']<at<r['t1']]

def choose(plan):
    """Find one stable pair of pin-relative label directions, or reject."""
    from . import plano as A
    labels=plan['rotulos'];safe=safe_area()
    # Precompute projections only while a label can be visible.
    samples=[]
    for f in range(round(plan['duracao']*30)):
        t=f/30;c=A.camera_em(plan['palco'],t)
        samples.append((t,{r['nome']:A.projetar(c,*r['lonlat']) for r in labels if r['t0']<t<r['t1']}))
    # Prefer above/below, avoid legibility changes from dynamic label solvers.
    for a in SIDES:
        for b in SIDES:
            sides={labels[0]['nome']:a,labels[1]['nome']:b}
            if all(legal([{'name':n,'pin':p,'box':box(p,n,sides[n])} for n,p in ps.items()],safe) for _,ps in samples):
                return sides
    raise ValueError('E446-RELATION-NO-STABLE-LOCAL-LABEL')

def request(plan,props,*,start,duration):
    from . import plano as A
    layout=plan.get('e446_relation')
    if not layout:return None
    if start!=0 or duration!=plan['duracao'] or props.get('documentary_layout') is not True or len(props['palco'])!=1:
        raise ValueError('E446-RELATION-SCOPE')
    labels=props['rotulos'];names=props['e422_relation']['names'];safe=props['seguro']
    if safe!=safe_area() or len(labels)!=2 or names!=[r['nome'] for r in labels] or layout!=choose(plan):
        raise ValueError('E446-RELATION-LAYOUT')
    k=props['palco'][0];hold=k['inicio_deriva'];end=hold+k['dur_deriva']
    if not .25*duration<=hold<=.38*duration or not .78*duration<=end<=.95*duration:
        raise ValueError('E446-RELATION-CAMERA-TIME')
    poses=[]
    for f in range(round(duration*30)):
        t=f/30;c=A.camera_em(props['palco'],t)
        rows=_rows(labels,layout,t,lambda ll:A.projetar(c,*ll))
        if not legal(rows,safe):raise ValueError('E446-RELATION-LABEL-PREFLIGHT')
        poses.append({'frame':f,'zoom':c['zoom'],'labels':rows})
    if poses[-1]['zoom']-poses[0]['zoom']<.8:raise ValueError('E446-RELATION-NO-MEANINGFUL-PUSH')
    return {'schema':SCHEMA,'publish':False,'mode':'PLANAR_READABLE_RELATION','names':names,'sides':layout,'safe':safe,
            'duration':duration,'hold_s':hold,'end_s':end,'poses':poses,'scope':'GEOGRAPHIC_RELATION_NOT_MEASURED_PATH'}

def validate_render(req,r,*,props_sha,video_sha,expected):
    if not isinstance(req,dict) or req.get('schema')!=SCHEMA or req.get('publish') is not False or req.get('mode')!='PLANAR_READABLE_RELATION':
        raise ValueError('E446-RELATION-REQUEST')
    if not isinstance(r,dict) or r.get('schema')!='coringa.cartography.relation-render.e446.v1' or r.get('publish') is not False or r.get('human_approval')!='PENDING' or r.get('semantic_approval') is not False or r.get('props_sha256')!=props_sha or r.get('video_sha256')!=video_sha:
        raise ValueError('E446-RELATION-RENDER-BINDING')
    if r.get('mode')!=req['mode'] or len(r.get('frames') or [])!=expected or len(req['poses'])!=expected:
        raise ValueError('E446-RELATION-RENDER-FRAMES')
    def match(a,b,tol):
        return type(a) in (int,float) and math.isfinite(a) and abs(a-b)<=tol
    for f,(p,q) in enumerate(zip(req['poses'],r['frames'])):
        if p['frame']!=f or q.get('frame')!=f or not match(q.get('pitch'),0,.01) or not match(q.get('bearing'),0,.01) or not match(q.get('zoom'),p['zoom'],1e-4):
            raise ValueError('E446-RELATION-RENDER-CAMERA')
        a,b=p['labels'],q.get('labels')
        if not isinstance(b,list) or len(a)!=len(b):raise ValueError('E446-RELATION-RENDER-LABELS')
        for u,v in zip(a,b):
            if v.get('name')!=u['name'] or any(not isinstance(v.get(k),list) or len(v[k])!=len(u[k]) or any(not match(i,j,1.) for i,j in zip(v[k],u[k])) for k in ('pin','box')):
                raise ValueError('E446-RELATION-RENDER-PROJECTION')
        if not legal(b,{**req['safe'],'esq':req['safe']['esq']-1,'topo':req['safe']['topo']-1,'dir_max':req['safe']['dir_max']+1,'base':req['safe']['base']+1}):
            raise ValueError('E446-RELATION-RENDER-LAYOUT')
    return True
