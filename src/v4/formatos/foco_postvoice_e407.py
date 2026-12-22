"""Automatic private focus handoff: one visual review, sequential measured word anchors.
Do not synthesize missing geometry, move the original audio or grant rights.
This first integrated route is for registered external clean animation clips.
"""
import copy,hashlib,json,math,re
from pathlib import Path
from .motion_postvoice_e3889 import measured_anchor,verified_asset,digest,token
from . import politica_animacao as PA

def box(b):
    return isinstance(b,list) and len(b)==4 and all(type(v) in (float,int) and math.isfinite(v) for v in b) and 0<=b[0]<b[2]<=1 and 0<=b[1]<b[3]<=1

def validate_proposal(f,samples):
    if f is None:return None
    if not isinstance(f,dict) or set(f)!={'anchor_phrase','anchor_word_index','bbox','essential_bbox','mark','first_sample','last_sample','observation'}:return None
    a,b=f['bbox'],f['essential_bbox'];phrase=f['anchor_phrase'];i=f['anchor_word_index'];lo,hi=f['first_sample'],f['last_sample']
    if not box(a) or not box(b) or not (b[0]<=a[0]<a[2]<=b[2] and b[1]<=a[1]<a[3]<=b[3]):return None
    if not isinstance(phrase,list) or not 2<=len(phrase)<=12 or any(not isinstance(x,str) or not x.strip() for x in phrase) or type(i) is not int or not 0<=i<len(phrase):return None
    if f['mark'] not in ('ellipse','pointer') or type(lo) is not int or type(hi) is not int or not 0<=lo<hi<len(samples) or hi-lo<2:return None
    if not isinstance(f['observation'],str) or len(f['observation'].strip())<40:return None
    return copy.deepcopy(f)

def validate_proposals(value,samples):
    """A legacy single proposal remains valid; a review can propose up to three.
    Invalid entries never grant a focus. Do not truncate an unbounded list."""
    if isinstance(value,dict):value=[value]
    if not isinstance(value,list) or len(value)>3:return []
    out=[]
    for item in value:
        p=validate_proposal(item,samples)
        if p and p not in out:out.append(p)
    return out

def focus_sequence(shot):
    first=shot.get('documentary_explanatory_focus')
    extra=shot.get('documentary_additional_foci',[])
    if not isinstance(extra,list) or len(extra)>2 or (extra and not isinstance(first,dict)):
        raise ValueError('E407-FOCUS-SEQUENCE')
    return ([first] if first is not None else [])+extra

def stable_window(shot,proposal,samples,anchor):
    """Pure timing check, also available before expensive media recovery."""
    duration=shot['end']-shot['start'];frames=round(duration*30)
    try:
        lo=samples[proposal['first_sample']]['time'];hi=samples[proposal['last_sample']]['time']
        if not all(type(v) in (float,int) and math.isfinite(v) for v in (lo,hi)) or not 0<=lo<hi<=duration:raise ValueError()
    except (ValueError,TypeError,KeyError,IndexError):return None,'REVIEWED_SAMPLE_TIME'
    a=round(anchor['at']*30)
    start=max(12,math.ceil(lo*30),a-12)
    end=min(frames-12,math.floor(hi*30),a+60)
    if a-start<6 or end-a<36 or end-start<48:return None,'NO_STABLE_ANCHORED_WINDOW'
    return (start,end),'STABLE_ANCHORED_WINDOW'

def nonoverlapping(candidates):
    # Each candidate is authenticated independently. Shorten only the tail
    # of an earlier gesture if its original minimum readable hold survives.
    # Otherwise keep the earlier explanation and decline the competing one.
    selected=[]
    for raw in sorted(candidates,key=lambda v:(v['start_frame'],v['anchor']['at'],v['end_frame'],v['mark'])):
        v=copy.deepcopy(raw)
        if len(selected)>=3:break
        if any(p['bbox']==v['bbox'] or abs(p['anchor']['at']-v['anchor']['at'])<1 for p in selected):continue
        if selected:
            last=selected[-1]
            stop=min(last['end_frame'],v['start_frame']-6)
            a=round(last['anchor']['at']*30)
            if stop-a<36 or stop-last['start_frame']<48:continue
            last['end_frame']=stop
        selected.append(v)
    return selected

