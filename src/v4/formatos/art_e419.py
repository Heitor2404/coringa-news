"""E419: evidence-preserving portrait composition and explicit recovery routing.
Never invent surrounding pixels, replace facts, or call a generative provider here.
"""
import math
from pathlib import Path
W,H=1080,1920
PHOTO_MAX=2.7
MIN_SHORT_EDGE=720
MARGIN=.015
CONFLICTS=('documentary_static_reveal','documentary_observed_focus','documentary_comparison_panel',
           'documentary_motion_supplement','documentary_reported_fact','documentary_causal_stage',
           'documentary_chart_trial','graphic_original','documentary_recovery_preview')

def box(b):
    return isinstance(b,(tuple,list)) and len(b)==4 and all(type(v) in (int,float) and math.isfinite(v) for v in b) and 0<=b[0]<b[2]<=1 and 0<=b[1]<b[3]<=1

def union(regions):
    if not regions or not all(box(b) for b in regions):return None
    return [min(b[0] for b in regions),min(b[1] for b in regions),max(b[2] for b in regions),max(b[3] for b in regions)]

def content_box(path):
    """Only contiguous nearly-black outer rows/columns, never remove a subject.
    A source with dark content is not declared blank; reviewed ROI still wins.
    """
    import cv2,numpy as np
    image=cv2.imread(str(path))
    if image is None:raise ValueError('E419_PHOTO_READ')
    h,w=image.shape[:2]
    sample=cv2.resize(image,(min(w,512),max(2,round(min(w,512)*h/w))),interpolation=cv2.INTER_AREA)
    dark=sample.max(axis=2)<=12
    rows=dark.mean(axis=1)>=.995;cols=dark.mean(axis=0)>=.995
    def edges(a):
        xs=np.flatnonzero(~a)
        return (int(xs[0]),int(xs[-1])+1) if len(xs) else None
    x,y=edges(cols),edges(rows)
    if not x or not y:return None
    return [x[0]/len(cols),y[0]/len(rows),x[1]/len(cols),y[1]/len(rows)]

def photo_cover(dims,regions,span,*,content=None):
    """Largest safe window contains the UNION of reviewed areas in every frame.
    Still-image upscale is bounded; video, maps and technical text never use it.
    """
    w,h=dims;r=union(regions)
    if not r or min(w,h)<MIN_SHORT_EDGE or not .5<=span<=360:return None
    content=[0.,0.,1.,1.] if content is None else content
    if not box(content) or any((r[i]<content[i]-1e-6 if i<2 else r[i]>content[i]+1e-6) for i in range(4)):return None
    s=max(W/(w*(content[2]-content[0])),H/(h*(content[3]-content[1])))
    if s>PHOTO_MAX:return None
    def limits(scale):
        vx,vy=W/(w*scale),H/(h*scale)
        lo=[max(content[0]+vx/2,r[2]+MARGIN*vx-vx/2),max(content[1]+vy/2,r[3]+MARGIN*vy-vy/2)]
        hi=[min(content[2]-vx/2,r[0]-MARGIN*vx+vx/2),min(content[3]-vy/2,r[1]-MARGIN*vy+vy/2)]
        # At a real source boundary, the frame itself is the protection.
        for j,v in enumerate((vx,vy)):
            if r[j]<=content[j]+1e-6:hi[j]=min(content[j+2]-v/2,r[j]+v/2)
            if r[j+2]>=content[j+2]-1e-6:lo[j]=max(content[j]+v/2,r[j+2]-v/2)
        return lo,hi
    lo,hi=limits(s)
    if any(a>b+1e-7 for a,b in zip(lo,hi)):return None
    cx,cy=[min(b,max(a,(r[j]+r[j+2])/2)) for j,(a,b) in enumerate(zip(lo,hi))]
    zoom=min(PHOTO_MAX,s*1.035)
    zl,zh=limits(zoom)
    if all(a-1e-7<=v<=b+1e-7 for a,b,v in zip(zl,zh,(cx,cy))):
        end=[span,cx,cy,zoom]
    else:
        dx=min(max(0.,cx-lo[0]),max(0.,hi[0]-cx),max(0.,40*span/(w*s))/2)
        end=[span,cx+dx,cy,s];cx-=dx
    return {'camera':[[0,cx,cy,s],end],'roi':r,'content':list(content),'scale_limit':PHOTO_MAX}

