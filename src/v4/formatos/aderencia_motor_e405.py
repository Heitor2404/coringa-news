"""Contract enforcement for the canonical private documentary route.
Geometry and structural checks are not aesthetic, semantic or rights approval.
Historical lab fixtures are not evidence of canonical execution.
"""
import math,json
from pathlib import Path
IDENTITY='TAIWAN_CURRENT_PRIVATE'
VERSION='coringa.aderencia.e405.v1'
CLEAN_LAYOUTS={'E402_CLEAN_TAIWAN_PRIVATE','E402_EXPANDED_TAIWAN_PRIVATE','E402_REFERENCE_NATIVE_PRIVATE'}
# Declared licenses support a PRIVATE description-credit candidate; no grant
# of commercial rights or removal of marks embedded in the original.
DESCRIPTION_LICENSES={'CC0','Public domain','Natural Earth PD','CC BY 2.0','CC BY 3.0','CC BY 4.0','CC BY-SA 2.0','CC BY-SA 3.0','CC BY-SA 4.0'}
def politica_credito(source,explicit=None):
    if source.get('attribution_on_screen_required') is True:
        return 'ON_SCREEN','SOURCE_REQUIRES_VISIBLE_ATTRIBUTION'
    if explicit=='ON_SCREEN':
        return 'ON_SCREEN','EXPLICIT_ON_SCREEN_REVIEW'
    if explicit=='POST_DESCRIPTION':
        return 'POST_DESCRIPTION','EXPLICIT_PRIVATE_PERMISSION'
    if source.get('license') in DESCRIPTION_LICENSES and source.get('page') and source.get('credit'):
        return 'POST_DESCRIPTION','DECLARED_LICENSE_PRIVATE_REVIEW'
    return 'ON_SCREEN','ATTRIBUTION_REQUIREMENT_UNRESOLVED'

def aplicar_plano_canonico(plan,case):
    if case.get('documentary_identity') not in (None,IDENTITY):
        raise ValueError('E405-IDENTIDADE-DIVERGENTE')
    plan['documentary_identity']=IDENTITY
    plan['documentary_credit_placement']=case.get('documentary_credit_placement',{})
    return plan

def validar_plano(plan):
    errors=[]
    if plan.get('documentary_identity')!=IDENTITY:errors.append('IDENTITY_NOT_CANONICAL')
    if plan.get('publicar') is not False or plan.get('tipo')!='PROVA_VISUAL_PRIVADA':errors.append('NOT_PRIVATE')
    shots=plan.get('shots') or []
    if not shots or len({s.get('id') for s in shots})!=len(shots) or any(not s.get('id') for s in shots):errors.append('MISSING_OR_DUPLICATE_SCENES')
    for s in shots:
        kind=s.get('type');sid=str(s.get('id'))
        if kind not in ('photo','video','atlas_map','animation_clip'):errors.append('ROUTE_NOT_INTEGRATED:'+sid)
        if kind=='animation_clip':
            proof=s.get('animation_proof') or {}
            if proof.get('clean_layout') not in CLEAN_LAYOUTS:errors.append('ANIMATION_NOT_CLEAN:'+sid)
            from .politica_animacao import exigir_acao_canonica
            try:exigir_acao_canonica(proof.get('renderer'),proof.get('acao'))
            except ValueError:errors.append('ANIMATION_ACTION_NOT_REGISTERED:'+sid)
        if kind in ('photo','video','atlas_map') and not (plan.get('media') or {}).get(s.get('asset')):errors.append('SOURCE_MISSING:'+sid)
        if kind=='atlas_map':
            m=(plan.get('media') or {}).get(s.get('asset')) or {}
            try:
                proof=json.loads(Path(m['atlas_proof']).read_text(encoding='utf8'))
                if proof.get('documentary_layout') is not True:errors.append('ATLAS_NOT_DOCUMENTARY:'+sid)
            except (KeyError,TypeError,ValueError,OSError):errors.append('ATLAS_PROOF_MISSING:'+sid)
    from .direcao_short_e306 import direcao_integral
    direction=direcao_integral(plan)
    if direction['status']=='FAIL':errors.append(direction['reason'])
    from .paineis_documentais_e405 import validate
    try:validate(plan)
    except (ValueError,OSError,KeyError,TypeError) as e:errors.append('PANEL_CONTRACT:'+str(e)[:120])
    return {'schema':VERSION,'stage':'plan','ok':not errors,'errors':errors,'direction':direction,'publish':False,'visual_approval':'PENDING'}

def _area(r):
    if not isinstance(r,(list,tuple)) or len(r)!=4 or any(type(x) not in (int,float) or not math.isfinite(x) for x in r):return None
    if not (0<=r[0]<r[2]<=1080.001 and 0<=r[1]<r[3]<=1920.001):return None
    return (r[2]-r[0])*(r[3]-r[1])

def _static_reveal(shot,route,measurements,text_rows):
    """Verify renderer geometry, not image semantics or continuous pixels."""
    planned=route.get('static_reveal')
    actual=shot.get('documentary_static_reveal')
    if actual and actual.get('detail_zoom'):actual=None
    if planned is None and actual is None:
        return ('FAIL','UNEXPECTED_DETAIL_PROBE') if measurements else ('NA','NO_STATIC_REVEAL_REQUEST')
    if not isinstance(planned,dict) or actual!=planned or shot.get('type')!='photo' or route.get('route')!='TAIWAN_MEDIA':
        return 'FAIL','STATIC_REVEAL_CONTRACT_DIVERGENCE'
    sha=planned.get('sha256')
    asset=shot.get('asset','')
    if not isinstance(sha,str) or len(sha)!=64 or not any(asset.endswith(sha+e) for e in ('.jpg','.png','.webp')) or shot.get('photo_crop_preview') or shot.get('photo_framing')!='integral':
        return 'FAIL','STATIC_REVEAL_SOURCE_BINDING'
    bbox=planned.get('bbox')
    if not isinstance(bbox,list) or len(bbox)!=4 or any(type(x) not in (float,int) or not math.isfinite(x) for x in bbox) or not (0<bbox[0]<bbox[2]<1 and 0<bbox[1]<bbox[3]<1):
        return 'FAIL','STATIC_REVEAL_SOURCE_REGION'
    if not measurements:return 'FAIL','STATIC_REVEAL_RENDER_PROBE_MISSING'
    onset=planned.get('at')
    if type(onset) not in (int,float) or not math.isfinite(onset):return 'FAIL','STATIC_REVEAL_TIME'
    for m in measurements:
        at=m.get('at');opacity=m.get('opacity');media=m.get('media');box=m.get('box')
        if any(m.get(k)!=planned.get(k) for k in ('sha256','revisao_id','label')):
            return 'FAIL','STATIC_REVEAL_PROBE_BINDING'
        if type(at) not in (int,float) or not math.isfinite(at) or not onset+.28<=at<shot['end']-shot['start']+.001 or type(opacity) not in (int,float) or not .99<=opacity<=1:
            return 'FAIL','STATIC_REVEAL_TIME_OR_OPACITY'
        if not _area(media) or not _area(box) or not any(p.get('media')==media for p in text_rows):
            return 'FAIL','STATIC_REVEAL_VIEWPORT'
        x,y,r,b=media;w=r-x;h=b-y
        expected=[x+bbox[0]*w-14,y+bbox[1]*h-14,x+bbox[2]*w+14,y+bbox[3]*h+14]
        if any(abs(a-b)>1 for a,b in zip(expected,box)) or not (x+4<=box[0]<box[2]<=r-4 and y+4<=box[1]<box[3]<=b-4):
            return 'FAIL','STATIC_REVEAL_REGION_PROJECTION'
    return 'PENDING','STATIC_REVEAL_MEASURED_PIXEL_REVIEW_REQUIRED'

