"""Recover pinned assets only, copy verified bytes for private visual proof."""
import json,os
from pathlib import Path
from scripts.scientific_assets_e401 import CAT,cached_or_fetch,inspect,digest
ROOT=Path('qa_scientific_visual_e401');PUBLIC=Path('motor4/remotion/public/science-e401')
def main():
 case=os.environ['MAP_CASE'];p=json.loads(Path('benchmarks/e401/visual_proofs.json').read_text())['cases'][case]
 records={r['id']:r for r in json.loads(CAT.read_text())['assets']}
 ROOT.mkdir(exist_ok=True);PUBLIC.mkdir(parents=True,exist_ok=True)
 evidence=[]
 for id in ([p['asset']] if p['kind']=='anatomy' else p['assets']):
    r=records[id];assert r.get('expected_sha256')
    raw,origin=cached_or_fetch(r);assert origin=='private_cache' and digest(raw)==r['expected_sha256']
    inv=inspect(r,raw);f=PUBLIC/(id+'.'+r['format']);f.write_bytes(raw)
    evidence.append({'id':id,'source':r,'sha256':digest(raw),'inventory':inv,'origin':origin})
 if p['kind']=='anatomy':
    nodes={n['name'] for n in evidence[0]['inventory']['nodes'] if n['unique_name']}
    assert all(set(s['parts'])<=nodes and (not s['focus'] or s['focus'] in s['parts']) for s in p['shots'])
 (ROOT/'props.json').write_text(json.dumps({'plan':p,'probe':True},ensure_ascii=False))
 (ROOT/'assets.json').write_text(json.dumps({'publish':False,'assets':evidence,'visual_approval':'PENDING'},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