def local_box(b,rect):
    x,y,r,d=rect;w=r-x;h=d-y
    out=[(b[0]*1080-x)/w,(b[1]*1920-y)/h,(b[2]*1080-x)/w,(b[3]*1920-y)/h]
    return out if box(out) else None

def measured_label_anchor(shot,review,words,caps):
    """Literal complete reviewed label; no ambiguous repeated mention."""
    if not isinstance(review,dict):return None
    label=review.get('label')
    if not isinstance(label,str) or not 1<=len(label.split())<=8:return None
    wanted=[token(w) for w in label.split()]
    if any(not w for w in wanted):return None
    # Match the complete reviewed label literally to measured speech.
    # Include adjacent word for a one-token label, never guess a time.
    normalized=[token(w.get('w')) for w in words]
    matches=[]
    for i in range(len(words)-len(wanted)+1):
        if normalized[i:i+len(wanted)]!=wanted:continue
        if words[i]['s']<shot['start'] or words[i+len(wanted)-1]['e']>shot['end']:continue
        matches.append(i)
    if len(matches)!=1:return None
    i=matches[0];j=i+len(wanted)
    if j-i==1:
        if i>0 and words[i-1]['s']>=shot['start']:i-=1;idx=1
        elif j<len(words) and words[j]['e']<=shot['end']:j+=1;idx=0
        else:return None
    else:idx=0
    anchor,_=measured_anchor(shot,{'anchor_phrase':[w['w'] for w in words[i:j]],'anchor_word_index':idx},words,caps)
    return anchor

def observed_mark(shot,review,words,caps,sha):
    """Static legacy mark on the verified integral viewport."""
    from .aderencia_motor_e405 import _supplement_geometry,supplement_window
    if not isinstance(review,dict):return None
    if shot.get('type')!='photo' and review.get('target_motion')!='STATIC_SCREEN_TARGET_REVIEWED':return None
    anchor=measured_label_anchor(shot,review,words,caps)
    if not anchor:return None
    g=_supplement_geometry(shot,review,sha)
    if not g:return None
    window=supplement_window(shot,review,anchor,g)
    if not window:return None
    window={**window,'until':min(window['until'],anchor['at']+1.8)}
    if window['until']-anchor['at']<1.4-1e-8:return None
    return {'schema':'coringa.focus.observed.private.v1','publish':False,'asset':shot['asset'],'sha256':sha,
            'anchor':anchor,'review':copy.deepcopy(review),'geometry':g,'window':window}