def maximum_integral_rect(dims):
    if not isinstance(dims,(list,tuple)) or len(dims)!=2 or any(type(v) not in (int,float) or not math.isfinite(v) or v<=0 for v in dims) or dims[0]<dims[1]:
        return None
    w,h=dims;scale=min(1080/w,898/h);width=w*scale
    return [(1080-width)/2,450,(1080+width)/2,450+h*scale]

def contextual_fact_rect(dims,claim,relation=None):
    """Compact adjacent indicator, without altering source pixels."""
    if relation or claim.get('fixture') is not False or claim.get('shape') not in ('scalar','interval','area'):
        return None
    media=maximum_integral_rect(dims)
    if media is None:return None
    def intersects(a,b):return a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1]
    reserved=[media,[64,300,520,342],[64,346,204,351],[64,370,1008,440],[64,1360,906,1510]]
    candidates=[]
    for y in range(450,1510-180+1,15):
        for x in range(36,1044-420+1,36):
            rect=[x,y,x+420,y+180]
            if any(intersects(rect,b) for b in reserved):continue
            score=abs(y+90-(media[1]+media[3])/2)+abs(x+210-800)*.1
            candidates.append((score,rect))
    return min(candidates,key=lambda z:z[0])[1] if candidates else None

def attached_quantity_layout(dims,review,sha,claim,relation=None):
    """Reviewed normalized source geometry; never infer location from a number."""
    if not isinstance(review,dict) or review.get('schema')!='coringa.motion.attached.review.v1' or review.get('publish') is not False or review.get('sha256')!=sha or not isinstance(review.get('review_ref'),str) or not review['review_ref'] or relation or claim.get('fixture') is not False or claim.get('shape') not in ('scalar','interval','area'):
        return None
    if not isinstance(dims,(list,tuple)) or len(dims)!=2 or any(type(v) not in (int,float) or not math.isfinite(v) or v<=0 for v in dims):return None
    def box(b):return isinstance(b,list) and len(b)==4 and all(type(v) in (int,float) and math.isfinite(v) for v in b) and 0<=b[0]<b[2]<=1 and 0<=b[1]<b[3]<=1
    def contains(a,b):return a[0]<=b[0] and a[1]<=b[1] and a[2]>=b[2] and a[3]>=b[3]
    def hit(a,b):return a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1]
    crop=review.get('crop',[0,0,1,1]);target=review.get('target');slot=review.get('slot');protect=review.get('protected')
    if not all(box(b) for b in [crop,target,slot]) or not isinstance(protect,list) or not protect or not all(box(b) for b in protect):return None
    if not all(contains(crop,b) for b in [target,slot,*protect]) or any(hit(slot,b) for b in [target,*protect]):return None
    label=review.get('label')
    if not isinstance(label,str) or len(label)>64 or not label.strip():return None
    balanced=review.get('composition')=='BALANCED_PRIVATE_CANDIDATE'
    crop_only=review.get('crop_only',[])
    if not isinstance(crop_only,list) or not all(box(b) and contains(crop,b) for b in crop_only):return None
    w,h=dims;cw=(crop[2]-crop[0])*w;ch=(crop[3]-crop[1])*h
    scale=min(1080/cw,(1920 if balanced else 1080)/ch);width=cw*scale;height=ch*scale
    top=(max(0,min(100,(1920-height)/2)) if balanced else 280) if crop!=[0,0,1,1] or (balanced and w<h) else 450
    media=[(1080-width)/2,top,(1080+width)/2,top+height]
    if media[3]>(1920.001 if balanced else 1360.001):return None
    def project(b):return [round(media[0]+(b[0]-crop[0])*w*scale,4),round(top+(b[1]-crop[1])*h*scale,4),round(media[0]+(b[2]-crop[0])*w*scale,4),round(top+(b[3]-crop[1])*h*scale,4)]
    rect=project(slot);anchor=project(target)
    reserved=[[64,300,520,342],[64,346,204,351],[64,370,1008,440],[64,1360,906,1510]]
    if any(hit(r,b) for r in reserved for b in [rect,anchor,*map(project,protect)]):return None
    if rect[2]-rect[0]<(320 if balanced else 190) or rect[3]-rect[1]<(110 if balanced else 70):return None
    out={'mode':'OVER_MEDIA_ATTACHED','rect':rect,'target':anchor,'media':[round(v,4) for v in media],'crop':crop,'label':label,'review':review}
    if balanced:
        # Explicit private trial. Header/caption may overlay ordinary pixels,
        # never the reviewed essential regions, target or callout.
        if not 650<=(rect[1]+rect[3])/2<=1250:return None
        out['composition']='BALANCED_PRIVATE_CANDIDATE'
    return out

