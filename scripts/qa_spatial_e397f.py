"""Generic plan acquisition: exact cache for existing assets, pinned metadata for new candidate."""
import hashlib,json,os,struct
from pathlib import Path
from scripts.asset3d_cache_replay import restore
from scripts.asset3d_e397e import read_catalog
from scripts.qa_spatial_e397d import get
ROOT=Path('qa_spatial_e397f');PUBLIC=Path('motor4/public/e397f')
def main():
    kind=os.environ['MAP_CASE'];data=json.loads(Path('benchmarks/e397f/plans.json').read_text())
    assert data['publish'] is False
    plan=next(p for p in data['plans'] if p['id']==kind);a=plan['asset']
    ROOT.mkdir(exist_ok=True);PUBLIC.mkdir(parents=True,exist_ok=True)
    rec=next((x for x in read_catalog() if x['id']==kind),None)
    if rec:
        receipt=restore(rec,PUBLIC);meta=json.loads((PUBLIC/(kind+'.asset.json')).read_text())
    else:
        base='https://tevy.dev/models/'+a['slug'];url=f"{base}/v{a['version']}/lod0.glb"
        m=json.loads(get(base+'.json',1_500_000));assert m['license']=='CC0-1.0' and m['version']==a['version'] and m['units']=='meters'
        f=next(x for x in m['files'] if x['lod']==0);assert f['sha256']==a['sha256'] and f['bytes']==a['bytes']
        raw=get(url,20_000_000);assert len(raw)==a['bytes'] and hashlib.sha256(raw).hexdigest()==a['sha256']
        magic,v,n=struct.unpack_from('<4sII',raw);size,typ=struct.unpack_from('<II',raw,12);assert magic==b'glTF' and v==2 and n==len(raw) and typ==0x4e4f534a and 20+size<=n
        doc=json.loads(raw[20:20+size]);assert doc.get('meshes') and len(doc['nodes'])<10000
        assert all(not x.get('uri') or x['uri'].startswith('data:') for k in ('buffers','images') for x in doc.get(k,[]))
        meta={'publish':False,'commercial_clearance':'pending','sha256':a['sha256'],'provider_metadata':m,'nodes':[x.get('name','') for x in doc['nodes']],'source_page':base,'download_url':url}
        (PUBLIC/(kind+'.glb')).write_bytes(raw);(PUBLIC/(kind+'.asset.json')).write_text(json.dumps(meta))
        receipt={'replayed':False,'origin_requests':2,'candidate_only':True}
    assert meta['sha256']==a['sha256'] and meta['provider_metadata']['units']=='meters'
    required={s['part'] for s in plan['shots'] if s.get('part')}
    assert required.issubset(meta['nodes']),('E397F-PART',required-set(meta['nodes']))
    (ROOT/'asset.json').write_text(json.dumps(meta,indent=2));(ROOT/'plan.json').write_text(json.dumps(plan,indent=2));(ROOT/'acquisition.json').write_text(json.dumps(receipt,indent=2))
if __name__=='__main__':main()
