"""Source-bound typed temporal geography, via the existing private E213/E314 clip lane.

The entire package is reverified on each handoff, including original source
assets, normalized time series, decoded output and independent review files.
Neither a successfully rendered diagnostic nor an arbitrary renderer tag grants
coverage. No synthetic coordinates, paths or dynamics are created here.
"""
from __future__ import annotations
import hashlib,json,re,math,os
from pathlib import Path
from urllib.parse import urlsplit

KIND='geo_temporal_e448'
PREFIX='geo_temporal_e448_'
ORIGIN='VERIFICACAO_GEO_TEMPORAL_E448'
SCHEMA='coringa.geo.temporal.e448.v1'
REVIEW_SCHEMA='coringa.geo.temporal.review.e448.v1'
KINDS={'OBSERVED_FIELD','MODEL_FIELD','OBSERVED_SAMPLES','OBSERVED_TRACK'}
FIELD_KINDS={'OBSERVED_FIELD','MODEL_FIELD'}
REVIEW_RULES={'factual_scope','temporal_fidelity','geographic_identity','source_rights','legend_and_units','artistic_quality'}
HEX=re.compile(r'^[a-f0-9]{64}$')
GAP='Representação temporal documentada do fenômeno; não é filmagem literal do evento.'
CLEAN='E402_REFERENCE_NATIVE_PRIVATE'

def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def _https(url):
    if not isinstance(url,str):return False
    u=urlsplit(url)
    return u.scheme=='https' and bool(u.hostname) and not u.username and not u.password and u.port in (None,443)

def _path(root,rel):
    if not isinstance(rel,str):raise ValueError('E448-PACKAGE-PATH')
    root=Path(root)
    if root.is_symlink():raise ValueError('E448-PACKAGE-PATH')
    p=Path(rel)
    if p.is_absolute() or '..' in p.parts or not p.parts:raise ValueError('E448-PACKAGE-PATH')
    target=root/p
    if not target.is_file() or not target.resolve().is_relative_to(root.resolve()) or any((root/Path(*p.parts[:i])).is_symlink() for i in range(1,len(p.parts)+1)):
        raise ValueError('E448-PACKAGE-PATH')
    return target

def _checked(root,record):
    if not isinstance(record,dict) or not isinstance(record.get('sha256'),str) or not HEX.fullmatch(record['sha256']):
        raise ValueError('E448-PACKAGE-HASH')
    p=_path(root,record.get('path'))
    if sha(p)!=record['sha256']:raise ValueError('E448-PACKAGE-HASH')
    return p

def fact_binding(n,case):
    out=[];facts=n.get('fatos')
    rows=case.get('fatos') or []
    if not isinstance(facts,list) or not facts or len(set(facts))!=len(facts):raise ValueError('E448-FACT-IDS')
    for fid in facts:
        f=[x for x in rows if isinstance(x,dict) and x.get('id')==fid]
        if len(f)!=1:raise ValueError('E448-FACT-IDS')
        text=f[0].get('descricao') or f[0].get('texto') or f[0].get('text')
        url=f[0].get('fonte') or f[0].get('source')
        if not isinstance(text,str) or not text.strip() or not _https(url):raise ValueError('E448-FACT-SOURCE')
        out.append({'id':fid,'text':text,'source':url})
    return out

def obligation(n,case):
    from .direcao_visual_e422 import propagation_requirement
    requested=n.get('geo_temporal_kind') or (n.get('solicitacao_atlas') or {}).get('tipo_temporal')
    if requested is not None and requested not in KINDS:raise ValueError('E448-NEED-KIND')
    return {'case_id':case['id'],'need_id':n['id'],'action':n['mostrar'],'facts':fact_binding(n,case),
            'propagation':propagation_requirement(n,case),'requested_kind':requested,'subject':n.get('sujeito') or n['mostrar']}

