"""E388.9: post-voice private alternative, never replace the canonical film.
Only a bounded reviewed quantity, actual local artifact, measured phrase and
unprotected contextual scene can enter this route. No source discovery/TTS."""
from __future__ import annotations
import copy,hashlib,math,re,unicodedata
from pathlib import Path
from .motion_direcao_e3884 import fila_plano,relacoes_plano

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def token(s):
    return unicodedata.normalize('NFC',str(s)).upper().strip('.,;:!?…')

def realnum(v):return type(v) in (float,int) and math.isfinite(v)

def verified_asset(root,asset):
    if not isinstance(asset,str) or not re.fullmatch(r'(?:film_editorial/[a-f0-9]{64}\.(?:jpg|mp4)|e202/[a-f0-9]{64}\.wav)',asset):return None
    p=(root/asset).resolve()
    if not p.is_relative_to(root) or not p.is_file() or digest(p)!=p.stem:return None
    return p

def measured_anchor(shot,review,words,caps):
    phrase=review.get('anchor_phrase')
    idx=review.get('anchor_word_index',0)
    if not isinstance(phrase,list) or not 2<=len(phrase)<=12 or any(not isinstance(t,str) or not token(t) for t in phrase) or type(idx) is not int or not 0<=idx<len(phrase):return None,'MISSING_REVIEWED_PHRASE'
    norm=[token(w.get('w')) for w in words]
    wanted=[token(w) for w in phrase]
    matches=[]
    for i in range(len(norm)-len(wanted)+1):
        if norm[i:i+len(wanted)]!=wanted:continue
        ws=words[i:i+len(wanted)]
        if any(not realnum(w.get('s')) or not realnum(w.get('e')) or w['e']<=w['s'] for w in ws):continue
        if any(v['s']<u['e']-.034 for u,v in zip(ws,ws[1:])):continue
        a=ws[idx]['s']
        if ws[0]['s']>=shot['start']-.034 and ws[-1]['e']<=shot['end']+.034:matches.append((a,ws[idx]['w']))
    if len(matches)!=1:return None,'MISSING_OR_AMBIGUOUS_MEASURED_PHRASE'
    a,w=matches[0];at=a-shot['start']
    if at<.35 or shot['end']-a<1.4:return None,'INSUFFICIENT_CONTEXT_OR_READING_TIME'
    hits=[x['w'] for g in caps if g['start']<=a+.034 and g['end']>a for x in g['words']
          if token(x['w'])==token(w) and (('s' not in x and 'e' not in x) or
              (realnum(x.get('s')) and realnum(x.get('e')) and x['s']<x['e'] and abs(x['s']-a)<=.034))]
    if len(hits)!=1:return None,'CAPTION_BINDING'
    return {'schema':'coringa.motion.anchor.private.v1','publish':False,'at':at,'word':hits[0]},'MEASURED_PHRASE'

def visual_review_for(case,plan,need_id,fact_id,quantity,shot):
    explicit=(case.get('motion_attached_reviews') or {}).get(need_id,quantity.get('visual_attachment_review'))
    if explicit is not None:return explicit
    observed=(plan.get('motion_observed_reviews') or {}).get(need_id)
    if not isinstance(observed,dict) or observed.get('need_id')!=need_id or fact_id not in observed.get('fact_ids',[]):return None
    if shot.get('type')=='video' and (observed.get('source_in')!=shot.get('source_in_seconds',0) or not realnum(observed.get('reviewed_span')) or observed['reviewed_span']<shot['end']-shot['start']):return None
    return observed

