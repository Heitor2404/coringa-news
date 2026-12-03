"""E397D: restricted experimental ingestion, no automatic promotion."""
import hashlib,json,os,re,struct
from pathlib import Path
from urllib.parse import urlparse
import requests
from PIL import Image,ImageStat
import base64
ROOT=Path('qa_spatial_e397d')
PUBLIC=Path('motor4/public/e397d')
MODELS={'ship':('container-ship','v1'),'wind':('wind-turbine','v2')}
def get(url,cap):
    with requests.get(url,stream=True,timeout=(10,40),allow_redirects=True) as r:
        r.raise_for_status()
        assert urlparse(r.url).scheme=='https' and urlparse(r.url).hostname=='tevy.dev','unexpected download host'
        chunks=[];n=0
        for chunk in r.iter_content(65536):
            n+=len(chunk)
            if n>cap:raise ValueError('E397D-DOWNLOAD-BUDGET')
            chunks.append(chunk)
        return b''.join(chunks)
def acquire():
    kind=os.environ['MAP_CASE'];slug,version=MODELS[kind]
    page=f'https://tevy.dev/models/{slug}'
    meta_url=page+'.json';url=f'{page}/{version}/lod0.glb'
    ROOT.mkdir(exist_ok=True);PUBLIC.mkdir(parents=True,exist_ok=True)
    rawmeta=get(meta_url,1_500_000);meta=json.loads(rawmeta)
    raw=get(url,20_000_000);sha=hashlib.sha256(raw).hexdigest()
    # Provider metadata must contain exact byte digest; pinned URL plus observed digest
    # are retained. If metadata format changes, fail closed, do not promote/download another model.
    assert sha.lower() in rawmeta.decode('utf-8').lower(),'E397D-SHA-NOT-IN-PROVIDER-METADATA'
    assert len(raw)>=20 and raw[:4]==b'glTF','E397D-NOT-GLB'
    _,glbversion,length=struct.unpack_from('<4sII',raw)
    n,typ=struct.unpack_from('<II',raw,12)
    assert glbversion==2 and length==len(raw) and typ==0x4e4f534a and 20+n<=len(raw)
    doc=json.loads(raw[20:20+n])
    for key in ('buffers','images'):
        for item in doc.get(key,[]):
            uri=item.get('uri','')
            assert not uri or uri.startswith('data:'),'E397D-EXTERNAL-URI'
    assert doc.get('meshes') and len(doc.get('nodes',[]))<10000
    (PUBLIC/(kind+'.glb')).write_bytes(raw)
    (ROOT/'asset.json').write_text(json.dumps({'candidate_only':True,'publish':False,'source_page':page,'metadata_url':meta_url,'download_url':url,'version':version,'license_declared':'CC0-1.0','license_evidence':page,'commercial_clearance':'pending provenance review','sha256':sha,'provider_hash_matched':True,'bytes':len(raw),'extensions':doc.get('extensionsUsed',[]),'nodes':[n.get('name','') for n in doc['nodes']],'provider_metadata':meta},indent=2))
def review():
    from src.v3 import previa_telegram as T
    chat,_=T.chat_autorizado()
    receipts=[]
    # Check both images before sending either. Ignore title, footer and the dark contact shadow.
    for look in ('original','clay'):
        with Image.open(ROOT/(look+'.png')) as im:
            crop=im.convert('RGB').crop((30,215,690,1060))
            pixels=list(crop.getdata())
            visible=sum(1 for r,g,b in pixels if max(r,g,b)>105 and (r+g+b)>260)
            assert visible>2000,('E397D-NO-VISIBLE-MODEL',look,visible)
    for look in ('original','clay'):
        f=ROOT/(look+'.png')
        with Image.open(f) as im:
            im=im.convert('RGB')
            assert im.size==(720,1280) and max(ImageStat.Stat(im).stddev)>10
            jpg=ROOT/(look+'.jpg');im.save(jpg,quality=90)
        (ROOT/(look+'.base64.json')).write_text(json.dumps({'encoding':'base64','mime':'image/jpeg','content':base64.b64encode(jpg.read_bytes()).decode()}))
        r=T._api('sendPhoto',{'chat_id':chat,'caption':'E397D · '+os.environ['MAP_CASE']+' · '+look+' · quadro de prova privado, sem publicação'},('photo',jpg))
        assert isinstance(r,dict) and r.get('message_id') and r.get('photo'),'E397D-DELIVERY'
        receipts.append({'look':look,'message_id':r['message_id'],'sha256':hashlib.sha256(jpg.read_bytes()).hexdigest()})
        (ROOT/'delivery.json').write_text(json.dumps({'publish':False,'complete':len(receipts)==2,'items':receipts},indent=2))
if __name__=='__main__':
    import sys
    {'acquire':acquire,'review':review}[sys.argv[1]]()