def _scope(scope,kind):
    if not isinstance(scope,dict) or not scope.get('case_id') or not scope.get('need_id') or not scope.get('action') or not scope.get('facts'):
        raise ValueError('E448-OBLIGATION')
    if scope.get('propagation') is True:
        if kind not in FIELD_KINDS:raise ValueError('E448-PROPAGATION-REQUIRES-FIELD')
    elif scope.get('propagation') is not False or scope.get('requested_kind') is None:
        # Do not replace a simple geographic locator with a dynamic clip by
        # default. A non-propagation need must deliberately request its type.
        raise ValueError('E448-NO-TEMPORAL-OBLIGATION')
    if scope.get('requested_kind') is not None and scope['requested_kind']!=kind:raise ValueError('E448-NEED-KIND')
    if any(not isinstance(f,dict) or not f.get('id') or not f.get('text') or not _https(f.get('source')) for f in scope['facts']):
        raise ValueError('E448-FACT-SOURCE')

def verify_envelope(envelope,scope):
    """No provider or network. Rehash all bytes and rerun renderer verifier."""
    if not isinstance(envelope,dict) or envelope.get('kind')!=KIND or envelope.get('publish') is not False:
        raise ValueError('E448-ENVELOPE')
    p=envelope.get('proof')
    if not isinstance(p,str) or not Path(p).parts or Path(p).parts[0]!='stage_documental':
        raise ValueError('E448-PACKAGE-PATH')
    # This is the existing E314 staging root, not unrestricted disk access.
    proof_path=_checked(Path('stage_documental'),{'path':str(Path(*Path(p).parts[1:])),'sha256':envelope.get('proof_sha256')})
    root=proof_path.parent
    q=json.loads(proof_path.read_text(encoding='utf8'))
    kind=q.get('kind')
    if q.get('schema')!=SCHEMA or q.get('publish') is not False or q.get('coverage_credit') is not False or q.get('human_approval')!='PENDING' or q.get('semantic_approval') is not False or kind not in KINDS:
        raise ValueError('E448-PROOF')
    _scope(scope,kind)
    source=q.get('source') or {}; timeline=q.get('timeline') or {}; render=q.get('render') or {};output=q.get('output') or {}
    for record in (source,timeline,render,output):_checked(root,record)
    if (not _https(source.get('url')) or not _https(source.get('license_url'))
            or not isinstance(source.get('license'),str) or not source['license'].strip() or not isinstance(source.get('credit'),str) or not source['credit'].strip()):
        raise ValueError('E448-LICENSE')
    if not q.get('review'):raise ValueError('E448-INDEPENDENT-REVIEW-REQUIRED')
    review_path=_checked(root,q.get('review'))
    v=json.loads(review_path.read_text(encoding='utf8'))
    must={'schema':REVIEW_SCHEMA,'publish':False,'decision':'PASS','case_id':scope['case_id'],'need_id':scope['need_id'],'action':scope['action'],
          'facts':scope['facts'],'kind':kind,'dataset_sha256':source['sha256'],'timeline_sha256':timeline['sha256'],'render_sha256':render['sha256'],'output_sha256':output['sha256']}
    if (any(v.get(k)!=x for k,x in must.items()) or v.get('origin') not in ('CURADORIA_HUMANA','INSPECAO_ASSISTIDA_PRIVADA')
            or not isinstance(v.get('interpretation_scope'),str) or len(v['interpretation_scope'].strip())<20
            or not isinstance(v.get('limitations'),list) or not v['limitations'] or any(not isinstance(a,str) or not a.strip() for a in v['limitations'])
            or not isinstance(v.get('observation'),str) or len(v['observation'].strip())<40
            or set(v.get('rules') or {})!=REVIEW_RULES or any(x!='PASS' for x in v['rules'].values())):
        raise ValueError('E448-INDEPENDENT-REVIEW')
    if v['origin']=='INSPECAO_ASSISTIDA_PRIVADA':
        from scripts.geo_temporal_review_e448 import verify_signature
        if verify_signature(v) is False:raise ValueError('E448-INDEPENDENT-REVIEW-SIGNATURE')
    if (type(output.get('frames')) is not int or not 120<=output['frames']<=900
            or output.get('fps')!=30 or output.get('dimensions')!=[1080,1920]):
        raise ValueError('E448-OUTPUT-FORMAT')
    # Package verifier is the data/render authority. It checks raw-asset
    # hashes, normalized temporal records, exact render receipts and decoded
    # frame correspondence; its supported kind list is deliberately narrower
    # than the typed contract above until actual adapters exist.
    from scripts.geo_temporal_e448 import verify_package
    verified=verify_package(root,q)
    if verified is not True:raise ValueError('E448-RENDER-VERIFICATION')
    dst=_path(root,output['path']);digest=output['sha256']
    from .art_rejection_e446 import is_rejected
    if is_rejected(digest):raise ValueError('E448-ART-REJECTED')
    return {'q':q,'review':v,'output':str(dst),'renderer':PREFIX+digest[:24],'sha256':digest,
            'frames':output['frames'],'proof_sha256':envelope['proof_sha256'],'review_sha256':q['review']['sha256']}

