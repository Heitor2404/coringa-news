"""Independent semantic veto for Wan's generated surroundings. Local CPU only.

A pixel/seam test cannot establish that an unoberved deck, sky, water or other
physical surface is plausible. Compare the real image and full master, point
out the synthetic bands, and abstain on uncertainty. A passing review permits
private composition, not factual evidence, human approval or publication.
"""
import hashlib,hmac,json,os,re,secrets,subprocess,tempfile
from pathlib import Path

from src.v4.formatos.art_rejection_e446 import is_rejected

SCHEMA='coringa.wan.periphery.e446.v1'
NAME='semantic-review-e446.json'
# Known owner review: this exact rejected input/window must not spend another GPU
# automatically. Other windows, and independently reviewed corrected masters, remain usable.
FAILED_SOURCE='e341bba65deafbf5857f7913af45cef74de2effe0e431323884e88f88574443b'
MODEL=('66358cb18bb6b3b1b6675aa412c7a88ef01d228f481184d13668e5201c730a0a',
       '30ba2c7dd3127a4561b6cba9d13d0f711c91bdb38742e2f56d73c8cb596bd06d')
AXES=('surfaces','geometry','objects','events','perspective','seam')
SCHEMA_REPLY={'type':'object','additionalProperties':False,
 'properties':{**{axis:{'enum':['PASS','FAIL','UNCERTAIN']} for axis in AXES},
               'observation':{'type':'string','minLength':12,'maxLength':400}},
 'required':[*AXES,'observation']}
PROMPT="""Strict independent documentary compositing inspection, not a creativity task.
Image 1 is the unmodified real source at the same instant. Image 2 is the proposed entire vertical composition. Image 3 identifies its unprotected/generated region using a red rectangle around the exact retained source core; inspect the image content outside it, not the red line.
Compare physical structures and their continuity in both images. Examine upper, lower and side regions. Are added materials/surfaces a plausible continuation of what the original actually shows, without changing spatial relationships? Do not approve simply because the central subject is intact.
Water, sky, ground and machinery are valid only where their spatial position is consistent with the original scene; for example water outside a vessel can be appropriate but water appearing inside an intact deck wrongly implies flooding. Invented openings, flooding, damage, people, text, structures, scale or hazards are reasons to fail, irrespective of image attractiveness.
For each axis reply PASS only if supported by the visible evidence and coherent; FAIL for a visible contradiction, UNCERTAIN when not sure. Give a concrete observation of what the new regions show. Do not infer events or give factual credit to generated imagery."""

