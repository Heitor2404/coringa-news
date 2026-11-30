"""Restore exact private asset candidate by digest, with no origin HTTP."""
import hashlib,json,os,subprocess,tempfile
from pathlib import Path
from scripts.asset3d_e397e import read_catalog,verify,gh,REPO
def restore(record,destination):
    assert gh('api','repos/'+REPO,'--jq','.private and (.id == 1454059520)')=='true'
    tag='review-asset3d-'+record['sha256'][:20]
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['gh','release','download',tag,'--repo',REPO,'--pattern',record['id']+'.glb','--pattern','asset.json','--dir',tmp],check=True)
        root=Path(tmp);raw=(root/(record['id']+'.glb')).read_bytes()
        verify(raw,record)
        meta=json.loads((root/'asset.json').read_text())
        assert meta['catalog']==record and meta['sha256']==record['sha256'] and meta['publish'] is False
        assert meta['provider_metadata']['license']==record['license']
        destination.mkdir(parents=True,exist_ok=True)
        (destination/(record['id']+'.glb')).write_bytes(raw)
        (destination/(record['id']+'.asset.json')).write_text(json.dumps(meta,indent=2))
    return {'id':record['id'],'sha256':record['sha256'],'bytes':record['bytes'],'release':tag,'replayed':True,'origin_requests':0,'commercial_clearance':'pending'}
def main():
    root=Path('qa_asset3d_cache');root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        receipts=[restore(r,Path(tmp)) for r in read_catalog()]
        assert len(receipts)==2 and all(r['replayed'] for r in receipts)
    (root/'cache-replay.json').write_text(json.dumps({'publish':False,'items':receipts},indent=2))
    print('ASSET-CACHE-REPLAY-OK',len(receipts))
if __name__=='__main__':main()