def _entry(v,scope):
    q=v['q'];source=q['source']
    return {'status':'CANDIDATO','reference_sha256':v['sha256'],'reference_run':0,'frames':v['frames'],'fps':30,
            'dimensions':[1080,1920],'clean_layout':CLEAN,'source':source['url'],'credit':source['credit'],
            'allowed_actions':[scope['action']],'routing_actions':[scope['action']],
            'external_origin':{'page':source['url'],'license':source['license'],'license_url':source['license_url'],
                               'rights_status':'PENDING_INDIVIDUAL_AUDIT','source_sha256':source['sha256']},
            'geo_temporal_review':{'proof_sha256':v['proof_sha256'],'review_sha256':v['review_sha256'],'kind':q['kind']}}

def register(v,scope,*,persist=False):
    from . import politica_animacao as PA
    key=v['renderer'];entry=_entry(v,scope)
    if PA.quarantined(key,v['sha256']):raise ValueError('E448-QUARANTINE')
    old=PA.POLICY['external_candidates'].get(key)
    if old is not None and old!=entry:raise ValueError('E448-RUNTIME-POLICY-CONFLICT')
    PA.POLICY['external_candidates'][key]=entry
    if persist:
        # Same run-local policy registration as E409. The renderer sees an
        # exact source hash, not a loose prefix exception or new TS bypass.
        pol=PA.ROOT/'motor4/remotion/src/formatos/animation-policy.json'
        base=json.loads(pol.read_text(encoding='utf8'))
        existing=base['external_candidates'].get(key)
        if existing is not None and existing!=entry:raise ValueError('E448-RUNTIME-POLICY-CONFLICT')
        if existing!=entry:
            base['external_candidates'][key]=entry
            t=pol.with_name(pol.name+'.e448.tmp');t.write_text(json.dumps(base,ensure_ascii=False,indent=2)+'\n',encoding='utf8');os.replace(t,pol)

def is_shot(s):
    return s.get('type')=='animation_clip' and str((s.get('animation_proof') or {}).get('renderer','')).startswith(PREFIX)

def _packet(v,envelope,scope):
    return {'publicar':False,'direitos_aprovados':False,'origem':ORIGIN,'necessidade_id':scope['need_id'],
            'fatos':[f['id'] for f in scope['facts']],'acao':scope['action'],'lacuna':GAP,'midia_adequada':False,
            'motivo_lacuna':'IMPOSSIVEL_FILMAR','revisao_id':v['review_sha256'],
            'justificativa':v['review']['observation'],'renderer':v['renderer'],'sha256':v['sha256'],
            'referencia':v['q']['source']['url'],'local_source':v['output'],
            'geo_temporal_envelope':envelope,'geo_temporal_scope':scope}

