"""Independent local E426 review of a temporal geography candidate, never a self-pass.
Reuse the existing CPU model only if verified weights are already installed.
"""
from __future__ import annotations
import hashlib,hmac,json,os,re,secrets,subprocess,tempfile,io
from pathlib import Path
from PIL import Image
from scripts import geo_temporal_e448 as G
from scripts.wan_semantic_e446 import MODEL
RULES=('factual_scope','temporal_fidelity','geographic_identity','source_rights','legend_and_units','artistic_quality')
SCHEMA={'type':'object','additionalProperties':False,'properties':{
    'rules':{'type':'object','additionalProperties':False,'properties':{k:{'enum':['PASS','FAIL','UNCERTAIN']} for k in RULES},'required':list(RULES)},
    'observation':{'type':'string','minLength':40,'maxLength':700},
    'interpretation_scope':{'type':'string','minLength':20,'maxLength':400},
    'limitations':{'type':'array','minItems':1,'maxItems':6,'items':{'type':'string','minLength':10,'maxLength':300}}},
    'required':['rules','observation','interpretation_scope','limitations']}
def key(create=False):
    store=os.environ.get('CORINGA_RECUPERACAO_STORE')
    if not store:raise ValueError('E448_PERSISTENT_REVIEW_STORE_REQUIRED')
    p=Path(store)/'geo-temporal-review-e448.key'
    if p.is_symlink():raise ValueError('E448_REVIEW_KEY')
    if create and not p.exists():
        p.parent.mkdir(parents=True,exist_ok=True)
        try:
            fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,'wb') as f:f.write(secrets.token_bytes(32))
        except FileExistsError:pass
    if not p.is_file() or p.is_symlink() or p.stat().st_mode&0o077:raise ValueError('E448_REVIEW_KEY')
    k=p.read_bytes()
    if len(k)!=32:raise ValueError('E448_REVIEW_KEY')
    return k
def verify_signature(v):
    try:
        q=dict(v);sig=q.pop('signature')
        return (q.get('origin')=='INSPECAO_ASSISTIDA_PRIVADA' and q.get('model_sha256')==list(MODEL)
            and bool(G.HEX.fullmatch(sig)) and hmac.compare_digest(sig,hmac.new(key(),G.raw(q),hashlib.sha256).hexdigest()))
    except (ValueError,OSError,KeyError,TypeError):return False
def available():
    path=os.environ.get('CORINGA_E426_LOCAL_DIR')
    try:return bool(path and (Path(path)/'llama-b12015'/'llama-server').is_file() and tuple(G.sha(Path(path)/n) for n in ('model.gguf','mmproj.gguf'))==MODEL)
    except OSError:return False
def jpeg(im):
    im=im.convert('RGB');im.thumbnail((560,960));b=io.BytesIO();im.save(b,format='JPEG',quality=88);return b.getvalue()
def sample(root,proof,source,tl):
    v=G.safe(root,proof['output']['path']);frames=tl['frames'];inds=sorted({0,len(frames)//2,len(frames)-1})
    ims=[]
    for j in inds:
        a=frames[j];end=frames[j+1]['first_frame'] if j+1<len(frames) else proof['output']['frames']
        i=(a['first_frame']+end-1)//2
        data=subprocess.check_output(['ffmpeg','-v','error','-nostdin','-ss',f'{i/30:.8f}','-i',str(v),'-frames:v','1','-vf','scale=540:960','-c:v','mjpeg','-f','image2pipe','pipe:1'],timeout=30)
        with Image.open(G.safe(root,a['path'])) as im:
            ims.extend([jpeg(im),data])
    return ims, [frames[j]['time'] for j in inds]
def review_local(root,scope):
    root=Path(root);p=G.read(root/'proof.json')
    G.verify_package(root,p)
    binding={'source_sha256':p['source']['sha256'],'timeline_sha256':p['timeline']['sha256'],'render_sha256':p['render']['sha256'],'output_sha256':p['output']['sha256'],'scope':scope}
    cached=root/'review-observation.json'
    if cached.is_file():
        prev=G.read(cached)
        if prev.get('binding')==binding and prev.get('status')=='E448_REVIEW_REJECTED_OR_UNCERTAIN':return prev['status']
    if not available():return 'E448_LOCAL_REVIEW_UNAVAILABLE'
    src=G.read(root/'source.json');tl=G.read(root/'timeline.json')
    ims,times=sample(root,p,src,tl)
    prompt=("Independent documentary evidence inspection. Images are consecutive pairs: first source data raster, then the rendered geographic scene for the same exact source time. "
       "Check whether this actual layer supports the exact narrated facts, not merely a similar subject or geographic location. A point detection is not a spreading field; a precipitation estimate is not a flood/wind/tsunami observation. "
       "Check source scope, source kind, geographic and temporal fidelity, visible legend/units, readable unclipped screen-space labels, no misleading inference, and attribution. Source metadata is provided but do not invent license or fact verification; uncertainty is not PASS. "
       "For source_rights, check the registered attribution and license declaration are consistent with the source; the engine has already verified the byte bindings. If the supplied source scope does not directly support the claim, FAIL. Respond only JSON; every criterion must be PASS to admit.\n"
       +json.dumps({'facts':scope['facts'],'action':scope['action'],'kind':p['kind'],'source':p['source'],'limitations':src['scope'],'sample_times':times},ensure_ascii=False))
    from scripts.e426_modelo_local import Local
    with Local(os.environ['CORINGA_E426_LOCAL_DIR'],root/'e448-review.log',ctx=8192) as local:
        v=local(ims,prompt,SCHEMA,max_tokens=650)
    if (not isinstance(v,dict) or set(v.get('rules',{}))!=set(RULES) or any(x!='PASS' for x in v['rules'].values()) or
        not isinstance(v.get('observation'),str) or len(v['observation'].strip())<40 or not isinstance(v.get('interpretation_scope'),str) or len(v['interpretation_scope'].strip())<20 or
        not isinstance(v.get('limitations'),list) or not v['limitations'] or any(not isinstance(x,str) or not x.strip() for x in v['limitations'])):
        G.write(cached,{'publish':False,'binding':binding,'model_sha256':list(MODEL),'observations':v,'status':'E448_REVIEW_REJECTED_OR_UNCERTAIN'})
        return 'E448_REVIEW_REJECTED_OR_UNCERTAIN'
    result={'schema':'coringa.geo.temporal.review.e448.v1','publish':False,'origin':'INSPECAO_ASSISTIDA_PRIVADA','decision':'PASS',
       'case_id':scope['case_id'],'need_id':scope['need_id'],'action':scope['action'],'facts':scope['facts'],'kind':p['kind'],
       'dataset_sha256':p['source']['sha256'],'timeline_sha256':p['timeline']['sha256'],'render_sha256':p['render']['sha256'],'output_sha256':p['output']['sha256'],
       'model_sha256':list(MODEL),'rules':v['rules'],'observation':v['observation'],'interpretation_scope':v['interpretation_scope'],
       'limitations':[src['scope'],*v['limitations']]}
    result['signature']=hmac.new(key(create=True),G.raw(result),hashlib.sha256).hexdigest()
    G.write(root/'review.json',result);p['review']=G.row(root/'review.json',root);G.write(root/'proof.json',p)
    return 'E448_REVIEW_SIGNED_PRIVATE'