def check_photo(q):
    p=q.get('foto_roi_e419')
    if not isinstance(p,dict) or q.get('modo')!='COBERTURA' or q.get('natureza')!='comum':return False
    r,c=p.get('roi'),p.get('content')
    if not box(r) or not box(c) or p.get('scale_limit')!=PHOTO_MAX:return False
    w,h=q['dims']
    if min(w,h)<MIN_SHORT_EDGE:return False
    for _,x,y,s in q['camera']:
        if not 0<s<=PHOTO_MAX+1e-5:return False
        a,b=W/(w*s)/2,H/(h*s)/2
        if x-a<c[0]-2e-5 or y-b<c[1]-2e-5 or x+a>c[2]+2e-5 or y+b>c[3]+2e-5:return False
        if x-a>r[0]+2e-5 or y-b>r[1]+2e-5 or x+a<r[2]-2e-5 or y+b<r[3]-2e-5:return False
    return True

def recovery(shot,errors):
    errors=set(errors)
    if not errors:return 'KEEP_VERIFIED'
    if shot.get('documentary_recovery_preview'):return 'REVIEW_EXISTING_GENERATION'
    if shot.get('type')=='animation_clip':
        from .politica_animacao import quarantined
        p=shot.get('animation_proof') or {}
        return 'ACQUIRE_REVIEWED_EXISTING_ANIMATION' if quarantined(p.get('renderer'),p.get('sha256')) else 'REVIEW_EXTERNAL_ANIMATION_OR_REPLACE'
    if shot.get('type')=='atlas_map':return 'RECOMPOSE_FACTUAL_MAP'
    tela=shot.get('documentary_tela_e414') or {}
    if tela.get('natureza') in ('grafico','tecnica') or shot.get('graphic_original'):return 'PRESERVE_FACTUAL_CONTENT_REPLAN'
    if any(shot.get(k) for k in CONFLICTS):return 'RESOLVE_COMPOSITOR_AUTHORITY_CONFLICT'
    if shot.get('type')=='photo':return 'SAFE_PHOTO_REFRAME_OR_REPLACE'
    if shot.get('type')=='video':return 'WAN_IF_ELIGIBLE_ELSE_REPLACE'
    return 'REPLAN_VISUAL'

def report(props,screen):
    rows={r['id']:r for r in screen['cenas']}
    if len(rows)!=len(props['shots']) or set(rows)!={s['id'] for s in props['shots']}:raise ValueError('E419_REPORT_BINDING')
    return {'publish':False,'approval':False,'rows':[{'id':s['id'],'errors':rows[s['id']]['erros'],'action':recovery(s,rows[s['id']]['erros'])} for s in props['shots']]}

def variant_verdict(before,after,before_errors,after_errors):
    """Technical acceptance only: never trade better fill for worse centering,
    and never mistake a rendered alternative for a corrected scene.
    Inputs are paired pixel measures of the same interval and the same inspector.
    """
    keys=('empty','off_center')+ (('side_empty',) if 'side_empty' in before or 'side_empty' in after else ())
    if any(type(d.get(k)) not in (int,float) or not math.isfinite(d[k]) or not 0<=d[k]<=1
           for d in (before,after) for k in keys):
        raise ValueError('E420_INVALID_METRICS')
    gain=round(before['empty']-after['empty'],4)
    center_gain=round(before['off_center']-after['off_center'],4)
    side_gain=round(before.get('side_empty',0)-after.get('side_empty',0),4)
    new_errors=sorted(set(after_errors)-set(before_errors))
    regress=bool(new_errors or gain<-.01 or center_gain<-.01 or side_gain<-.01)
    improved=not regress and (gain>=.02 or center_gain>=.02 or side_gain>=.02 or (bool(before_errors) and not after_errors))
    return {'pixel_gain':gain,'center_gain':center_gain,'side_gain':side_gain,'new_errors':new_errors,
            'improved':improved,'technical_pass':improved and not after_errors,
            'status':('REJECTED_REGRESSION' if regress else
                      'TECHNICAL_PASS_PENDING_SEMANTIC' if not after_errors and improved else
                      'PARTIAL_IMPROVEMENT_REPLAN' if improved else 'NO_MATERIAL_GAIN_REPLAN')}