def admit(n,row,case,envelope):
    """Called ONLY by the canonical coverage bridge for a geographic need."""
    if n.get('necessidade')!='territorio' or row.get('estado')!='DELEGAR_ATLAS' or row.get('bloqueio_factual'):
        raise ValueError('E448-NEED-STATE')
    scope=obligation(n,case);v=verify_envelope(envelope,scope);register(v,scope)
    from . import ponte_animacao_editorial as B
    e=_entry(v,scope);proof=B.verificar(v['renderer'],Path(v['output']))
    proof.update(acao=scope['action'],lacuna=GAP,motivo_lacuna='IMPOSSIVEL_FILMAR',midia_adequada=False)
    shot={'id':n['id'],'type':'animation_clip','start':0.,'end':v['frames']/30,'asset':'animation_e213/'+v['sha256']+'.mp4',
          'animation_proof':proof,'animation_local_source':v['output'],'animation_review':_packet(v,envelope,scope),
          'evidence':'explainer','source':e['source'],'source_display':e['credit'],'headline':scope['action'],
          'subject':scope['subject'],'lead':'Visualização de dados geográficos','cues':[]}
    return shot

def verify_shot(s,*,persist=False):
    if not is_shot(s):raise ValueError('E448-SHOT')
    r=s.get('animation_review') or {};scope=r.get('geo_temporal_scope') or {};envelope=r.get('geo_temporal_envelope')
    v=verify_envelope(envelope,scope)
    if r!=_packet(v,envelope,scope):raise ValueError('E448-SHOT-REVIEW-BINDING')
    if (s.get('id')!=scope['need_id'] or s.get('asset')!='animation_e213/'+v['sha256']+'.mp4'
            or s.get('animation_local_source')!=v['output'] or s.get('literal_identity') or s.get('assetB') or s.get('source_in_seconds') is not None
            or any(s.get(k) for k in ('documentary_explanatory_focus','documentary_additional_foci','documentary_motion_supplement','documentary_observed_focus','documentary_signals_e444','documentary_recovery_preview'))
            or s.get('evidence')!='explainer' or s.get('source')!=v['q']['source']['url']
            or s.get('source_display')!=v['q']['source']['credit'] or s.get('headline')!=scope['action']):
        raise ValueError('E448-SHOT-BINDING')
    register(v,scope,persist=persist)
    from . import ponte_animacao_editorial as B
    actual=B.verificar(v['renderer'],Path(v['output']))
    expected={**actual,'acao':scope['action'],'lacuna':GAP,'motivo_lacuna':'IMPOSSIVEL_FILMAR','midia_adequada':False}
    if s.get('animation_proof')!=expected or not all(type(s.get(k)) in (int,float) and math.isfinite(s[k]) for k in ('start','end')) or abs(s['end']-s['start']-v['frames']/30)>1e-6:
        raise ValueError('E448-SHOT-PROOF')
    return actual

def needs_temporal(n,case):
    from .direcao_visual_e422 import propagation_requirement
    return bool(propagation_requirement(n,case) or n.get('geo_temporal_kind') or (n.get('solicitacao_atlas') or {}).get('tipo_temporal'))

def load_envelopes(root,case_id):
    """Canonical local index, no discovery by theme or provider flag."""
    p=Path(root)/'geo-temporal-e448.json'
    if not p.is_file():return {}
    if p.is_symlink():raise ValueError('E448-INDEX-PATH')
    d=json.loads(p.read_text(encoding='utf8'))
    if d.get('schema')!='coringa.geo.temporal.index.e448.v1' or d.get('publish') is not False or d.get('case_id')!=case_id or not isinstance(d.get('items'),dict):
        raise ValueError('E448-INDEX')
    if any(not i or not isinstance(q,dict) or q.get('kind')!=KIND for i,q in d['items'].items()):raise ValueError('E448-INDEX')
    return d['items']