def reviewed_attachment_candidates(review,dims):
    """Generate positions only inside explicitly reviewed overlay-safe regions.
    A target bbox alone does not establish safe space or permission to crop.
    Existing explicit candidate arrays remain valid.
    """
    if not isinstance(review,dict) or not isinstance(dims,(list,tuple)) or len(dims)!=2 or any(type(v) not in (int,float) or not math.isfinite(v) or v<=0 for v in dims):return [],[]
    def valid(b):return isinstance(b,list) and len(b)==4 and all(type(v) in (float,int) and math.isfinite(v) for v in b) and 0<=b[0]<b[2]<=1 and 0<=b[1]<b[3]<=1
    crops=review.get('crop_candidates',[review.get('crop',[0,0,1,1])])
    slots=review.get('slot_candidates',[review.get('slot')])
    if 'overlay_safe_regions' in review:
        regions=review['overlay_safe_regions']
        if not isinstance(regions,list) or not 1<=len(regions)<=8 or not all(valid(r) for r in regions):return [],[]
        slots=[]
        for x,y,r,b in regions:
            # Full free region and smaller centered/edge-aligned alternatives.
            for wf,hf in ((1,1),(.8,.8),(.65,.65)):
                w=(r-x)*wf;h=(b-y)*hf
                for dx,dy in ((.5,.5),(0,.5),(1,.5),(.5,0),(.5,1)):
                    left=x+(r-x-w)*dx;top=y+(b-y-h)*dy
                    box=[round(left,7),round(top,7),round(left+w,7),round(top+h,7)]
                    if box not in slots:slots.append(box)
        # Bound work deterministically. Never invent a free region.
        slots=slots[:120]
    if not isinstance(crops,list) or not isinstance(slots,list) or not 1<=len(crops)<=24 or not 1<=len(slots)<=120:return [],[]
    if not all(valid(c) for c in crops):return [],[]
    return crops,slots

def select_attached_quantity_layout(dims,review,sha,claim,relation=None):
    """Rank reviewed candidates independent of topic, carry the complete
    selection input for a deterministic second check at the fiscal.
    """
    crops,slots=reviewed_attachment_candidates(review,dims)
    candidates=[]
    for crop in crops:
        for slot in slots:
            r={k:v for k,v in review.items() if k not in ('crop_candidates','slot_candidates','overlay_safe_regions')}
            r.update(crop=crop,slot=slot,composition='BALANCED_PRIVATE_CANDIDATE')
            layout=attached_quantity_layout(dims,r,sha,claim,relation)
            if layout:
                media=layout['media'];rect=layout['rect']
                area=(media[2]-media[0])*(media[3]-media[1])
                size=(rect[2]-rect[0])*(rect[3]-rect[1])
                central=abs((rect[1]+rect[3])/2-960)+.35*abs((rect[0]+rect[2])/2-540)
                candidates.append(((-area,-min(size,100000),central),layout))
    if not candidates:return None
    best=min(candidates,key=lambda x:x[0])[1]
    best['selection_review']=review
    best['selection_count']=len(candidates)
    return best

def attached_reveal_at(anchor,presentation):
    # Preserve the measured factual anchor; the graphic may lead it by at
    # most 650ms, after at least 350ms of contextual media.
    at=anchor['at']
    return max(.35,at-.65) if (presentation or {}).get('composition')=='BALANCED_PRIVATE_CANDIDATE' else at