def preparar_alternativa(case,plan,props,words,sync,public_root):
    report={'schema':'coringa.motion.postvoice.private.v1','publish':False,'canonical_unchanged':True,'render_authorized':False,'rows':[]}
    if case.get('motion_private_alternatives') is False or not plan.get('motion_claims'):return None,report
    root=Path(public_root).resolve()
    if plan.get('publicar') is not False or any(props.get(k) is not True for k in ('preview','private_review_only','documentary_media_preview')) or props.get('documentary_caption_origin')!='PALAVRAS_MEDIDAS' or sync.get('ok') is not True or not verified_asset(root,props.get('scene_narration_asset')):
        report['reason']='PRIVATE_AUDIO_OR_SYNC_REQUIRED';return None,report
    original={s['id']:s for s in props['shots']}
    declared={s['id']:s for s in plan['shots']}
    facts={f['id']:f for f in case.get('fatos',[]) if isinstance(f,dict) and 'id' in f}
    needs={n['id']:n for n in plan.get('necessidades_direcao',[])}
    packets={(p['need_id'],p['fact_id']):p for p in plan['motion_claims']}
    caps=props.get('documentary_captions') or []
    if not caps or not words:return None,{**report,'reason':'MEASURED_WORDS_REQUIRED'}
    decisions=fila_plano(plan);replacements={};rows={}
    for d in decisions:
        nid,fid=d['need_id'],d['fact_id']
        row={'need_id':nid,'fact_id':fid,'status':'KEEP_EXISTING','reason':d['reason'],'publish':False};report['rows'].append(row)
        if d['status']!='CHART_CANDIDATE':continue
        s=original.get(nid,{});before=declared.get(nid,{});n=needs.get(nid,{})
        # Reject any existing special factual lane, observed detail, crop or
        # indispensable evidence. This route is deliberately contextual only.
        # Styling flags from the canonical Taiwan handoff are not factual ROIs.
        # Do not whitelist observed geometry or unknown future documentary flags.
        styling={'documentary_composition_v2','documentary_taiwan_typography_trial','documentary_clean_credit','documentary_overlay_trial'}
        canonical_style=s.get('documentary_taiwan_typography_trial') is True
        if (canonical_style and not s.get('documentary_clean_credit')) or n.get('exigir_evidencia_direta') is not False or s.get('evidence')!='representative' or before.get('evidence')!='representative' or s.get('type') not in ('photo','video') or any(k in s for k in ('video_framing','photo_roi_candidate','photo_crop_preview','framing_positions','progressao_visual','motion_graphic')) or any(k.startswith('documentary_') and k not in styling for k in s):
            row['reason']='PROTECT_EXISTING_EVIDENCE_OR_LAYOUT';continue
        if not all(realnum(s.get(k)) and s.get(k)==before.get(k) for k in ('start','end')) or s['end']-s['start']<3.5:
            row['reason']='SCENE_TIMING';continue
        r=facts.get(fid,{}).get('quantitative_review') or {}
        p=packets[(nid,fid)];claim=d['claim']
        # The source review is bound to the original reviewed local artifact;
        # only the same hash is accepted here. No arbitrary URL acquisition.
        context=verified_asset(root,s.get('asset'))
        if not context or context.stem!=p['receipt']['source_sha256'] or context.stem!=r.get('source_sha256') or r.get('source_url')!=claim['source']['url'] or r.get('review_id')!=p['receipt'].get('review_id'):
            row['reason']='REVIEWED_SOURCE_ARTIFACT_UNAVAILABLE';continue
        if (s['type']=='photo' and context.suffix!='.jpg') or (s['type']=='video' and context.suffix!='.mp4'):
            row['reason']='UNSUPPORTED_CONTEXT_CONTAINER';continue
        source_in=s.get('source_in_seconds',0)
        credit=s.get('source_display') or s.get('source')
        if not realnum(source_in) or source_in<0 or not isinstance(credit,str) or not 0<len(credit)<=200:
            row['reason']='CONTEXT_CONTRACT';continue
        dims=s.get('source_dimensions')
        visual_review=visual_review_for(case,plan,nid,fid,r,s)
        if props.get('documentary_contract_version')=='coringa.aderencia.e405.v1' and (not isinstance(dims,(list,tuple)) or len(dims)!=2 or not all(realnum(x) and x>0 for x in dims) or (dims[0]<dims[1] and visual_review is None)):
            row['reason']='PRESERVE_PORTRAIT_OR_UNKNOWN_CONTEXT';continue
        a,reason=measured_anchor(s,r,words,caps)
        if not a:row['reason']=reason;continue
        chart={'id':nid,'start':s['start'],'end':s['end'],'type':'photo','graphic_original':True,'evidence':'explainer','source':claim['source']['url'],'subject':claim['scope'],'lead':claim['title'],'headline':claim['title'],'documentary_chart_trial':copy.deepcopy(claim),'documentary_chart_anchor':a,'documentary_chart_context':{'schema':'coringa.motion.context.private.v1','publish':False,'asset':s['asset'],'sha256':context.stem,'kind':s['type'],'sourceIn':source_in,'credit':credit}}
        if dims is not None:chart['documentary_chart_context']['dimensions']=list(dims)
        replacements[nid]=chart;rows[nid]=row
        row.update(status='PRIVATE_ALTERNATIVE',reason='MEASURED_PHRASE_AND_REVIEWED_ARTIFACT',anchor=a,source_sha256=context.stem,source_url=claim['source']['url'])
    # An intended pair is atomic: never show half a shared-scale relationship.
    for pair in relacoes_plano(plan,decisions):
        if pair.get('status')!='RELATION_CANDIDATE':continue
        ids=[pair['total_need'],pair['part_need']]
        if all(i in replacements for i in ids):
            for i,rel in zip(ids,pair['relations']):replacements[i]['documentary_chart_relation']=copy.deepcopy(rel)
        else:
            for i in ids:
                if i in replacements:
                    del replacements[i];rows[i].update(status='KEEP_EXISTING',reason='INCOMPLETE_RELATION_PAIR')
    from .aderencia_motor_e405 import VERSION,contextual_fact_rect,attached_quantity_layout,select_attached_quantity_layout
    if props.get('documentary_contract_version')==VERSION:
        for nid,chart in replacements.items():
            context=chart['documentary_chart_context']
            fid=rows[nid]['fact_id']
            review=visual_review_for(case,plan,nid,fid,facts[fid].get('quantitative_review') or {},original[nid])
            attached=select_attached_quantity_layout(context.get('dimensions'),review,context['sha256'],chart['documentary_chart_trial'],chart.get('documentary_chart_relation'))
            if attached:
                context['presentation']=attached;rows[nid]['presentation']=copy.deepcopy(attached)
                continue
            if review is not None:
                rows[nid].update(status='KEEP_EXISTING',reason='ATTACHED_REVIEW_INVALID')
                continue
            rect=contextual_fact_rect(context.get('dimensions'),chart['documentary_chart_trial'],chart.get('documentary_chart_relation'))
            if rect is not None:
                context['presentation']={'mode':'ADJACENT','rect':rect}
                rows[nid]['presentation']=copy.deepcopy(context['presentation'])
    # Do not leave half of a paired chart if a later geometry guard rejects one.
    for pair in relacoes_plano(plan,decisions):
        if pair.get('status')=='RELATION_CANDIDATE':
            ids=[pair['total_need'],pair['part_need']]
            if not all(i in replacements and rows[i]['status']=='PRIVATE_ALTERNATIVE' for i in ids):
                for i in ids:
                    if i in replacements:rows[i].update(status='KEEP_EXISTING',reason='INCOMPLETE_RELATION_PAIR')
    replacements={nid:c for nid,c in replacements.items() if rows[nid]['status']=='PRIVATE_ALTERNATIVE'}
    if not replacements:return None,report
    alternative=copy.deepcopy(props)
    alternative['shots']=[replacements.get(s['id'],copy.deepcopy(s)) for s in props['shots']]
    report['alternative_scenes']=list(replacements)
    report['source_bytes_reverified']=True
    report['semantic_review_reperformed']=False
    # Render remains a separate workflow/proof. No automatic replacement of
    # canonical props or approval of rights/publication.
    return alternative,report

