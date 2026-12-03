"""E401.0: bounded, opt-in acquisition and hash replay; no editorial promotion."""
import hashlib,json,math,re,subprocess,struct,sys,os,tempfile
from pathlib import Path
from urllib.parse import urlsplit
from collections import Counter
import requests
from defusedxml import ElementTree as ET
from scripts.passaporte_espacial_e398 import inspect_glb

ROOT=Path('qa_scientific_e401')
CAT=Path('benchmarks/e401/scientific_candidates.json')
COFRE='Heitor2404/coringa-cofre'
HOSTS={'hra':'cdn.humanatlas.io','bioicons':'raw.githubusercontent.com','rcsb':'files.rcsb.org'}
def digest(raw):return hashlib.sha256(raw).hexdigest()
def valid_record(r):
    if r['provider'] not in HOSTS or r['license'] not in ('CC0-1.0','CC-BY-4.0'):raise ValueError('SOURCE_POLICY')
    u=urlsplit(r['url'])
    if u.scheme!='https' or u.netloc!=HOSTS[r['provider']] or u.username or u.query or u.fragment:raise ValueError('SOURCE_HOST')
    if not re.fullmatch('[a-z0-9-]+',r['id']) or r['format'] not in ('glb','svg','pdb') or not 0<r['max_bytes']<=20_000_000:raise ValueError('ASSET_RECORD')
def fetch(r):
    valid_record(r)
    with requests.get(r['url'],headers={'User-Agent':'CoringaExplica-ScientificAssets/1.0'},stream=True,timeout=(10,35),allow_redirects=False) as res:
        if res.status_code!=200:raise ValueError('HTTP_'+str(res.status_code))
        raw=bytearray()
        for block in res.iter_content(65536):
            raw.extend(block)
            if len(raw)>r['max_bytes']:raise ValueError('DOWNLOAD_CAP')
    if not raw:raise ValueError('EMPTY')
    return bytes(raw)
def validate_css(css):
    # Permit only local class selectors and simple presentation properties.
    # No imports, arbitrary selectors, escapes, external URLs or functions.
    allowed={'fill','stroke','stroke-width','stroke-miterlimit','stroke-linecap','stroke-linejoin','stroke-opacity','fill-opacity','opacity','fill-rule','clip-rule','stroke-dasharray'}
    remaining=css.strip()
    while remaining:
        m=re.match(r'((?:\.[A-Za-z_][\w-]*\s*,\s*)*\.[A-Za-z_][\w-]*)\s*\{([^{}]+)\}',remaining)
        if not m:raise ValueError('SVG_CSS_SELECTOR')
        for declaration in m.group(2).split(';'):
            if not declaration.strip():continue
            k,sep,v=declaration.partition(':')
            if not sep or k.strip() not in allowed or not re.fullmatch(r'[#A-Za-z0-9.\s%,-]+',v.strip()):raise ValueError('SVG_CSS_PROPERTY')
        remaining=remaining[m.end():].strip()
def inspect(r,raw):
    valid_record(r)
    if len(raw)>r['max_bytes'] or not raw:raise ValueError('SIZE')
    if r['format']=='glb':
        p=inspect_glb(raw,digest(raw))
        n=struct.unpack_from('<I',raw,12)[0];doc=json.loads(raw[20:20+n])
        p['geometry']={'accessors':len(doc.get('accessors',[])),'textures':len(doc.get('textures',[])),'position_vertices_declared':sum(doc['accessors'][q['attributes']['POSITION']]['count'] for m in doc.get('meshes',[]) for q in m.get('primitives',[]) if 'POSITION' in q.get('attributes',{})),'morph_targets':sum(len(q.get('targets',[])) for m in doc.get('meshes',[]) for q in m.get('primitives',[]))}
        p['animation_channels']=[{'name':a.get('name'),'channels':[c.get('target',{}) for c in a.get('channels',[])]} for a in doc.get('animations',[])]
        return p
    if r['format']=='svg':
        blob=hashlib.sha1(('blob '+str(len(raw))+'\0').encode()+raw).hexdigest()
        if blob!=r.get('git_blob'):raise ValueError('GIT_BLOB_MISMATCH')
        root=ET.fromstring(raw)
        if root.tag!='{http://www.w3.org/2000/svg}svg':raise ValueError('SVG_ROOT')
        counts=Counter()
        for e in root.iter():
            name=e.tag.split('}')[-1];counts[name]+=1
            if name.lower() in ('script','foreignobject','iframe','animate','set','animatetransform','animatemotion'):raise ValueError('SVG_ACTIVE_ELEMENT')
            if name=='style':validate_css(e.text or '')
            for k,v in e.attrib.items():
                k=k.split('}')[-1].lower()
                if k.startswith('on') or k in ('href','src') and not v.startswith('#'):raise ValueError('SVG_EXTERNAL_OR_ACTIVE')
                if '@import' in v.lower() or any(not target.strip().strip('"\x27').startswith('#') for target in re.findall(r'url\(([^)]*)\)',v,re.I)):raise ValueError('SVG_EXTERNAL_URL')
        if not sum(counts[k] for k in ('path','circle','ellipse','polygon','polyline','rect','line','use')):raise ValueError('SVG_EMPTY')
        return {'git_blob':blob,'viewBox':root.get('viewBox'),'elements':dict(counts),'animation_verified':False}
    lines=raw.decode('ascii').splitlines()
    head=next((s for s in lines if s.startswith('HEADER')), '')
    if head[62:66].strip().upper()!=r['id'].upper():raise ValueError('PDB_ID')
    coords=[];chains=Counter();elements=Counter()
    for s in lines:
        if s.startswith(('ATOM  ','HETATM')):
            xyz=[float(s[i:i+8]) for i in (30,38,46)]
            if not all(math.isfinite(v) for v in xyz):raise ValueError('PDB_COORD')
            coords.append(xyz);chains[s[21:22].strip() or '_']+=1;elements[s[76:78].strip() or '?']+=1
    if not 10<=len(coords)<=100000:raise ValueError('PDB_ATOMS')
    return {'accession':r['id'].upper(),'atom_records':len(coords),'chains':dict(chains),'elements':dict(elements),'bounds_angstrom':[[min(p[i] for p in coords),max(p[i] for p in coords)] for i in range(3)],'title':' '.join(s[10:].strip() for s in lines if s.startswith('TITLE ')),'model_count':sum(s.startswith('MODEL ') for s in lines) or 1,'biological_assembly_verified':False,'motion_verified':False}
