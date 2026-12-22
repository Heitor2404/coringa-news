"""Compile an explicitly reviewed temporal request already present in a case.

No topic recognition, coordinate estimation, date sampling or document fetching.
The factual archive is read-only. This compiles a *candidate*, not a review of
pixels, factual coverage, rights or commercial quality.
"""
from __future__ import annotations
import hashlib,json,os,tempfile
from pathlib import Path
from urllib.parse import urlsplit

FIELD='geo_temporal_e449'
SCHEMA='coringa.geo.temporal.handoff.e449.v1'
INDEX='coringa.geo.temporal.requests.e448.v1'
STATUS='geo-temporal-handoff-e449.json'
REQUESTS='geo-temporal-requests-e448.json'
ENVELOPES='geo-temporal-e448.json'

def raw(obj):
    return (json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n').encode()

def digest(obj):return hashlib.sha256(raw(obj)).hexdigest()

def read(path):
    if path.is_symlink():raise ValueError('E449_UNSAFE_PATH')
    return json.loads(path.read_text(encoding='utf8'))

def save(path,obj):
    data=raw(obj)
    if path.is_symlink():raise ValueError('E449_UNSAFE_PATH')
    if path.is_file() and path.read_bytes()==data:return False
    fd,tmp=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data)
        os.replace(tmp,path)
    finally:Path(tmp).unlink(missing_ok=True)
    return True

def unique(rows,key):
    if not isinstance(rows,list) or not all(isinstance(r,dict) and isinstance(r.get(key),str) and r[key] for r in rows):
        raise ValueError('E449_RECORDS')
    res={r[key]:r for r in rows}
    if len(res)!=len(rows):raise ValueError('E449_DUPLICATE_ID')
    return res

def document(root,docs,url):
    """The same independently ingested REDE original/text pair as E406."""
    u=urlsplit(url)
    if (u.scheme!='https' or not u.hostname or u.username or u.password or u.port not in (None,443)):
        raise ValueError('E449_SOURCE_URL')
    doc=docs.get(url) or {}
    if doc.get('origem')!='REDE' or doc.get('estado')!='OBTIDO' or doc.get('publicar') is not False:
        raise ValueError('E449_SOURCE_NOT_ACQUIRED')
    archive=(root/'documentos-factuais')
    if archive.is_symlink():raise ValueError('E449_UNSAFE_PATH')
    paths=[]
    for name,key in (('arquivo','sha256'),('texto','texto_sha256')):
        rel=Path(doc[name]);p=root/rel
        if (rel.is_absolute() or not rel.parts or rel.parts[0]!='documentos-factuais' or '..' in rel.parts or
            not p.resolve().is_relative_to(archive.resolve()) or any((root/Path(*rel.parts[:i])).is_symlink() for i in range(1,len(rel.parts)+1))):
            raise ValueError('E449_UNSAFE_PATH')
        if hashlib.sha256(p.read_bytes()).hexdigest()!=doc[key]:raise ValueError('E449_SOURCE_HASH')
        paths.append(p)
    return doc,paths[1].read_text(encoding='utf8')

def verified_facts(root,scope,verification,docs):
    """All exact claim IDs, original and extracted bytes, and passages."""
    from src.v4.contratos_editoriais_e405 import VERIFICADA
    rows=unique(verification.get('afirmacoes'),'id');support={}
    for fact in scope['facts']:
        f=rows.get(fact['id']) or {}
        if (f.get('texto')!=fact['text'] or f.get('fonte')!=fact['source'] or f.get('publicar') is not False or
            f.get('estado_verificacao')!=VERIFICADA or any(not c.get('resolvida') for c in f.get('contradicoes') or [])):
            raise ValueError('E449_FACT_NOT_VERIFIED')
        evid=f.get('evidencia_documental')
        if not isinstance(evid,list) or not evid:raise ValueError('E449_FACT_NO_DOCUMENT')
        support[fact['id']]=[]
        for ev in evid:
            doc,text=document(root,docs,ev['url'])
            excerpt=ev.get('trecho');context=ev.get('contexto') or excerpt
            if (ev.get('origem')!='REDE' or ev.get('documento')!=doc['texto'] or
                ev.get('sha256')!=doc['texto_sha256'] or ev.get('documento_original_sha256')!=doc['sha256'] or
                not isinstance(excerpt,str) or len(excerpt.strip())<12 or not isinstance(context,str) or
                excerpt not in context or context not in text):
                raise ValueError('E449_FACT_SOURCE_MISMATCH')
            support[fact['id']].append((ev['url'],context))
    return support