def identidade_alternativa(props,alternative,identity,report):
    """Bind an optional motion candidate to a separate attribution manifest.
    No render authorization or alteration of the canonical film/manifest.
    """
    from .aderencia_motor_e405 import VERSION
    if props.get('documentary_contract_version')!=VERSION or props.get('preview') is not True or props.get('private_review_only') is not True or report.get('publish') is not False or report.get('render_authorized') is not False:
        raise ValueError('E405-MOTION-PRIVATE')
    if {k:v for k,v in props.items() if k!='shots'}!={k:v for k,v in alternative.items() if k!='shots'}:
        raise ValueError('E405-MOTION-FILM-DIVERGENCE')
    before=props['shots'];after=alternative['shots'];routes=identity['routes']
    ids=[s['id'] for s in before]
    if identity.get('publish') is not False or len(set(ids))!=len(ids) or [s['id'] for s in after]!=ids or len(routes)!=len(ids) or {r['id'] for r in routes}!=set(ids):
        raise ValueError('E405-MOTION-SCENE-BINDING')
    byid={r['id']:r for r in routes}
    selected=report.get('alternative_scenes') or []
    if not selected or len(set(selected))!=len(selected) or set(selected)!={a['id'] for b,a in zip(before,after) if b!=a}:
        raise ValueError('E405-MOTION-CHANGE-BINDING')
    receipts={r['need_id']:r for r in report.get('rows',[]) if r.get('status')=='PRIVATE_ALTERNATIVE'}
    if set(receipts)!=set(selected):raise ValueError('E405-MOTION-RECEIPT-BINDING')
    result=[]
    for b,a in zip(before,after):
        sid=b['id'];row=copy.deepcopy(byid[sid])
        if row.get('type')!=b['type']:raise ValueError('E405-MOTION-TYPE')
        if sid in selected:
            c=a.get('documentary_chart_context') or {};claim=a.get('documentary_chart_trial') or {};anchor=a.get('documentary_chart_anchor');receipt=receipts[sid]
            h=c.get('sha256');src=claim.get('source') or {}
            if (row.get('route')!='TAIWAN_MEDIA' or row.get('placement')!='POST_DESCRIPTION' or not row.get('credit') or not row.get('page') or
                b.get('evidence')!='representative' or b.get('type') not in ('photo','video') or
                (a.get('start'),a.get('end'))!=(b['start'],b['end']) or a.get('type')!='photo' or a.get('graphic_original') is not True or a.get('evidence')!='explainer' or a.get('asset') or
                not isinstance(h,str) or not re.fullmatch('[a-f0-9]{64}',h) or c.get('asset')!=b.get('asset') or c.get('kind')!=b.get('type') or c.get('dimensions')!=b.get('source_dimensions') or
                c.get('asset')!='film_editorial/'+h+('.jpg' if b['type']=='photo' else '.mp4') or
                h!=receipt.get('source_sha256') or src.get('url')!=receipt.get('source_url') or not src.get('url') or anchor!=receipt.get('anchor') or not anchor or claim.get('publish') is not False or c.get('publish') is not False):
                raise ValueError('E405-MOTION-SOURCE-OR-TIMING '+sid)
            if c.get('presentation')!=receipt.get('presentation'):raise ValueError('E405-MOTION-PRESENTATION-BINDING '+sid)
            row.update(type='photo',route='NATIVE_CHART_ALTERNATIVE',placement='CHART_SOURCE_AND_DESCRIPTION_REVIEW_PENDING',
                       chart_claim=copy.deepcopy(claim),chart_anchor=copy.deepcopy(anchor),chart_context=copy.deepcopy(c),
                       chart_relation=copy.deepcopy(a.get('documentary_chart_relation')),context_sha256=h,
                       quantitative_source=src['url'],visual_review='PENDING')
        result.append(row)
    return {'publish':False,'status':'PREPARED_NOT_VISUALLY_APPROVED','routes':result,
            'visual_review':'PENDING','platform_safe_approval':False,'render_authorized':False,'canonical_unchanged':True}