def gh(*args):return subprocess.check_output(['gh',*args],text=True).strip()
def archive(r,raw,record):
    if gh('api','repos/'+COFRE,'--jq','.private and (.id == 1454059520)')!='true':raise ValueError('PRIVATE_COFRE')
    h=record['sha256'];tag='review-science-'+h[:24]
    f=ROOT/(r['id']+'.'+r['format']);f.write_bytes(raw)
    m=ROOT/(r['id']+'-manifest.json');m.write_text(json.dumps(record,indent=2,ensure_ascii=False))
    exists=subprocess.run(['gh','release','view',tag,'--repo',COFRE],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
    if not exists:subprocess.run(['bash','scripts/arquivar_cofre_review.sh',tag,str(f),str(m)],check=True)
    release=json.loads(gh('release','view',tag,'--repo',COFRE,'--json','isDraft,assets'))
    if release['isDraft'] is not True:raise ValueError('NOT_DRAFT')
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(['gh','release','download',tag,'--repo',COFRE,'--pattern',f.name,'--pattern',m.name,'--dir',d],check=True)
        recovered=Path(d)/f.name
        if digest(recovered.read_bytes())!=h:raise ValueError('REPLAY_SHA')
        old=json.loads((Path(d)/m.name).read_text())
        if old['sha256']!=h or old['source']['url']!=r['url'] or old['publish'] is not False:raise ValueError('REPLAY_MANIFEST')
    return {'tag':tag,'replay_verified':True,'created':not exists}
def cached_or_fetch(r):
    pin=r.get('expected_sha256')
    if not pin:return fetch(r),'origin'
    if not re.fullmatch('[a-f0-9]{64}',pin):raise ValueError('PIN_FORMAT')
    if gh('api','repos/'+COFRE,'--jq','.private and (.id == 1454059520)')!='true':raise ValueError('PRIVATE_COFRE')
    tag='review-science-'+pin[:24]
    release=json.loads(gh('release','view',tag,'--repo',COFRE,'--json','isDraft,assets'))
    if release['isDraft'] is not True:raise ValueError('NOT_DRAFT')
    name=r['id']+'.'+r['format'];manifest=r['id']+'-manifest.json'
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(['gh','release','download',tag,'--repo',COFRE,'--pattern',name,'--pattern',manifest,'--dir',d],check=True)
        raw=(Path(d)/name).read_bytes();old=json.loads((Path(d)/manifest).read_text())
        if digest(raw)!=pin or old['sha256']!=pin or old['source']['url']!=r['url'] or old['publish'] is not False:raise ValueError('PIN_REPLAY')
    return raw,'private_cache'
def main():
    ROOT.mkdir(exist_ok=True)
    c=json.loads(CAT.read_text());assert c['publish'] is False and len(c['assets'])<=6 and sum(r['max_bytes'] for r in c['assets'])<=c['total_cap']<=120_000_000
    report={'schema':'coringa.scientific.acquisition.v1','publish':False,'commercial_clearance':'pending','assets':[],'errors':[]}
    for r in c['assets']:
        try:
            raw,origin=cached_or_fetch(r);p=inspect(r,raw)
            rec={'publish':False,'source':r,'sha256':digest(raw),'bytes':len(raw),'inventory':p,'commercial_clearance':'pending','visual_approval':'PENDING'}
            rec['acquisition_origin']=origin
            rec['archive']=archive(r,raw,rec)
            report['assets'].append(rec)
        except (ValueError,KeyError,TypeError,requests.RequestException,subprocess.SubprocessError,ET.ParseError) as e:
            report['errors'].append({'id':r['id'],'error':str(e)[:250]})
        (ROOT/'acquisition.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
    print('E401 assets cached',[(r['source']['id'],r['bytes'],r['sha256']) for r in report['assets']],flush=True)
    print('E401 errors',report['errors'],flush=True)
    if report['errors']:sys.exit(1)
if __name__=='__main__':main()