def _chart_alternative(s,r,measurements,contexts,q,props):
    """Source-bound native chart candidate; no semantic or pixel approval."""
    claim=s.get('documentary_chart_trial');anchor=s.get('documentary_chart_anchor');context=s.get('documentary_chart_context')
    if not all(isinstance(x,dict) for x in (claim,anchor,context)) or any(x.get('publish') is not False for x in (claim,anchor,context)):
        return 'FAIL','CHART_CONTRACT'
    if (s.get('type')!='photo' or s.get('graphic_original') is not True or s.get('asset') or s.get('evidence')!='explainer'
        or r.get('chart_claim')!=claim or r.get('chart_anchor')!=anchor or r.get('chart_context')!=context or r.get('chart_relation')!=s.get('documentary_chart_relation')
        or r.get('context_sha256')!=context.get('sha256') or r.get('quantitative_source')!=(claim.get('source') or {}).get('url')
        or not r.get('credit') or not r.get('page') or r.get('placement')!='CHART_SOURCE_AND_DESCRIPTION_REVIEW_PENDING'):
        return 'FAIL','CHART_MANIFEST_DIVERGENCE'
    at=anchor.get('at');span=s['end']-s['start']
    if props.get('documentary_caption_origin')!='PALAVRAS_MEDIDAS' or not props.get('scene_narration_asset') or type(at) not in (float,int) or not math.isfinite(at) or not .35<=at<=span-1.4+1e-6:
        return 'FAIL','CHART_MEASURED_ANCHOR'
    if not any(g.get('start',0)<=s['start']+at+.034 and g.get('end',0)>s['start']+at and any(w.get('w')==anchor.get('word') for w in g.get('words',[])) for g in props.get('documentary_captions',[])):
        return 'FAIL','CHART_CAPTION_ANCHOR'
    if not measurements or not contexts:return 'FAIL','CHART_OR_CONTEXT_PROBE_MISSING'
    expected_media=maximum_integral_rect(context.get('dimensions'))
    presentation=context.get('presentation')
    if expected_media is None and not (isinstance(presentation,dict) and presentation.get('mode')=='OVER_MEDIA_ATTACHED'):return 'FAIL','CHART_CONTEXT_DIMENSIONS'
    compact=presentation is not None
    expected_chart=[36,450,1044,1248]
    if compact and not isinstance(presentation,dict):return 'FAIL','CHART_CONTEXTUAL_CONTRACT'
    attached=compact and presentation.get('mode')=='OVER_MEDIA_ATTACHED'
    if attached:
        selection=presentation.get('selection_review')
        expected=select_attached_quantity_layout(context.get('dimensions'),selection,context.get('sha256'),claim,s.get('documentary_chart_relation')) if selection is not None else attached_quantity_layout(context.get('dimensions'),presentation.get('review'),context.get('sha256'),claim,s.get('documentary_chart_relation'))
        if expected is None or expected!=presentation:return 'FAIL','CHART_ATTACHED_CONTRACT'
        expected_media=expected['media'];expected_chart=expected['rect']
    elif compact:
        rect=contextual_fact_rect(context.get('dimensions'),claim,s.get('documentary_chart_relation'))
        if rect is None or presentation!={'mode':'ADJACENT','rect':rect}:
            return 'FAIL','CHART_CONTEXTUAL_CONTRACT'
        expected_chart=rect
    reveal_at=attached_reveal_at(anchor,presentation)
    def valid_time(m):
        t=m.get('at')
        return type(t) in (int,float) and math.isfinite(t) and 0<=t<span+.001
    for m in contexts:
        if not valid_time(m) or (not compact and m['at']>at+.25) or (compact and m.get('opacity')!=1) or m.get('asset')!=context.get('asset') or m.get('kind')!=context.get('kind') or not _area(m.get('media')) or any(abs(a-b)>.01 for a,b in zip(m['media'],expected_media)):
            return 'FAIL','CHART_CONTEXT_PROBE_BINDING'
    if not any(m['at']<reveal_at and m.get('opacity')==1 for m in contexts):return 'FAIL','CHART_CONTEXT_NOT_ESTABLISHED'
    if compact and not any(m['at']>=span-.12 and m.get('opacity')==1 for m in contexts):return 'FAIL','CHART_CONTEXT_NOT_PRESERVED'
    for m in measurements:
        if compact and m.get('presentation')!=presentation.get('mode'):return 'FAIL','CHART_CONTEXTUAL_PROBE_MISSING'
        if attached and (m.get('target')!=presentation['target'] or m.get('leader') is not True):return 'FAIL','CHART_ATTACHED_LINK'
        opacity=m.get('opacity')
        if not valid_time(m) or m['at']<reveal_at-.001 or m.get('claim')!=claim or m.get('relation')!=s.get('documentary_chart_relation') or m.get('fit') is not True or m.get('rect')!=expected_chart or type(opacity) not in (int,float) or not 0<opacity<=1:
            return 'FAIL','CHART_RENDER_DIVERGENCE'
    if presentation and presentation.get('composition')=='BALANCED_PRIVATE_CANDIDATE' and not any(m['at']<=reveal_at+.12 for m in measurements):return 'FAIL','CHART_ATTACHED_LATE_ENTRY'
    if not any(m.get('opacity')>=.99 for m in measurements):return 'FAIL','CHART_NOT_FULLY_REVEALED'
    # Geometry of real SVG ink, not host size or pixel coverage. Conservative
    # floor catches gross miniaturization; a pass does not certify optimal art.
    for m in measurements:
        ink=m.get('ink');progress=m.get('progress')
        if not isinstance(ink,list) or len(ink)!=4 or any(type(v) not in (int,float) or not math.isfinite(v) for v in ink) or type(progress) not in (float,int) or not math.isfinite(progress) or not 0<=progress<=1:
            return 'FAIL','CHART_INK_OR_PROGRESS_MISSING'
        x,y,width,height=ink
        if x<-.01 or y<-.01 or width<=0 or height<=0 or x+width>1.01 or y+height>1.01:
            return 'FAIL','CHART_INK_OUTSIDE_VIEWBOX'
    final=[m for m in measurements if m['opacity']>=.99 and m['progress']>=.99]
    if not final or not any(m['progress']<.5 for m in measurements):
        return 'FAIL','CHART_PROGRESS_NOT_OBSERVED'
    if compact and any(type(m.get('value_font')) not in (int,float) or m['value_font']<(42 if attached and presentation.get('composition') else 30 if attached else 42) or type(m.get('scope_font')) not in (int,float) or m['scope_font']<(24 if attached and presentation.get('composition') else 18 if attached else 24) for m in final):return 'FAIL','CHART_CONTEXTUAL_FONT'
    if any(m['ink'][2]<.5 or m['ink'][3]<.35 for m in final):
        return 'FAIL','CHART_INK_UNDERSIZED'
    if not q or any(m.get('safeTrialStatus')!='E3885_TAIWAN_CHART_PENDING' or m.get('role')!='subtitle' or m.get('fits') is not True or m.get('evidenceCollision') is True or type(m.get('font')) not in (int,float) or m['font']<46 for m in q):
        return 'FAIL','CHART_TAIWAN_CAPTION'
    return 'PENDING','CHART_MEASURED_PIXEL_AND_ATTRIBUTION_REVIEW_REQUIRED'

def supplement_geometry(shot,review,sha,claim):
    """No crop or replacement: project observed regions through the existing
    integral viewport. Refuse specialized or moving transforms not modeled here.
    """
    if claim.get('fixture') is not False or claim.get('shape') not in ('scalar','interval','area'):return None
    return _supplement_geometry(shot,review,sha)