def contexto_de_revelacao(shot,media):
    """Preserve a reviewed informational milestone during staging.
    A staged context is NOT a render authorization or a motion proof.
    The original static detail stays protected in its original storyboard.
    Only an independently reviewed, measured alternative can be rendered.
    """
    from .progressao_estatica_e322 import validar
    reveal=validar(shot,media,media.get('expected_sha256'),private=True)
    if not reveal:raise ValueError('E405-MOTION-MARCO-REVISAO')
    context=copy.deepcopy(shot)
    original=context.pop('static_fact_reveal')
    # The factual cue is not the renderer-specific detail zoom. Preserve it
    # for the ordinary duration/progression fiscal; never invent a new cue.
    return context,original

def confirmar_marco_alternativo(context,original,alternative,report):
    """Require the actual separately generated motion alternative at the cue.
    No render if the reviewed fact was not selected or if timing drifted.
    """
    sid=context['id']
    hits=[s for s in alternative.get('shots',[]) if s.get('id')==sid]
    if len(hits)!=1 or report.get('alternative_scenes') is None or sid not in report['alternative_scenes']:
        raise ValueError('E405-MOTION-MARCO-AUSENTE')
    chart=hits[0];anchor=(chart.get('documentary_chart_anchor') or {}).get('at')
    source=chart.get('documentary_chart_context') or {}
    if (chart.get('graphic_original') is not True or not chart.get('documentary_chart_trial') or
        source.get('sha256')!=original.get('sha256') or
        (chart.get('start'),chart.get('end'))!=(context['start'],context['end']) or
        not realnum(anchor) or abs(anchor-original['at'])>.15+1e-6 or
        not any(c.get('at')==original['at'] and c.get('label')==original['label'] for c in context.get('cues',[]))):
        raise ValueError('E405-MOTION-MARCO-DIVERGENTE')
    return {'publish':False,'scene':sid,'reviewed_at':original['at'],'measured_at':anchor,'source_sha256':source['sha256'],'status':'BOUND_NOT_RENDERED'}