def prepare(plan,props,identity,words,sync,public_root,*,lab_review=False):
    report={'publish':False,'route':'EXTERNAL_CLEAN_ANIMATION','rows':[],'applied':[]}
    root=Path(public_root).resolve()
    # The laboratory can exercise the same decision/renderer on a real,
    # manually inspected source without pretending its review was a production
    # approval. A lab-only receipt must never be accepted by the E254 caller.
    if lab_review:
        import os
        if os.environ.get('GITHUB_REF')!='refs/heads/chatgpt-direcao-artistica-20261209' or plan.get('focus_lab_only') is not True or identity.get('focus_lab_only') is not True:
            raise ValueError('E407-FOCUS-LAB-SCOPE')
    if (plan.get('publicar') is not False or identity.get('publish') is not False or props.get('documentary_contract_version')!='coringa.aderencia.e405.v1' or props.get('private_review_only') is not True or props.get('preview') is not True or props.get('documentary_caption_origin')!='PALAVRAS_MEDIDAS' or sync.get('ok') is not True or not verified_asset(root,props.get('scene_narration_asset'))):return props,identity,report
    candidate=copy.deepcopy(props);manifest=copy.deepcopy(identity)
    original={s['id']:s for s in plan.get('shots',[])}
    routes={r['id']:r for r in manifest.get('routes',[])}
    needs={n['id']:n for n in plan.get('necessidades_direcao',[])}
    for s in candidate['shots']:
        if s.get('type')!='animation_clip':continue
        proof=s.get('animation_proof') or {};key=proof.get('renderer','')
        if not key.startswith('external_e406_'):continue
        row={'id':s['id'],'status':'KEEP_EXISTING'};report['rows'].append(row)
        old=original.get(s['id'],{});r=routes.get(s['id'],{});n=needs.get(s['id'],{})
        packet=old.get('animation_review') or {};review=packet.get('art_review') or {}
        entry=PA.POLICY['external_candidates'].get(key,{})
        rect=entry.get('external_source_rect_1080');h=proof.get('sha256');asset=s.get('asset')
        samples=review.get('samples') or [];proposals=validate_proposals(review.get('focus'),samples)
        if not proposals:row['reason']='NO_REVIEWED_FOCUS_BENEFIT';continue
        review_ok=(review.get('status')=='FOCUS_LAB_ONLY' and review.get('origin')=='MANUAL_OBSERVED_SOURCE_QA') if lab_review else (review.get('status')=='PASS' and not review.get('lab_only'))
        if (not review_ok or not re.fullmatch('[a-f0-9]{64}',str(h)) or asset!='animation_e213/'+h+'.mp4' or entry.get('reference_sha256')!=h or r.get('route')!='CLEAN_ANIMATION' or r.get('sha256')!=h or packet.get('sha256')!=h or review.get('sha256')!=h or review.get('need_id')!=s['id'] or review.get('publish') is not False or packet.get('fatos')!=n.get('fatos') or packet.get('acao')!=n.get('mostrar') or hashlib.sha256(json.dumps(review,sort_keys=True,ensure_ascii=False).encode()).hexdigest()!=packet.get('revisao_id') or (old.get('start'),old.get('end'))!=(s['start'],s['end']) or s.get('documentary_motion_supplement')):
            row['reason']='UNBOUND_OR_CONFLICTING_REVIEW';continue
        p=(root/asset).resolve()
        if not p.is_relative_to(root) or not p.is_file() or digest(p)!=h:row['reason']='ASSET_BYTES';continue
        if not isinstance(rect,list) or len(rect)!=4 or not all(type(x) is int for x in rect) or not (0<=rect[0]<rect[2]<=1080 and 450<=rect[1]<rect[3]<=1350):row['reason']='SOURCE_RECT';continue
        options=[];decisions=[];row['decisions']=decisions
        for f in proposals:
            decision={'phrase':f['anchor_phrase'],'status':'KEEP_EXISTING'};decisions.append(decision)
            target=local_box(f['bbox'],rect);essential=local_box(f['essential_bbox'],rect)
            if target is None or essential is None:decision['reason']='GEOMETRY_OUTSIDE_MEDIA';continue
            anchor,reason=measured_anchor(s,f,words,props.get('documentary_captions') or [])
            if not anchor:decision['reason']=reason;continue
            timing,reason=stable_window(s,f,samples,anchor)
            if timing is None:decision.update(reason=reason,anchor=anchor);continue
            start,end=timing
            # Preserve every essential referent; use pointer only if widening
            # would lose context. No arbitrary zoom just to fill the frame.
            available=min(1320-rect[1],(rect[3]-rect[1])*1.55)/(rect[3]-rect[1])
            zoom=min(1.9,.82/(essential[2]-essential[0]),.82*available/(essential[3]-essential[1]))
            focus={'schema':'coringa.focus.postvoice.private.v1','publish':False,'asset':asset,'sha256':h,'rect':rect,'bbox':target,'essential_bbox':essential,'mark':f['mark'],'zoom':max(1.,zoom),'start_frame':start,'end_frame':end,'anchor':anchor,'review_id':packet['revisao_id']}
            options.append(focus);decision.update(status='ELIGIBLE',anchor=anchor)
        selected=nonoverlapping(options)
        if not selected:
            row['reason']=decisions[0].get('reason','NO_NONOVERLAPPING_FOCUS');continue
        first=selected[0]
        s['documentary_explanatory_focus']=first;r['explanatory_focus']=copy.deepcopy(first)
        if len(selected)>1:
            s['documentary_additional_foci']=selected[1:]
            r['additional_foci']=copy.deepcopy(selected[1:])
        row.update(status='PRIVATE_FOCUS',anchor=first['anchor'],window=[first['start_frame'],first['end_frame']],focus_count=len(selected),lab_only=lab_review)
        report['applied'].append(s['id'])
    # Same post-voice pass also consumes existing observed geometry on other
    # modalities. Optional: no new acquisition or provider call. A moving
    # target without explicit stable-screen review never gets a fixed arrow.
    if not lab_review:
        for s in candidate['shots']:
            if s.get('documentary_explanatory_focus') or s.get('documentary_motion_supplement') or s.get('documentary_observed_focus'):continue
            nid=s['id'];r=routes.get(nid,{});n=needs.get(nid,{});old=original.get(nid,{})
            review=(plan.get('motion_observed_reviews') or {}).get(nid)
            if not isinstance(review,dict):continue
            row={'id':nid,'status':'KEEP_EXISTING','reason':'NO_SAFE_OBSERVED_MARK'};report['rows'].append(row)
            kind=s.get('type');route={'photo':'TAIWAN_MEDIA','video':'TAIWAN_MEDIA','atlas_map':'NATIVE_ATLAS','animation_clip':'CLEAN_ANIMATION'}.get(kind)
            asset=s.get('asset','');h=review.get('sha256')
            if not route or r.get('route')!=route or r.get('type')!=kind or old.get('type')!=kind or (old.get('start'),old.get('end'))!=(s['start'],s['end']) or review.get('need_id')!=nid or not n.get('fatos') or review.get('fact_ids')!=n['fatos']:continue
            if not isinstance(h,str) or not re.fullmatch('[a-f0-9]{64}',h) or not re.fullmatch(r'(?:film_editorial|animation_e213)/[a-f0-9]{64}\.(?:jpg|mp4)',asset) or Path(asset).stem!=h:continue
            source=(plan.get('media') or {}).get(old.get('asset'),{})
            if route=='TAIWAN_MEDIA' and source.get('expected_sha256')!=h or route!='TAIWAN_MEDIA' and r.get('sha256')!=h:continue
            path=(root/asset).resolve()
            if not path.is_relative_to(root) or not path.is_file() or digest(path)!=h:continue
            # E444 preserves E414 instead of falling back to an older static
            # integral camera. Exact reviewed source and measured phrase only.
            from .sinalizacao_e444 import source_receipt
            if route=='TAIWAN_MEDIA' and props.get('documentary_hide_closed_captions') is True:
                anchor=measured_label_anchor(s,review,words,props.get('documentary_captions') or [])
                shape=review.get('signal_e444')
                quantitative_ok=True
                if isinstance(shape,dict) and shape.get('kind')=='measurement':
                    # Reuse the separately authenticated quantity proposal;
                    # a number read from a label alone is not a measurement.
                    qid=shape.get('quantity_review_id')
                    quantitative_ok=bool(qid and any(
                        q.get('need_id')==nid and q.get('fact_id') in n['fatos']
                        and (q.get('receipt') or {}).get('review_id')==qid
                        and (q.get('receipt') or {}).get('verified_claim')==q.get('claim')
                        and q.get('claim') and (q.get('receipt') or {}).get('publish') is False
                        for q in (plan.get('motion_supplement_claims') or [])))
                receipt=source_receipt(s,review,anchor) if anchor and quantitative_ok else None
                if receipt:
                    s['documentary_signals_e444']=receipt
                    r['signals_e444']=copy.deepcopy(receipt)
                    row.update(status='PRIVATE_SIGNALS_E444',reason='SOURCE_AND_CAMERA_TRACK_BOUND',anchor=anchor)
                    report['applied'].append(nid)
                    continue
            mark=observed_mark(s,review,words,props.get('documentary_captions') or [],h)
            if not mark:continue
            # E414 camera and a recovery master have their own pixel geometry.
            # Do not apply an old static overlay to a generated or moving canvas.
            if s.get('documentary_recovery_preview'):continue
            s['documentary_observed_focus']=mark;r['observed_focus']=copy.deepcopy(mark)
            row.update(status='PRIVATE_OBSERVED_FOCUS',reason='REVIEWED_SOURCE_AND_MEASURED_LABEL',anchor=mark['anchor'])
            report['applied'].append(nid)
    return candidate,manifest,report
