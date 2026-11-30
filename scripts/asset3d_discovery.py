"""Bounded candidate discovery from two CC0 provider catalogs. Metadata only."""
import json,re,unicodedata
from pathlib import Path
from urllib.parse import urlparse
import requests
PROVIDERS={'tevy':('https://tevy.dev/models.json','tevy.dev'),'polyhaven':('https://api.polyhaven.com/assets?t=models','api.polyhaven.com')}
CAP=12_000_000
def fetch(provider):
    url,host=PROVIDERS[provider]
    with requests.get(url,headers={'User-Agent':'CoringaExplica-AssetDiscovery/1.0'},stream=True,timeout=(10,40),allow_redirects=False) as r:
        r.raise_for_status()
        assert r.status_code==200 and urlparse(r.url).hostname==host
        data=bytearray()
        for chunk in r.iter_content(65536):
            data.extend(chunk)
            if len(data)>CAP:raise ValueError('ASSET-CATALOG-BUDGET')
        return json.loads(data)
def tokens(s):
    return set(re.findall(r'[a-z0-9]+',unicodedata.normalize('NFKD',str(s).lower()).encode('ascii','ignore').decode()))
def normalize(provider,raw):
    results=[]
    if provider=='tevy':
        assert raw['schema']==1 and isinstance(raw['models'],list)
        for x in raw['models']:
            slug=x['slug'];version=x['version']
            if not re.fullmatch('[a-z0-9-]+',slug) or x.get('license')!='CC0-1.0' or not isinstance(version,int):continue
            f=next((f for f in x.get('files',[]) if f.get('lod')==0),None)
            if not f or f.get('path')!=f'/models/{slug}/v{version}/lod0.glb' or not re.fullmatch('[a-f0-9]{64}',f.get('sha256','')) or not 0<f.get('bytes',0)<=20_000_000:continue
            results.append({'provider':provider,'id':slug,'name':x['name'],'tags':x.get('tags',[]),'category':x.get('category',''),'description':x.get('description',''),'license_declared':'CC0-1.0','source':'https://tevy.dev/models/'+slug,'version':version,'sha256':f['sha256'],'bytes':f['bytes'],'parts':x.get('parts',[]),'download':'https://tevy.dev'+f['path'],'status':'candidate_only'})
    elif provider=='polyhaven':
        assert isinstance(raw,dict)
        for slug,x in raw.items():
            if not re.fullmatch('[A-Za-z0-9_-]+',slug) or x.get('type')!=2:continue
            results.append({'provider':provider,'id':slug,'name':x.get('name',slug),'tags':x.get('tags',[]),'category':x.get('category',''),'description':x.get('description',''),'license_declared':'CC0-1.0 per provider policy','source':'https://polyhaven.com/a/'+slug,'metadata_url':'https://api.polyhaven.com/files/'+slug,'authors':x.get('authors',{}),'api_attribution':'Poly Haven','status':'candidate_only'})
    else:raise ValueError('unknown provider')
    return results
def rank(items,query,limit=5):
    q=tokens(query)
    if not q:return []
    def score(x):
        name=tokens(x['name']);tags=tokens(' '.join(x['tags']));desc=tokens(x['description'])
        # Require all query tokens in identity/tag fields; do not promote a
        # description-only mention or one-word match to a concrete model.
        def aliases(xs):
            return xs|({'wood'} if 'wooden' in xs else set())
        name,tags=aliases(name),aliases(tags)
        if not q.issubset(name|tags):return 0
        return 5*len(q&name)+3*len(q&tags)+len(q&desc)
    return sorted([x for x in items if score(x)>0],key=lambda x:(-score(x),x['id']))[:limit]
def main():
    catalogs={};errors={}
    for provider in PROVIDERS:
        try:catalogs[provider]=normalize(provider,fetch(provider))
        except (requests.RequestException,ValueError,KeyError,TypeError,AssertionError) as e:errors[provider]=type(e).__name__
    queries=['container ship','wind turbine','excavator','wood chair','human figure']
    report={'schema':'coringa.asset3d.discovery.v1','publish':False,'downloads':0,'commercial_clearance':'pending','counts':{k:len(v) for k,v in catalogs.items()},'errors':errors,'sources':{'tevy':'https://tevy.dev/docs','polyhaven':'https://polyhaven.com/our-api'},'queries':{q:{p:rank(items,q) for p,items in catalogs.items()} for q in queries}}
    root=Path('qa_asset3d_discovery');root.mkdir(exist_ok=True);(root/'discovery.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    assert len(catalogs)==2 and all(catalogs.values()),'ASSET-DISCOVERY-PROVIDER-FAIL'
    assert any(x['id']=='container-ship' for x in report['queries']['container ship']['tevy'])
    assert any(x['id']=='wind-turbine' for x in report['queries']['wind turbine']['tevy'])
    assert report['queries']['wood chair']['polyhaven']
    assert not any(x['id']=='island_tree_01' for x in report['queries']['wind turbine']['polyhaven'])
    assert not any(x['id']=='anthill' for x in report['queries']['wood chair']['tevy'])
    print('ASSET DISCOVERY:',report['counts'])
if __name__=='__main__':main()