def selecionar_ancorados_aprovados(props,alternative,identity,report):
    """Use only the owner-approved composition policy in private integral QA.
    Historical adjacent/separate proposals stay optional; source film is retained.
    """
    selected=[s['id'] for s in alternative.get('shots',[]) if (s.get('documentary_chart_context',{}).get('presentation') or {}).get('composition')=='BALANCED_PRIVATE_CANDIDATE']
    if not selected:return None,None
    ids=set(selected);candidate=copy.deepcopy(props)
    byid={s['id']:s for s in alternative['shots']}
    candidate['shots']=[copy.deepcopy(byid[s['id']]) if s['id'] in ids else s for s in candidate['shots']]
    receipt=copy.deepcopy(report);receipt['alternative_scenes']=selected
    receipt['rows']=[r for r in receipt['rows'] if r.get('status')!='PRIVATE_ALTERNATIVE' or r['need_id'] in ids]
    manifest=identidade_alternativa(props,candidate,identity,receipt)
    return candidate,manifest


def preparar_suplementos(case,plan,props,identity,words,sync,public_root):
    """Add an optional overlay to the SAME scene, never retype or replace
    a direct observation, native map or registered animation.
    """
    from .aderencia_motor_e405 import VERSION,supplement_geometry,supplement_window
    report={'publish':False,'render_authorized':False,'rows':[],'applied_private_scenes':[]}
    packets=plan.get('motion_supplement_claims') or []
    if not packets or case.get('motion_private_alternatives') is False:return props,identity,report
    root=Path(public_root).resolve()
    if plan.get('publicar') is not False or props.get('documentary_contract_version')!=VERSION or any(props.get(k) is not True for k in ('preview','private_review_only','documentary_media_preview')) or props.get('documentary_caption_origin')!='PALAVRAS_MEDIDAS' or sync.get('ok') is not True or identity.get('publish') is not False or not verified_asset(root,props.get('scene_narration_asset')):return props,identity,report
    candidate=copy.deepcopy(props);manifest=copy.deepcopy(identity)
    shots={x['id']:x for x in candidate['shots']};routes={x['id']:x for x in manifest['routes']}
    needs={x['id']:x for x in plan.get('necessidades_direcao',[])};facts={f['id']:f for f in case.get('fatos',[]) if isinstance(f,dict) and 'id' in f}
    declared={x['id']:x for x in plan['shots']}
    from collections import Counter
    count=Counter(p.get('need_id') for p in packets)
    from .motion_intake_e3888 import claim_from_fact
    for packet in packets:
        nid=packet.get('need_id');fid=packet.get('fact_id');s=shots.get(nid,{});r=routes.get(nid,{});before=declared.get(nid,{})
        row={'id':nid,'fact_id':fid,'status':'KEEP_EXISTING','publish':False};report['rows'].append(row)
        claim=packet.get('claim') or {};receipt=packet.get('receipt') or {};q=facts.get(fid,{}).get('quantitative_review') or {}
        if count[nid]!=1 or fid not in needs.get(nid,{}).get('fatos',[]) or claim_from_fact(facts.get(fid,{}))[0]!=claim or receipt.get('verified_claim')!=claim or receipt.get('fact_id')!=fid or receipt.get('publish') is not False or receipt.get('review_id')!=q.get('review_id') or s.get('type')!=before.get('type') or (s.get('start'),s.get('end'))!=(before.get('start'),before.get('end')) or s.get('documentary_motion_supplement') or s.get('documentary_chart_trial') or r.get('route') not in ('TAIWAN_MEDIA','NATIVE_ATLAS','CLEAN_ANIMATION') or r.get('type')!=s.get('type'):
            row['reason']='UNBOUND_OR_AMBIGUOUS_SUPPLEMENT';continue
        h=q.get('source_sha256');asset=s.get('asset') or ''
        if not isinstance(h,str) or not re.fullmatch('[a-f0-9]{64}',h) or receipt.get('source_sha256')!=h or not re.fullmatch(r'(?:film_editorial|animation_e213)/[a-f0-9]{64}\.(?:jpg|mp4)',asset) or Path(asset).stem!=h or (s['type']!='photo' and not asset.endswith('.mp4')) or (s['type']=='photo' and not asset.endswith('.jpg')):
            row['reason']='SOURCE_NOT_BOUND';continue
        path=(root/asset).resolve()
        if not path.is_relative_to(root) or not path.is_file() or digest(path)!=h:
            row['reason']='SOURCE_BYTES_NOT_VERIFIED';continue
        review=visual_review_for(case,plan,nid,fid,q,s)
        if not isinstance(review,dict):
            row['reason']='REVIEWED_WINDOW_REQUIRED';continue
        geometry=supplement_geometry(s,review,h,claim)
        anchor,reason=measured_anchor(s,q,words,props.get('documentary_captions') or [])
        if not geometry or not anchor:
            row['reason']='NO_SAFE_SUPPLEMENT_GEOMETRY' if not geometry else reason;continue
        window=supplement_window(s,review,anchor,geometry)
        if not window:
            row['reason']='REVIEWED_WINDOW_REQUIRED';continue
        v={'schema':'coringa.motion.supplement.private.v1','publish':False,'asset':asset,'kind':s['type'],'sha256':h,'claim':copy.deepcopy(claim),'anchor':anchor,'review':copy.deepcopy(review),'geometry':geometry,'window':window}
        s['documentary_motion_supplement']=v;r['motion_supplement']=copy.deepcopy(v)
        row.update(status='PRIVATE_SUPPLEMENT',reason='ORIGINAL_ROUTE_PRESERVED');report['applied_private_scenes'].append(nid)
    return candidate,manifest,report
