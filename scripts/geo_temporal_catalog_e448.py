"""Compile a planner request into source-backed cartographic evidence candidate.
Product semantics and limitations come from a catalog, not generated geometry.
No cash, inference, publication or semantic approval. Source cache is immutable by hash.
"""
from __future__ import annotations
import argparse, hashlib, json, os, re, subprocess, tempfile, urllib.parse, urllib.request
from pathlib import Path
from scripts import geo_temporal_e448 as G
CAT=G.ROOT/'benchmarks/e448/products.json'
HOST='gibs.earthdata.nasa.gov'
PATH='/wms/epsg3857/best/wms.cgi'
LICENSE='https://nasa-gibs.github.io/gibs-api-docs/#data-use-guidance-and-acknowledgements'
def config():
    q=G.read(CAT)
    if q['schema']!='coringa.geo.temporal.catalog.e448.v1':raise ValueError('E448_CATALOG')
    return q['products']
def compile_request(q):
    if (q.get('schema')!='coringa.geo.temporal.request.e448.v1' or q.get('publish') is not False or
        q.get('coverage_credit') is not False or not re.fullmatch('[a-z0-9_-]{1,70}',str(q.get('id','')))):raise ValueError('E448_REQUEST')
    product=config().get(q.get('product'))
    if product is None:raise ValueError('E448_PRODUCT_UNSUPPORTED')
    if q.get('required_kind')!=product['kind']:raise ValueError('E448_PRODUCT_SCOPE')
    if not isinstance(q.get('title'),str) or not q['title'].strip() or len(q['title'])>36:raise ValueError('E448_REQUEST_TITLE')
    if not isinstance(q.get('times'),list) or not 3<=len(q['times'])<=60:raise ValueError('E448_REQUEST_TIMES')
    ts=[G.timestamp(v) for v in q['times']]
    if ts!=sorted(set(ts)):raise ValueError('E448_REQUEST_TIMES')
    if product['cadence']=='PT30M' and any('T' not in v or t%1800 for v,t in zip(q['times'],ts)):raise ValueError('E448_CADENCE')
    if product['cadence']=='P1D' and any('T' in v for v in q['times']):raise ValueError('E448_CADENCE')
    bbox=q['bbox'];G.check_extent(bbox)
    if q.get('duration_s') not in range(4,31):raise ValueError('E448_REQUEST_DURATION')
    if q.get('background') not in (None,'NASA_BLUE_MARBLE','NONE'):raise ValueError('E449_BACKGROUND_REQUEST')
    if 'context_labels' in q and type(q['context_labels']) is not bool:raise ValueError('E449_CONTEXT_LABELS_REQUEST')
    src={**product,'schema':'coringa.geo.temporal.source.e448.v1','id':q['id'],'title':q['title'],'provider':'WMS_3857_RGBA',
        'wms_host':HOST,'wms_path':PATH,'crs':'EPSG:3857','bbox':bbox,'size':[900,1600],'duration_s':q['duration_s'],
        'license':'NASA_ESDIS_OPEN_DATA','license_url':LICENSE,'publish':False,'coverage_credit':False,'markers':q.get('markers',[])}
    src['assets']=[]
    for i,t in enumerate(q['times']):
        params={'SERVICE':'WMS','REQUEST':'GetMap','VERSION':'1.1.1','LAYERS':product['layer'],'STYLES':product['style'],'SRS':'EPSG:3857',
                'BBOX':','.join(f'{x:.5f}' for x in bbox),'WIDTH':'900','HEIGHT':'1600','FORMAT':'image/png','TRANSPARENT':'TRUE','TIME':t}
        src['assets'].append({'time':t,'url':'https://'+HOST+PATH+'?'+urllib.parse.urlencode(params),'path':f'raw/{i}.png'})
    if product['legend_mode']=='SOURCE_RAIN_LEGEND':
        src['legend_asset']={'url':product['legend_url'],'path':'raw/legend.png'}
        src['legend_ticks']=[{'position':(x-31)/360,'label':l} for x,l in [(31,'0,1'),(118,'0,5'),(201,'2'),(290,'10'),(390,'≥53')]]
    return src
def download(url):
    if urllib.parse.urlsplit(url).netloc!=HOST:raise ValueError('E448_ORIGIN')
    req=urllib.request.Request(url,headers={'User-Agent':'CoringaExplica/1.0 source-provenance'})
    with urllib.request.urlopen(req,timeout=75) as r:return r.read(25*1024*1024+1)
def cache_get(url,cache,fetch=download):
    cache=Path(cache);cache.mkdir(parents=True,exist_ok=True)
    key=hashlib.sha256(url.encode()).hexdigest()
    receipt=cache/(key+'.json')
    if receipt.is_file():
        q=G.read(receipt)
        if q.get('url')==url and G.HEX.fullmatch(str(q.get('sha256',''))):
            blob=cache/(q['sha256']+'.png')
            if blob.is_file() and G.sha(blob)==q['sha256']:return blob.read_bytes()
    data=fetch(url)
    if not isinstance(data,bytes) or not data.startswith(b'\x89PNG\r\n\x1a\n') or len(data)>25*1024*1024:raise ValueError('E448_BAD_SOURCE_RESPONSE')
    digest=hashlib.sha256(data).hexdigest()
    for path,b in ((cache/(digest+'.png'),data),(receipt,G.raw({'url':url,'sha256':digest}))):
        fd,tmp=tempfile.mkstemp(dir=cache)
        try:
            with os.fdopen(fd,'wb') as f:f.write(b)
            os.replace(tmp,path)
        finally:Path(tmp).unlink(missing_ok=True)
    return data
