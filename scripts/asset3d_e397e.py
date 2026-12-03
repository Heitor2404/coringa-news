"""Versioned, private candidate catalog. No automatic commercial approval."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
from scripts import qa_spatial_e397d as D
ROOT=Path('qa_spatial_e397e')
CAT=Path('benchmarks/e397e/assets.json')
REPO='Heitor2404/coringa-cofre'
def read_catalog():
    data=json.loads(CAT.read_text())
    assert data['publish'] is False and data['schema']=='coringa.asset3d.catalog.v1'
    return data['assets']
def find(query):
    words=set(query.lower().split())
    return [x for x in read_catalog() if words.intersection(x['tags'])]
def selected():
    return next(x for x in read_catalog() if x['id']==os.environ['MAP_CASE'])
def verify(raw,record):
    assert len(raw)==record['bytes'] and hashlib.sha256(raw).hexdigest()==record['sha256'],'E397E-PIN-MISMATCH'
def acquire():
    r=selected()
    assert r['provider']=='tevy' and r['license']=='CC0-1.0' and r['commercial_clearance']=='pending'
    D.acquire()
    meta=json.loads((D.ROOT/'asset.json').read_text())
    assert meta['provider_metadata']['license']==r['license'] and meta['version']==r['version']
    assert set(r['required_parts']).issubset(meta['nodes'])
    raw=(D.PUBLIC/(r['id']+'.glb')).read_bytes();verify(raw,r)
    ROOT.mkdir(exist_ok=True)
    (ROOT/'asset.json').write_text(json.dumps({**meta,'catalog':r,'publish':False},indent=2))
def gh(*args):
    return subprocess.check_output(['gh',*args],text=True).strip()
def cache():
    r=selected(); source=D.PUBLIC/(r['id']+'.glb')
    verify(source.read_bytes(),r)
    assert gh('api','repos/'+REPO,'--jq','.private and (.id == 1454059520)')=='true'
    tag='review-asset3d-'+r['sha256'][:20]
    existing=subprocess.run(['gh','release','view',tag,'--repo',REPO],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
    if not existing:
        subprocess.run(['bash','scripts/arquivar_cofre_review.sh',tag,str(source),str(ROOT/'asset.json')],check=True)
    replay=ROOT/'cache-replay';replay.mkdir(exist_ok=True)
    subprocess.run(['gh','release','download',tag,'--repo',REPO,'--pattern',source.name,'--dir',str(replay)],check=True)
    restored=replay/source.name;verify(restored.read_bytes(),r)
    source.write_bytes(restored.read_bytes())
    (ROOT/'cache.json').write_text(json.dumps({'publish':False,'release':tag,'sha256':r['sha256'],'created':not existing,'replay_verified':True,'commercial_clearance':'pending'},indent=2))
if __name__=='__main__':
    {'acquire':acquire,'cache':cache,'search':lambda:print(json.dumps(find(' '.join(sys.argv[2:])),ensure_ascii=False))}[sys.argv[1]]()