def compile_request(root,case,need,triage,row,meta,verification,docs):
    from src.v4.formatos import geo_temporal_intake_e448 as I
    from scripts import geo_temporal_catalog_e448 as C
    if triage.get('necessidade')!='territorio' or row.get('estado')!='DELEGAR_ATLAS' or row.get('bloqueio_factual'):raise ValueError('E449_NEED_BLOCKED')
    scope=I.obligation(need,case)
    if I.obligation(triage,case)!=scope:raise ValueError('E449_REVIEW_SCOPE_CHANGED')
    if (not isinstance(meta,dict) or meta.get('schema')!=SCHEMA or meta.get('publish') is not False or
        meta.get('scope')!=scope):raise ValueError('E449_PLANNING_SCOPE')
    q=meta.get('request')
    allowed={'schema','publish','coverage_credit','id','product','required_kind','title','times','bbox','duration_s','background','context_labels'}
    if not isinstance(q,dict) or set(q)-allowed:raise ValueError('E449_REQUEST_FIELDS')
    src=C.compile_request(q);I._scope(scope,src['kind'])
    if verification.get('publicar') is not False:raise ValueError('E449_FACT_PUBLICATION')
    support=verified_facts(root,scope,verification,docs)
    review=meta.get('review')
    if (not isinstance(review,dict) or review.get('origin')!='CURADORIA_DOCUMENTAL_E405' or
        review.get('publish') is not False or review.get('selection_sha256')!=digest({'scope':scope,'request':q}) or
        not isinstance(review.get('basis'),str) or len(review['basis'].strip())<40):
        raise ValueError('E449_SELECTION_REVIEW')
    anchors=review.get('anchors')
    if not isinstance(anchors,dict) or set(anchors)!={'product','area','time'}:raise ValueError('E449_SELECTION_ANCHORS')
    expected={'product':{'product':q['product'],'kind':q['required_kind']},'area':q['bbox'],'time':q['times']}
    for role,value in expected.items():
        a=anchors[role]
        if not isinstance(a,dict) or a.get('value')!=value:raise ValueError('E449_SELECTION_VALUE')
        url=a.get('source')
        doc,text=document(root,docs,url)
        passage=a.get('excerpt')
        if (a.get('original_sha256')!=doc['sha256'] or a.get('text_sha256')!=doc['texto_sha256'] or
            not isinstance(passage,str) or len(passage.strip())<12 or passage not in text):
            raise ValueError('E449_SELECTION_SOURCE')
        if role=='product':
            if url!=src['source_url']:raise ValueError('E449_PRODUCT_SOURCE')
        elif not any(url==u and passage in context for u,context in support.get(a.get('fact_id'),[])):
            raise ValueError('E449_AREA_TIME_NOT_FACT_BOUND')
    # The chosen viewport/instants are explicit reviewed editorial selection,
    # not claimed physical bounds or a continuous event. Post-render E448
    # review must still independently evaluate the actual data.
    return {**q,'background':q.get('background','NASA_BLUE_MARBLE'),'context_labels':q.get('context_labels',True),
            'handoff_e449':digest(meta)}

def prepare(root,report):
    """Preserve manual E448 requests; reconcile only owned derived rows.

    No field and no previously owned request -> no imports, writes or scan of
    factual documents. Invalid optional requests never reach download/render.
    """
    root=Path(root);case=report['case'];cid=case['id'];path=root/REQUESTS
    registered=case.get('necessidades',[])
    # Planner may attach reviewed output at report level without changing the
    # registered brief. The embedded case field is for pre-authorized specs.
    embedded={n['id']:n[FIELD] for n in registered if isinstance(n,dict) and FIELD in n}
    attached=report.get(FIELD,{})
    if not isinstance(attached,dict) or any(i in embedded for i in attached):raise ValueError('E449_PLANNING_CONFLICT')
    present={**embedded,**attached}
    old=read(path) if path.is_file() else {'schema':INDEX,'publish':False,'case_id':cid,'items':{}}
    if (old.get('schema')!=INDEX or old.get('publish') is not False or old.get('case_id')!=cid or not isinstance(old.get('items'),dict)):
        raise ValueError('E449_REQUEST_INDEX')
    previous=old.get('derived_e449',{})
    if (not isinstance(previous,dict) or any(i not in old['items'] or digest(old['items'][i])!=h or not old['items'][i].get('handoff_e449') for i,h in previous.items())):
        raise ValueError('E449_DERIVED_INDEX')
    if not present and not previous:return []
    if report.get('publish') is not False:raise ValueError('E449_PRIVATE_REPORT')
    needs=unique(registered,'id');triage=unique(report.get('triagem'),'id');rows=unique(report.get('cobertura'),'necessidade_id')
    statuses=[];derived={};items={i:q for i,q in old['items'].items() if i not in previous}
    for i,meta in present.items():
        if i in items:
            statuses.append({'need_id':i,'status':'E449_MANUAL_REQUEST_PRESERVED','coverage_credit':False});continue
        try:
            verification=read(root/'verificacao-factual.json')
            idx=read(root/'documentos-factuais'/'indice.json')
            if idx.get('publicar') is not False or not isinstance(idx.get('documentos'),dict):raise ValueError('E449_FACT_ARCHIVE')
            q=compile_request(root,case,needs[i],triage[i],rows[i],meta,verification,idx['documentos'])
            items[i]=q;derived[i]=digest(q)
            statuses.append({'need_id':i,'status':'E449_CANDIDATE_REQUESTED','request_sha256':derived[i],'coverage_credit':False})
        except (OSError,ValueError,KeyError,TypeError,AttributeError) as exc:
            statuses.append({'need_id':i,'status':'E449_REQUEST_BLOCKED','reason':type(exc).__name__+':'+str(exc)[:150],'coverage_credit':False})
    # Evict only proofs generated for the now-removed/changed owned request.
    # An independent manual envelope remains eligible through normal E448 review.
    changed={i for i,h in previous.items() if derived.get(i)!=h}
    envpath=root/ENVELOPES
    if changed and envpath.is_file():
        from src.v4.formatos.geo_temporal_intake_e448 import load_envelopes
        envs=load_envelopes(root,cid)
        removed=[i for i in changed if i in envs and envs[i].get('handoff_e449')==old['items'][i].get('handoff_e449')]
        if removed:
            for i in removed:del envs[i]
            save(envpath,{'schema':'coringa.geo.temporal.index.e448.v1','case_id':cid,'publish':False,'items':envs})
    save(path,{**old,'items':items,'derived_e449':derived})
    save(root/STATUS,{'schema':SCHEMA,'case_id':cid,'publish':False,'coverage_credit':False,'items':statuses})
    return statuses