def prepare_request(q,out,cache,*,fetch=download):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);src=compile_request(q)
    for a in src['assets']+([src['legend_asset']] if src.get('legend_asset') else []):
        b=cache_get(a['url'],cache,fetch);a['sha256']=hashlib.sha256(b).hexdigest()
        d=G.safe(out,a['path']);d.parent.mkdir(parents=True,exist_ok=True);d.write_bytes(b)
    if q.get('background')=='NASA_BLUE_MARBLE':
        from scripts import geo_basemap_e449 as B
        B.prepare_background(src,out,cache,fetch=fetch)
    if q.get('context_labels') is True:
        from scripts import geo_context_labels_e449 as L
        src['context_labels']=L.select(src)
        L.validate_reference_labels(src)
    G.validate_source(out,src)
    spec=out/'compiled-source.json';G.write(spec,src)
    proof=G.materialize(spec,out)
    # The proof is a candidate, never a self-review. The external semantic
    # reviewer receives the actual bytes and the exact facts it must verify.
    G.write(out/'review-request.json',{'schema':'coringa.geo.temporal.review-request.e448.v1','publish':False,
        'case_id':q.get('case_id'),'need_id':q.get('need_id'),'facts':q.get('facts',[]),
        'proof_sha256':G.sha(out/'proof.json'),'source_sha256':proof['source']['sha256'],
        'timeline_sha256':proof['timeline']['sha256'],'render_sha256':proof['render']['sha256'],'output_sha256':proof['output']['sha256'],'required_kind':q['required_kind'],
        'review_status':'PENDING'})
    return proof
def process_requests(root,case,*,network=True):
    """Canonical opt-in planner handoff; revalidate every cached envelope
    against the exact current request and scope. Cache-only when offline.
    """
    root=Path(root);file=root/'geo-temporal-requests-e448.json'
    if not file.is_file():return []
    from src.v4.formatos import geo_temporal_intake_e448 as I
    from scripts.geo_temporal_handoff_e449 import save
    if file.is_symlink():raise ValueError('E449_REQUEST_INDEX_PATH')
    req=G.read(file)
    if req.get('schema')!='coringa.geo.temporal.requests.e448.v1' or req.get('publish') is not False or req.get('case_id')!=case['id'] or not isinstance(req.get('items'),dict):
        raise ValueError('E448_REQUEST_INDEX')
    needs={n['id']:n for n in case.get('necessidades',[])}
    items=I.load_envelopes(root,case['id']);statuses=[];store=os.environ.get('CORINGA_RECUPERACAO_STORE')
    def write_index():
        save(root/'geo-temporal-e448.json',{'schema':'coringa.geo.temporal.index.e448.v1','publish':False,'case_id':case['id'],'items':items})
    def offline(url):raise ValueError('E449_CACHE_MISS_OFFLINE')
    for need_id,q in req['items'].items():
        try:
            if need_id not in needs:raise ValueError('E448_UNKNOWN_NEED')
            scope=I.obligation(needs[need_id],case)
            q={**q,'case_id':case['id'],'need_id':need_id,'facts':scope['facts'],'action':scope['action']}
            product=compile_request(q)
            I._scope(scope,product['kind'])
            k=hashlib.sha256(G.raw(q)).hexdigest()
            package=Path('stage_documental')/('geo-temporal-e448-'+k[:24])
            target=str(package/'proof.json')
            cached=items.get(need_id)
            if cached:
                try:
                    if cached.get('proof')!=target or cached.get('request_sha256',k)!=k:raise ValueError('E449_STALE_REQUEST')
                    I.verify_envelope(cached,scope)
                except (OSError,ValueError,RuntimeError,KeyError,TypeError,subprocess.SubprocessError):
                    del items[need_id];write_index()
                else:
                    statuses.append({'need_id':need_id,'status':'E448_REVIEW_REUSED','package':str(package),'coverage_credit':False})
                    continue
            if (package/'proof.json').is_file():
                proof=G.read(package/'proof.json');G.verify_package(package,proof)
            else:
                if not store:raise ValueError('E448_PERSISTENT_SOURCE_STORE_REQUIRED')
                proof=prepare_request(q,package,Path(store)/'geo-temporal-e448-source-cache',fetch=download if network else offline)
            if proof.get('review'):
                status='E448_REVIEW_REUSED'
            else:
                from scripts import geo_temporal_review_e448 as V
                status=V.review_local(package,scope)
            if status in ('E448_REVIEW_REUSED','E448_REVIEW_SIGNED_PRIVATE'):
                envelope={'kind':I.KIND,'publish':False,'proof':target,'proof_sha256':G.sha(package/'proof.json'),'request_sha256':k}
                if q.get('handoff_e449'):envelope['handoff_e449']=q['handoff_e449']
                I.verify_envelope(envelope,scope)
                items[need_id]=envelope;write_index()
            statuses.append({'need_id':need_id,'status':status,'package':str(package),'coverage_credit':False})
        except (OSError,ValueError,RuntimeError,KeyError,TypeError,subprocess.SubprocessError) as e:
            if need_id in items:del items[need_id];write_index()
            statuses.append({'need_id':need_id,'status':'E448_CANDIDATE_BLOCKED','reason':type(e).__name__+':'+str(e)[:180],'coverage_credit':False})
    save(root/'geo-temporal-status-e448.json',{'publish':False,'coverage_credit':False,'items':statuses});return statuses

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('request',type=Path);a.add_argument('out',type=Path);a.add_argument('--cache',type=Path,required=True)
    args=a.parse_args();prepare_request(G.read(args.request),args.out,args.cache)
