"""E449 registered geographic context: actual NASA Blue Marble, not event imagery.

A WMS image is accepted only for the identical EPSG:3857 extent as the scientific
field. Keep original bytes, source and license, with immutable local caching.
This is a static reference map, not proof of the date or of an event.
"""
from __future__ import annotations
import hashlib, os, tempfile, urllib.parse, urllib.request, zipfile
from pathlib import Path
from PIL import Image, ImageEnhance
from scripts import geo_temporal_e448 as G
HOST='gibs.earthdata.nasa.gov'
PATH='/wms/epsg3857/best/wms.cgi'
LAYER='BlueMarble_ShadedRelief_Bathymetry'
SIZE=[1620,2880]
MAX_BYTES=25*1024*1024
SOURCE='https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/topography-bathymetry-maps/'
LICENSE='https://nasa-gibs.github.io/gibs-api-docs/#data-use-guidance-and-acknowledgements'
CREDIT='NASA GIBS · Blue Marble / Natural Earth'
SCHEMA='coringa.geo.basemap.e449.v1'
def request_url(bbox):
    G.check_extent(bbox)
    return f'https://{HOST}{PATH}?'+urllib.parse.urlencode({'SERVICE':'WMS','REQUEST':'GetMap','VERSION':'1.1.1','LAYERS':LAYER,'STYLES':'','SRS':'EPSG:3857','BBOX':','.join(f'{x:.5f}' for x in bbox),'WIDTH':str(SIZE[0]),'HEIGHT':str(SIZE[1]),'FORMAT':'image/jpeg','TRANSPARENT':'FALSE'})
def spec(bbox):
    return {'schema':SCHEMA,'provider':'NASA_GIBS','kind':'STATIC_REFERENCE_ONLY','scope':'Relevo sombreado e batimetria de referência; não representa o instante do fenômeno.','source_url':SOURCE,'license':'NASA_ESDIS_OPEN_DATA','license_url':LICENSE,'credit':CREDIT,'crs':'EPSG:3857','bbox':bbox,'size':SIZE,'layer':LAYER,'url':request_url(bbox),'path':'raw/background.jpg'}
def validate(root,src):
    if 'background' not in src:return None
    b=src['background']
    if not isinstance(b,dict):raise ValueError('E449_BASEMAP_SCHEMA')
    target=spec(src['bbox'])
    if any(b.get(k)!=v for k,v in target.items()):raise ValueError('E449_BASEMAP_REGISTRATION')
    p=G.bound(root,b)
    if p.stat().st_size>MAX_BYTES:raise ValueError('E449_BASEMAP_BYTES')
    with Image.open(p) as im:
        if im.format!='JPEG' or list(im.size)!=SIZE or im.mode!='RGB':raise ValueError('E449_BASEMAP_RASTER')
        im.verify()
    return p

def load(root,src):
    p=validate(root,src)
    if p is None:raise ValueError('E449_BASEMAP_MISSING')
    with Image.open(p) as im:
        base=im.resize((G.W,G.H),Image.Resampling.LANCZOS).convert('RGB')
    # Grading only the background, never the scientific WMS field.
    base=ImageEnhance.Color(base).enhance(.72)
    base=ImageEnhance.Brightness(base).enhance(.80)
    return base,src['background']['sha256']

def credit(src):return CREDIT if 'background' in src else 'Natural Earth'
def source_download(url):
    # URL is generated from a fixed known WMS endpoint and the validated bounds.
    req=urllib.request.Request(url,headers={'User-Agent':'CoringaExplica/1.0 source-provenance'})
    with urllib.request.urlopen(req,timeout=75) as r:return r.read(MAX_BYTES+1)
def _check_bytes(data):
    if not isinstance(data,bytes) or not data.startswith(b'\xff\xd8\xff') or len(data)>MAX_BYTES:raise ValueError('E449_BASEMAP_RESPONSE')
    from io import BytesIO
    with Image.open(BytesIO(data)) as im:
        if im.format!='JPEG' or list(im.size)!=SIZE or im.mode!='RGB':raise ValueError('E449_BASEMAP_RASTER')
        im.verify()
    return data

def _atomic(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data)
        os.replace(tmp,path)
    finally:Path(tmp).unlink(missing_ok=True)
def prepare_background(src,out,cache,*,fetch=source_download):
    """Fetch/cache genuine reference image once per exact region; science bytes untouched."""
    b=spec(src['bbox']);cache=Path(cache)/'e449-basemaps';out=Path(out)
    key=hashlib.sha256(b['url'].encode()).hexdigest();receipt=cache/(key+'.json');data=None
    if receipt.is_file():
        r=G.read(receipt);digest=r.get('sha256','')
        if r.get('url')==b['url'] and G.HEX.fullmatch(digest):
            p=cache/(digest+'.jpg')
            if p.is_file() and G.sha(p)==digest:data=_check_bytes(p.read_bytes())
    if data is None:
        data=_check_bytes(fetch(b['url']));digest=hashlib.sha256(data).hexdigest()
        _atomic(cache/(digest+'.jpg'),data)
        _atomic(receipt,G.raw({'url':b['url'],'sha256':digest}))
    b['sha256']=hashlib.sha256(data).hexdigest();_atomic(G.safe(out,b['path']),data)
    src['background']=b;validate(out,src);return b

def obtain(src,out,fixtures=None):
    """Rehydrate a registered background from exact fixture/download bytes."""
    if 'background' not in src:return
    b=src['background'];target=spec(src['bbox'])
    if not isinstance(b,dict) or any(b.get(k)!=v for k,v in target.items()) or not G.HEX.fullmatch(str(b.get('sha256',''))):raise ValueError('E449_BASEMAP_REGISTRATION')
    dst=G.safe(out,b['path'])
    if dst.is_file() and G.sha(dst)==b['sha256']:
        validate(out,src);return
    if fixtures:
        with zipfile.ZipFile(fixtures) as z:
            fi=z.getinfo(b['fixture'])
            if fi.file_size>MAX_BYTES:raise ValueError('E449_BASEMAP_BYTES')
            data=z.read(fi)
    else:data=source_download(b['url'])
    if hashlib.sha256(data).hexdigest()!=b['sha256']:raise ValueError('E449_BASEMAP_HASH')
    _atomic(dst,_check_bytes(data));validate(out,src)