def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def raw(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def valid_hash(value):return isinstance(value,str) and bool(re.fullmatch('[0-9a-f]{64}',value))
def blocked_request(source_sha,start,span):
    return source_sha==FAILED_SOURCE and start<61/30+4 and start+span>4

def receipt_binding(folder,r):
    return {'master_sha256':r['sha256'],'source_sha256':r['source_sha256'],
            'candidate_sha256':r['candidate_sha256'],'receipt_sha256':sha(folder/'master.json'),
            'start_s':r['start_s'],'frames':r['frames'],'exact_core':r['exact_core']}

def sample_indexes(n):return sorted({0,(n-1)//2,n-1})

def key(folder,create=False):
    # This key lives outside the cache/job directories. Copying a report from
    # another store, or modifying a cached review, cannot silently approve it.
    p=folder.parent.parent/'semantic-review-e446.key'
    if not p.exists() and create:
        try:
            fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,'wb') as f:f.write(secrets.token_bytes(32))
        except FileExistsError:pass
    if not p.is_file() or p.is_symlink() or p.stat().st_mode&0o077:raise ValueError('E446_REVIEW_KEY')
    k=p.read_bytes()
    if len(k)!=32:raise ValueError('E446_REVIEW_KEY')
    return k

def verdict_pass(v):
    return (isinstance(v,dict) and set(v)==set(AXES)|{'observation'}
            and all(v[a]=='PASS' for a in AXES) and isinstance(v['observation'],str)
            and 12<=len(v['observation'].strip())<=400)

def cached_status(folder,r):
    """Read-only fail-closed cache or bridge admission (exact bytes and signed receipt)."""
    folder=Path(folder)
    try:
        if is_rejected(r['sha256']):return False
        p=folder/NAME
        if p.is_symlink() or (folder/'master.mp4').is_symlink() or (folder/'master.json').is_symlink():return False
        d=json.loads(p.read_text());sig=d.pop('signature')
        if (d.get('schema')!=SCHEMA or d.get('model_sha256')!=list(MODEL)
            or d.get('status') not in ('PASS_PRIVATE_COMPOSITION','SEMANTIC_REJECTED_OR_UNCERTAIN') or d.get('publish') is not False
            or d.get('coverage_credit') is not False or d.get('commercial_approval') is not False
            or d.get('binding')!=receipt_binding(folder,r) or not valid_hash(sig)
            or not hmac.compare_digest(sig,hmac.new(key(folder),raw(d),hashlib.sha256).hexdigest())):return False
        samples=d['samples']
        if ([s['index'] for s in samples]!=sample_indexes(r['frames']) or
            not all(len(s['image_sha256'])==3 and all(valid_hash(h) for h in s['image_sha256']) for s in samples)):
            return None
        good=all(verdict_pass(s['verdict']) for s in samples)
        return d['status'] if good==(d['status']=='PASS_PRIVATE_COMPOSITION') else None
    except (OSError,ValueError,KeyError,TypeError,AttributeError):return None

def approved(folder,r):
    return cached_status(folder,r)=='PASS_PRIVATE_COMPOSITION'

def reviewer_available():
    directory=os.environ.get('CORINGA_E426_LOCAL_DIR')
    try:
        return bool(directory and (Path(directory)/'llama-b12015'/'llama-server').is_file()
                    and tuple(sha(Path(directory)/n) for n in ('model.gguf','mmproj.gguf'))==MODEL)
    except OSError:return False

def frame(path,t,max_size):
    # Scale preserving source aspect, no crop, sample matching media timestamp.
    w,h=max_size
    return subprocess.check_output(['ffmpeg','-v','error','-nostdin','-ss',f'{t:.6f}',
      '-i',str(path),'-frames:v','1','-an','-vf',f'scale={w}:{h}:force_original_aspect_ratio=decrease',
      '-c:v','mjpeg','-q:v','3','-f','image2pipe','pipe:1'],timeout=45)

def marked(image,core):
    import io
    from PIL import Image,ImageDraw
    im=Image.open(io.BytesIO(image)).convert('RGB');w,h=im.size
    x,y,cw,ch=core
    box=(round(x*w/1080),round(y*h/1920),round((x+cw)*w/1080)-1,round((y+ch)*h/1920)-1)
    ImageDraw.Draw(im).rectangle(box,outline=(255,20,20),width=3)
    dst=io.BytesIO();im.save(dst,format='JPEG',quality=93);return dst.getvalue()

def _review(folder,source,r,ask):
    """Private internal helper; production callers must use review_local()."""
    source=Path(source);folder=Path(folder)
    if is_rejected(r['sha256']):return 'OWNER_REJECTED'
    binding=receipt_binding(folder,r)
    if sha(source)!=r['source_sha256'] or sha(folder/'master.mp4')!=r['sha256']:raise ValueError('E446_MEDIA_SHA')
    x,y,w,h=r['exact_core']
    if not all(type(v) is int for v in (x,y,w,h)) or x<0 or y<0 or w<=0 or h<=0 or x+w>1080 or y+h>1920:
        raise ValueError('E446_CORE')
    samples=[]
    for n in sample_indexes(r['frames']):
        t=n/30
        original=frame(source,r['start_s']+t,(720,720))
        master=frame(folder/'master.mp4',t,(540,960))
        images=[original,master,marked(master,r['exact_core'])]
        if any(not im.startswith(b'\xff\xd8') for im in images):raise ValueError('E446_FRAME')
        v=ask(images,PROMPT,SCHEMA_REPLY)
        samples.append({'index':n,'image_sha256':[hashlib.sha256(im).hexdigest() for im in images],'verdict':v})
    good=all(verdict_pass(s['verdict']) for s in samples)
    if sha(source)!=r['source_sha256'] or sha(folder/'master.mp4')!=r['sha256'] or receipt_binding(folder,r)!=binding:
        raise ValueError('E446_MEDIA_CHANGED')
    report={'schema':SCHEMA,'model_sha256':list(MODEL),'binding':binding,'samples':samples,
            'status':'PASS_PRIVATE_COMPOSITION' if good else 'SEMANTIC_REJECTED_OR_UNCERTAIN',
            'publish':False,'coverage_credit':False,'commercial_approval':False}
    # Sign the result including a negative review so it remains auditable;
    # delivery gates may never mistake a signed FAIL for a positive approval.
    report['signature']=hmac.new(key(folder,create=True),raw(report),hashlib.sha256).hexdigest()
    fd,tmp=tempfile.mkstemp(prefix='.e446-review-',dir=folder)
    try:
        with os.fdopen(fd,'wb') as f:f.write(raw(report))
        os.replace(tmp,folder/NAME)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return report['status']

def review_local(folder,source,r):
    if is_rejected(r['sha256']):return 'OWNER_REJECTED'
    if (cached:=cached_status(folder,r)):return cached
    # Reuse the project's installed E426 offline local reviewer. Never install
    # weights, contact an inference endpoint, or probe a GPU here.
    directory=os.environ.get('CORINGA_E426_LOCAL_DIR')
    if not directory:return 'SEMANTIC_REVIEW_UNAVAILABLE'
    try:
        from scripts.e426_modelo_local import Local
        directory=Path(directory)
        if tuple(sha(directory/n) for n in ('model.gguf','mmproj.gguf'))!=MODEL:
            return 'SEMANTIC_REVIEW_UNVERIFIED_MODEL'
        # Use the existing model engine on CPU; only run for the exact candidate.
        with Local(directory,Path(folder)/'semantic-review-e446.log') as model:
            return _review(folder,source,r,model)
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,subprocess.SubprocessError):
        return 'SEMANTIC_REVIEW_FAILED'