def _supplement_geometry(shot,review,sha):
    """Pure geometric projection, also used by isolated silent pixel QA.
    This helper does NOT authorize a factual or narrated supplement."""
    if not isinstance(review,dict) or review.get('schema')!='coringa.motion.attached.review.v1' or review.get('publish') is not False or review.get('sha256')!=sha or not review.get('review_ref'):return None
    kind=shot.get('type')
    if kind in ('photo','video'):
        if not shot.get('documentary_clean_credit') or any(shot.get(k) for k in ('documentary_chart_trial','documentary_reported_fact','documentary_static_reveal','documentary_comparison_panel','documentary_causal_stage','photo_crop_preview','framing_positions','documentary_viewport','documentary_observed_label','documentary_detail_roi')):return None
        dims=shot.get('source_dimensions')
        if not isinstance(dims,list) or len(dims)!=2 or any(type(v) not in (int,float) or not math.isfinite(v) or v<=0 for v in dims):return None
        if dims[0]>=dims[1]:
            if kind=='photo' and shot.get('photo_framing')!='integral' or kind=='video' and shot.get('video_context_layout') not in ('quadro_integral','cena_integral'):return None
            media=maximum_integral_rect(dims)
        else:
            w,h=dims;scale=min(1080/w,1920/h);media=[(1080-w*scale)/2,(1920-h*scale)/2,(1080+w*scale)/2,(1920+h*scale)/2]
        # All possible canonical text lanes, conservative rather than moving them.
        blocked=[[60,295,1010,445],[60,1095,910,1515]]
    elif kind=='atlas_map' and shot.get('documentary_atlas_taiwan') and review.get('source_dimensions')==[1080,1920] and review.get('target_motion')=='STATIC_SCREEN_TARGET_REVIEWED':
        media=[0,0,1080,1920];blocked=[[60,295,1010,445],[60,1260,910,1410],[150,540,770,1040],[160,1150,760,1240],[454,1574,1037,1766]]
    elif kind=='animation_clip' and (shot.get('animation_proof') or {}).get('clean_layout') in CLEAN_LAYOUTS:
        # Normalized observations project identically for exact 9:16 sources.
        # Require the actual registered raster dimensions, not canvas dimensions.
        dims=shot['animation_proof'].get('dimensions')
        if not isinstance(dims,list) or len(dims)!=2 or any(type(x) is not int or x<=0 for x in dims) or dims[0]*1920!=dims[1]*1080 or review.get('source_dimensions')!=dims:return None
        media=[0,0,1080,1920];blocked=[[60,295,1010,445],[60,1190,910,1580]]
        # Native mechanism itself is protected; only explicitly reviewed free regions outside its reserved stage.
        mode=shot['animation_proof']['clean_layout']
        # The reviewed safe regions, not the entire mechanism stage, govern the optional overlay.
        # Preserve native text and essential components through the review below.
    else:return None
    if not media:return None
    def box(b):return isinstance(b,list) and len(b)==4 and all(type(v) in (int,float) and math.isfinite(v) for v in b) and 0<=b[0]<b[2]<=1 and 0<=b[1]<b[3]<=1
    def hit(a,b):return a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1]
    target=review.get('target');protected=review.get('protected')
    if not box(target) or not isinstance(protected,list) or not protected or not all(box(b) for b in protected):return None
    _,slots=reviewed_attachment_candidates(review,[1080,1920])
    def project(b):return [round(media[0]+b[0]*(media[2]-media[0]),4),round(media[1]+b[1]*(media[3]-media[1]),4),round(media[0]+b[2]*(media[2]-media[0]),4),round(media[1]+b[3]*(media[3]-media[1]),4)]
    t=project(target);candidates=[]
    for b in slots:
        if not box(b) or any(hit(b,z) for z in [target,*protected]):continue
        r=project(b)
        if r[2]-r[0]<320 or r[3]-r[1]<110 or not 650<=(r[1]+r[3])/2<=1250 or any(hit(r,z) for z in blocked):continue
        # Keep all editorial text lanes clear of the callout and its connector.
        if any(hit(t,z) for z in blocked[:2]):continue
        # Connector traverses only a conservative envelope free of other protected boxes.
        cx,cy=(r[0]+r[2])/2,(r[1]+r[3])/2;tx,ty=(t[0]+t[2])/2,(t[1]+t[3])/2
        line=[min(cx,tx)-3,min(cy,ty)-3,max(cx,tx)+3,max(cy,ty)+3]
        if any(hit(line,z) for z in blocked[:2]) or any(hit(line,project(z)) and not hit(z,target) for z in protected):continue
        candidates.append(((-min((r[2]-r[0])*(r[3]-r[1]),100000),abs((r[1]+r[3])/2-960)+.35*abs((r[0]+r[2])/2-540)),r))
    if not candidates:return None
    return {'rect':min(candidates,key=lambda x:x[0])[1],'target':t,'media':[round(v,4) for v in media],'composition':'BALANCED_PRIVATE_CANDIDATE'}

def supplement_window(shot,review,anchor,geometry):
    """Limit the overlay to the reviewed source interval, not the whole
    scene by default. The original camera/clip continues unchanged.
    Review is an explicit observation, not proof of continuous tracking.
    """
    if not isinstance(review,dict) or not isinstance(anchor,dict):return None
    a=anchor.get('at')
    span=shot['end']-shot['start']
    def num(v):return type(v) in (int,float) and math.isfinite(v)
    if not num(a) or not .35<=a<=span-1.4+1e-8:return None
    start=attached_reveal_at(anchor,geometry)
    end=span
    if shot.get('type')!='photo':
        source=shot.get('source_in_seconds',0)
        rs=review.get('source_in');length=review.get('reviewed_span')
        if not all(num(x) for x in (source,rs,length)) or min(source,rs)<0 or length<=0:return None
        # Native clips are played from frame zero. Do not accept an offset
        # the renderer does not apply. Restrict time projection to frame-
        # aligned source and shot starts rather than infer subframe tracking.
        if shot.get('type') in ('atlas_map','animation_clip') and source!=0:return None
        if any(abs(x*30-round(x*30))>1e-6 for x in (source,shot['start'])):return None
        if rs>source+start+1e-8:return None
        end=min(span,rs+length-source)
        if end<a+1.4-1e-8:return None
    return {'from':start,'until':end}

def _supplement(s,r,measurements,contexts,text,props):
    v=s.get('documentary_motion_supplement')
    if v is None:return ('FAIL','ORPHAN_SUPPLEMENT') if r.get('motion_supplement') or measurements or contexts else ('NA','NO_SUPPLEMENT')
    if not isinstance(v,dict) or r.get('motion_supplement')!=v or v.get('publish') is not False or v.get('asset')!=s.get('asset') or v.get('kind')!=s.get('type'):return 'FAIL','SUPPLEMENT_BINDING'
    claim=v.get('claim') or {};anchor=v.get('anchor') or {};at=anchor.get('at');span=s['end']-s['start']
    geometry=supplement_geometry(s,v.get('review'),v.get('sha256'),claim)
    if not geometry or geometry!=v.get('geometry') or not s.get('asset','').endswith(v['sha256']+('.jpg' if s['type']=='photo' else '.mp4')):return 'FAIL','SUPPLEMENT_GEOMETRY'
    if props.get('documentary_caption_origin')!='PALAVRAS_MEDIDAS' or not props.get('scene_narration_asset') or type(at) not in (int,float) or not .35<=at<=span-1.4 or not any(g['start']<=s['start']+at+.034 and g['end']>s['start']+at and any(w['w']==anchor.get('word') for w in g['words']) for g in props.get('documentary_captions',[])):return 'FAIL','SUPPLEMENT_ANCHOR'
    window=supplement_window(s,v.get('review'),anchor,geometry)
    if not window or v.get('window')!=window:return 'FAIL','SUPPLEMENT_REVIEW_WINDOW'
    reveal=window['from'];until=window['until']
    if not contexts or not measurements:return 'FAIL','SUPPLEMENT_PROBES_MISSING'
    if any(m.get('asset')!=v['asset'] or m.get('kind')!=v['kind'] or m.get('opacity')!=1 or m.get('media')!=geometry['media'] or type(m.get('at')) not in (float,int) or not 0<=m['at']<span+.001 for m in contexts) or min(m['at'] for m in contexts)>=reveal or max(m['at'] for m in contexts)<span-.12:return 'FAIL','SUPPLEMENT_MEDIA_DIVERGENCE'
    for m in measurements:
        ink=m.get('ink')
        if m.get('claim')!=claim or m.get('rect')!=geometry['rect'] or m.get('target')!=geometry['target'] or m.get('fit') is not True or m.get('leader') is not True or type(m.get('at')) not in (int,float) or not reveal-.001<=m['at']<until or type(m.get('progress')) not in (int,float) or not 0<=m['progress']<=1 or not isinstance(ink,list) or len(ink)!=4 or not all(type(x) in (float,int) and math.isfinite(x) for x in ink) or min(ink)<-.01 or ink[0]+ink[2]>1.01 or ink[1]+ink[3]>1.01:return 'FAIL','SUPPLEMENT_RENDER'
    if min(m['at'] for m in measurements)>reveal+.12 or max(m['at'] for m in measurements)<until-.12 or not any(m['progress']<.5 for m in measurements) or not any(m['progress']>=.99 and m.get('value_font',0)>=42 and m.get('scope_font',0)>=24 and m['ink'][2]>=.5 and m['ink'][3]>=.35 for m in measurements):return 'FAIL','SUPPLEMENT_TIMING_OR_READABILITY'
    if not text or any(m.get('fits') is not True or m.get('evidenceCollision') is True for m in text):return 'FAIL','SUPPLEMENT_TEXT'
    return 'PENDING','SUPPLEMENT_MEASURED_PIXEL_REVIEW_REQUIRED'

def fiscalizar_cenas(props,identity,probes,detail_probes=None,chart_probes=None,context_probes=None):
    """Measured DOM geometry, not pixel/continuous semantic certification.
    Missing proof stays PENDING or FAIL; never collapse to a green total.
    """
    shots=props.get('shots') or [];routes=identity.get('routes') or []
    by_id={r.get('id'):r for r in routes};rows=[]
    errors=[]
    detail_probes=detail_probes or []
    chart_probes=chart_probes or [];context_probes=context_probes or []
    if any(by_id.get(p.get('shot'),{}).get('route')!='NATIVE_CHART_ALTERNATIVE' and not by_id.get(p.get('shot'),{}).get('motion_supplement') for p in chart_probes+context_probes):errors.append('UNBOUND_CHART_PROBE')
    if any(p.get('shot') not in by_id for p in detail_probes):errors.append('UNBOUND_DETAIL_PROBE')
    if not shots or len(by_id)!=len(routes) or len({s.get('id') for s in shots})!=len(shots) or set(by_id)!={s.get('id') for s in shots}:errors.append('IDENTITY_SCENE_BINDING')
    if any(p.get('shot') not in by_id for p in probes):errors.append('UNBOUND_PROBE')
    if props.get('private_review_only') is not True or props.get('preview') is not True:errors.append('NOT_PRIVATE')
    for s in shots:
        sid=s.get('id');r=by_id.get(sid,{})
        q=[p for p in probes if p.get('shot')==sid]
        rules={}
        def add(rule,status,reason,**evidence):rules[rule]={'status':status,'reason':reason,**evidence}
        kind=s.get('type')
        if r.get('type')!=kind:add('ROUTE','FAIL','TYPE_DIVERGENCE')
        elif r.get('route')=='NATIVE_CHART_ALTERNATIVE':
            status,reason=_chart_alternative(s,r,[x for x in chart_probes if x.get('shot')==sid],[x for x in context_probes if x.get('shot')==sid],q,props)
            add('CHART',status,reason)
            add('TAIWAN','PASS' if status=='PENDING' else 'FAIL','MEASURED_CHART_TAIWAN' if status=='PENDING' else 'CHART_IDENTITY_NOT_PROVED')
            presentation=(s.get('documentary_chart_context') or {}).get('presentation') or {}
            if presentation.get('composition')=='BALANCED_PRIVATE_CANDIDATE':
                measured=[_area(x.get('media')) for x in context_probes if x.get('shot')==sid]
                expected_area=_area(presentation.get('media'))
                ok=bool(measured) and bool(expected_area) and all(x is not None and abs(x-expected_area)<=max(1,expected_area*.001) for x in measured)
                add('ATTACHED_OCCUPATION','PASS' if ok and status=='PENDING' else 'FAIL','MEASURED_SELECTED_GEOMETRY' if ok else 'OCCUPATION_DIVERGENCE',canvas_fraction=round(expected_area/(1080*1920),4) if expected_area else None,reviewed_candidates=presentation.get('selection_count'),pixel_approval=False)

            add('ROUTE','PENDING' if status=='PENDING' else 'FAIL','PRIVATE_ALTERNATIVE_NOT_CANONICAL')
        elif kind in ('photo','video') and r.get('route')=='TAIWAN_MEDIA':
            add('ROUTE','PASS','CANONICAL_REAL_MEDIA')
            subtitles=[x for x in q if x.get('role')=='subtitle']
            allowed=('E386_TAIWAN_UI_REVIEW_PENDING','E387_TAIWAN_CLEAN_PENDING','E388_TAIWAN_OVERLAY_PENDING','E403_TAIWAN_PROTECTED_PENDING')
            good=bool(q) and all(x.get('safeTrialStatus') in allowed and not x.get('taiwanTrialBlocked') for x in q)
            add('TAIWAN','PASS' if good else 'FAIL','MEASURED_TAIWAN' if good else 'MISSING_OR_FALLBACK')
            visible_source=any(x.get('role')=='source' for x in q)
            placement=r.get('placement')
            if placement=='POST_DESCRIPTION':
                valid=bool(s.get('documentary_clean_credit')) and not visible_source and bool(r.get('credit')) and bool(r.get('page'))
                add('CREDIT','PASS' if valid else 'FAIL','DESCRIPTION_WITH_FULL_MANIFEST' if valid else 'DUPLICATE_OR_MISSING_CREDIT')
            elif placement=='ON_SCREEN':
                add('CREDIT','PENDING','ATTRIBUTION_EXCEPTION_REVIEW',placement_reason=r.get('placement_reason'))
            else:add('CREDIT','FAIL','PLACEMENT_MISSING')
            dims=s.get('source_dimensions')
            areas=[_area(x.get('media')) for x in q]
            if isinstance(dims,(list,tuple)) and len(dims)==2 and all(type(x) in (int,float) and math.isfinite(x) and x>0 for x in dims) and dims[0]<dims[1]:
                max_area=min(1080/dims[0],1920/dims[1])**2*dims[0]*dims[1]
                if not areas or any(x is None for x in areas):add('PORTRAIT_FILL','FAIL','MEASUREMENTS_MISSING')
                else:
                    ratio=min(areas)/max_area
                    add('PORTRAIT_FILL','PASS' if ratio>=.95 else 'FAIL','MAXIMUM_CONTAIN_RELATIVE',ratio=round(ratio,4),minimum=.95)
            else:add('PORTRAIT_FILL','NA','NOT_NATIVE_PORTRAIT')
            expected=maximum_integral_rect(dims)
            integral=(kind=='photo' and s.get('photo_framing')=='integral' and not s.get('photo_crop_preview') and not (s.get('documentary_static_reveal') or {}).get('detail_zoom') and not s.get('documentary_comparison_panel')) or (kind=='video' and (s.get('documentary_integral_required') or s.get('video_context_layout')=='quadro_integral') and not s.get('documentary_reported_fact'))
            if props.get('documentary_contract_version')==VERSION and placement=='POST_DESCRIPTION' and integral and expected:
                ok=bool(q) and all(_area(x.get('media')) and all(abs(a-b)<=.1 for a,b in zip(x['media'],expected)) for x in q)
                add('INTEGRAL_FILL','PASS' if ok else 'FAIL','MAXIMUM_PROTECTED_CONTAIN' if ok else 'UNDERSIZED_OR_DIVERGENT_INTEGRAL_MEDIA',expected=expected)
            else:add('INTEGRAL_FILL','NA','OTHER_PROTECTED_OR_SPECIALIZED_ROUTE')
            has_caption=any(c.get('start',0)<s.get('end',0) and c.get('end',0)>s.get('start',0) for c in props.get('documentary_captions',[]))
            if has_caption and not subtitles:add('CAPTION','FAIL','MEASURED_CAPTION_MISSING')
            elif subtitles:
                ok=all(x.get('fits') is True and type(x.get('font')) in (int,float) and x['font']>=46 for x in subtitles)
                add('CAPTION','PASS' if ok else 'FAIL','FONT_AND_FIT',minimum_font=46)
            else:add('CAPTION','NA','NO_CAPTION_IN_PRIVATE_PROOF')
            if not q or any(x.get('fits') is not True or x.get('evidenceCollision') is True for x in q):add('ROI','FAIL','MISSING_PROBE_OR_OBSERVED_COLLISION')
            elif any(x.get('unknownEvidenceOverlay') is True for x in q):add('ROI','PENDING','UNKNOWN_OVERLAY_NEEDS_PIXEL_REVIEW')
            else:add('ROI','PENDING','NO_MEASURED_COLLISION_NOT_SEMANTIC_APPROVAL')
        elif props.get('documentary_contract_version')==VERSION and kind in ('animation_clip','atlas_map'):
            is_map=kind=='atlas_map'
            proof=s.get('animation_proof') or {}
            expected='E405_ATLAS_TAIWAN_PENDING' if is_map else proof.get('clean_layout')
            digest=r.get('sha256')
            asset=s.get('asset') or ''
            bound=isinstance(digest,str) and len(digest)==64 and asset.endswith(digest+'.mp4')
            # A map stage may use a different extension only if it has a separately certified route; currently MP4.
            good_route=bound and ((is_map and r.get('route')=='NATIVE_ATLAS' and s.get('documentary_atlas_layout') is True and s.get('documentary_atlas_taiwan') is True) or (not is_map and r.get('route')=='CLEAN_ANIMATION' and expected in CLEAN_LAYOUTS and digest==proof.get('sha256')))
            add('ROUTE','PASS' if good_route else 'FAIL','BOUND_SPECIALIZED_CLIP' if good_route else 'SPECIALIZED_BINDING_MISSING')
            good=bool(q) and all(x.get('safeTrialStatus')==expected and x.get('fits') is True and not x.get('evidenceCollision') for x in q)
            add('TAIWAN','PASS' if good else 'FAIL','MEASURED_SPECIALIZED_LANES' if good else 'MISSING_OR_CONFLICTING_LANES')
            subs=[x for x in q if x.get('role')=='subtitle']
            has_caption=any(x.get('start',0)<s.get('end',0) and x.get('end',0)>s.get('start',0) for x in props.get('documentary_captions',[]))
            if has_caption:
                ok=bool(subs) and all(x.get('fits') is True and type(x.get('font')) in (int,float) and x['font']>=46 for x in subs)
                add('CAPTION','PASS' if ok else 'FAIL','MEASURED_SPECIALIZED_CAPTION')
            else:add('CAPTION','NA','NO_CAPTION_IN_PRIVATE_PROOF')
            visible=any(x.get('role')=='source' for x in q)
            if is_map:
                add('CREDIT','PENDING' if not visible and r.get('placement')=='BAKED_REQUIRED_ATTRIBUTION' else 'FAIL','BAKED_ATTRIBUTION_NEEDS_PIXEL_REVIEW')
                add('GEOGRAPHY','PENDING','GEOGRAPHIC_CONTENT_AND_CAMERA_REVIEW_REQUIRED')
            else:
                desired=r.get('placement')
                credit_ok=(desired=='POST_DESCRIPTION' and not visible) or (desired=='ON_SCREEN' and visible)
                add('CREDIT','PENDING' if credit_ok else 'FAIL','ANIMATION_CREDIT_REVIEW')
                add('MOTION','PENDING','PHYSICS_TEMPORAL_STABILITY_AND_ACTION_REVIEW_REQUIRED')
                from .politica_animacao import evidencia_explicativa_registrada,evidencia_fases_registrada
                try:
                    evidence=evidencia_explicativa_registrada(proof)
                    if r.get('animation_renderer')!=proof.get('renderer') or r.get('animation_action')!=proof.get('acao') or r.get('explanatory_evidence')!=evidence:
                        raise ValueError('E405-ANIMACAO-MANIFESTO-DIVERGENTE')
                    add('EXPLANATORY_OVERLAY','PENDING','ARCHIVED_BAKED_OVERLAY_BOUND_CURRENT_PIXELS_AND_VOICE_PENDING' if evidence else 'NO_REGISTERED_OVERLAY_EVIDENCE',archived_reference=bool(evidence))
                except (ValueError,TypeError,KeyError) as exc:
                    add('EXPLANATORY_OVERLAY','FAIL',str(exc))
                try:
                    phases=evidencia_fases_registrada(proof)
                    if r.get('phase_evidence')!=phases:raise ValueError('E405-FASES-MANIFESTO-DIVERGENTE')
                    if phases:
                        expected_span=math.ceil(phases['frames']/phases['fps']*30-1e-8)/30
                        if abs(s['end']-s['start']-expected_span)>1e-6:raise ValueError('E405-FASES-DURACAO')
                    add('ACTION_PHASES','PENDING','ARCHIVED_PHASES_BOUND_SPEECH_AND_PIXELS_PENDING' if phases else 'NO_REGISTERED_PHASE_EVIDENCE',archived_reference=bool(phases))
                except (ValueError,TypeError,KeyError) as exc:
                    add('ACTION_PHASES','FAIL',str(exc))
            add('ROI','PENDING','CLIP_PIXEL_REVIEW_REQUIRED')
        else:
            add('ROUTE','PENDING','SPECIALIZED_ROUTE_REQUIRES_OWN_PROOF',route=r.get('route'))
            add('TAIWAN','FAIL' if props.get('documentary_contract_version')==VERSION else 'PENDING','SPECIALIZED_IDENTITY_NOT_CERTIFIED')
        if r.get('route')!='NATIVE_CHART_ALTERNATIVE':
            status,reason=_supplement(s,r,[p for p in chart_probes if p.get('shot')==sid],[p for p in context_probes if p.get('shot')==sid],q,props)
            add('MOTION_SUPPLEMENT',status,reason)
        if any(k in s for k in ('documentary_explanatory_focus','documentary_additional_foci')) or any(k in r for k in ('explanatory_focus','additional_foci')):
            from .foco_postvoice_e407 import box,focus_sequence
            try:
                seq=focus_sequence(s)
                valid=bool(seq) and s.get('documentary_explanatory_focus')==r.get('explanatory_focus') and s.get('documentary_additional_foci',[])==r.get('additional_foci',[]) and r.get('route')=='CLEAN_ANIMATION' and not s.get('documentary_motion_supplement')
                last=0
                for focus in seq:
                    valid=valid and isinstance(focus,dict) and focus.get('publish') is False and focus.get('asset')==s.get('asset') and focus.get('sha256')==r.get('sha256') and box(focus.get('bbox')) and box(focus.get('essential_bbox'))
                    if not valid:break
                    l,t,rr,b=focus['bbox'];L,T,R,B=focus['essential_bbox']
                    start,end=focus.get('start_frame'),focus.get('end_frame')
                    anchor=focus.get('anchor') or {};at=anchor.get('at')
                    valid=(L<=l<rr<=R and T<=t<b<=B and type(start) is int and type(end) is int and start>=max(12,last+6) and end-start>=48 and end<=round((s['end']-s['start'])*30)-12 and type(at) in (int,float) and math.isfinite(at) and start+6<=round(at*30)<=end-36)
                    if not valid:break
                    last=end
            except (ValueError,TypeError,KeyError):valid=False
            add('EXPLANATORY_FOCUS','PENDING' if valid else 'FAIL','BOUND_FOCUS_REQUIRES_ANCHORED_PIXEL_REVIEW' if valid else 'FOCUS_MANIFEST_DIVERGENCE')
        mark=s.get('documentary_observed_focus')
        if mark is not None or r.get('observed_focus') is not None:
            valid=False
            if isinstance(mark,dict) and mark==r.get('observed_focus') and mark.get('schema')=='coringa.focus.observed.private.v1' and mark.get('publish') is False and mark.get('asset')==s.get('asset') and not s.get('documentary_motion_supplement') and not s.get('documentary_explanatory_focus'):
                review=mark.get('review') or {};anchor=mark.get('anchor') or {};h=mark.get('sha256');at=anchor.get('at')
                if isinstance(h,str) and s.get('asset','').endswith(h+('.jpg' if kind=='photo' else '.mp4')) and review.get('need_id')==sid and (kind=='photo' or review.get('target_motion')=='STATIC_SCREEN_TARGET_REVIEWED'):
                    g=_supplement_geometry(s,review,h)
                    w=supplement_window(s,review,anchor,g) if g else None
                    if w and type(at) in (int,float) and math.isfinite(at):
                        w={**w,'until':min(w['until'],at+1.8)}
                        valid=(g==mark.get('geometry') and w==mark.get('window') and w['until']-at>=1.4-1e-8 and props.get('documentary_caption_origin')=='PALAVRAS_MEDIDAS' and bool(props.get('scene_narration_asset')) and any(c['start']<=s['start']+at+.034 and c['end']>s['start']+at and any(v['w']==anchor.get('word') for v in c['words']) for c in props.get('documentary_captions',[])))
            add('OBSERVED_FOCUS','PENDING' if valid else 'FAIL','REVIEWED_MARK_PIXELS_PENDING' if valid else 'OBSERVED_FOCUS_BINDING')
        signals=s.get('documentary_signals_e444')
        if signals is not None or r.get('signals_e444') is not None:
            from .sinalizacao_e444 import valid_receipt
            valid=bool(signals and signals==r.get('signals_e444') and valid_receipt(s,signals,props))
            add('SIGNALS_E444','PENDING' if valid else 'FAIL','SOURCE_BOUND_FRAME_PROJECTION_PIXEL_REVIEW_PENDING' if valid else 'SIGNALS_RECEIPT_DIVERGENCE')
        status,reason=_static_reveal(s,r,[p for p in detail_probes if p.get('shot')==sid],q)
        add('STATIC_REVEAL',status,reason)
        rows.append({'id':sid,'kind':kind,'rules':rules})
    from .direcao_short_e306 import direcao_integral
    direction=direcao_integral(props,identity=identity,chart_probes=chart_probes,context_probes=context_probes)
    if direction['status']=='FAIL':errors.append(direction['reason'])
    states=[v['status'] for row in rows for v in row['rules'].values()]
    return {'schema':VERSION,'stage':'measured_layout','scenes':rows,'errors':errors,'direction':direction,
            'status':'FAIL' if errors or 'FAIL' in states else 'PENDING' if 'PENDING' in states else 'MEASURED_PASS',
            'publish':False,'visual_approval':'PENDING','continuous_pixel_review':False}
