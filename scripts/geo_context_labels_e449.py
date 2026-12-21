"""Select geographic orientation labels from versioned Natural Earth, not inferred event points."""
from __future__ import annotations
import functools, math, struct, zipfile
from pathlib import Path
from scripts import geo_temporal_e448 as G
DATA=G.ROOT/'benchmarks/e449/ne_50m_places.zip'
HASH='a6ebb4be4672de4cd2b94b04cdc9a1bd5a5cb684d28c0e75f535152e5f07a296'
SOURCE='https://www.naturalearthdata.com/downloads/50m-cultural-vectors/50m-populated-places/'
LICENSE='https://www.naturalearthdata.com/about/terms-of-use/'
@functools.lru_cache(maxsize=1)
def records():
    if G.sha(DATA)!=HASH:raise ValueError('E449_PLACES_HASH')
    with zipfile.ZipFile(DATA) as z:
        b=z.read('ne_50m_populated_places_simple.dbf')
    count,header,length=struct.unpack_from('<IHH',b,4);fields=[]
    for i in range(32,header-1,32):
        v=b[i:i+32];fields.append((v[:11].split(b'\0')[0].decode(),v[16]))
    if header+count*length>len(b) or sum(n for _,n in fields)!=length-1:raise ValueError('E449_PLACES_DBF')
    rows=[]
    for i in range(count):
        rec=b[header+i*length:header+(i+1)*length]
        if rec[0:1]!=b' ':continue
        d={};j=1
        for k,n in fields:d[k]=rec[j:j+n].decode('utf8',errors='strict').strip();j+=n
        if not d['name']:continue
        lon,lat=float(d['longitude']),float(d['latitude'])
        if -180<=lon<=180 and -85<=lat<=85:
            rows.append((d['name'],lon,lat,int(d['pop_max']),int(d['scalerank']),int(d['adm0cap']),d['ne_id']))
    return tuple(rows)
def select(src,limit=4):
    """Context only. Rank prominent places in safe area and spread their anchors;
    renderer still handles collision on the current camera projection.
    No place is selected because it is supposedly affected by the phenomenon.
    """
    G.check_extent(src['bbox']);x0,y0,x1,y1=src['bbox']; candidates=[]
    for name,lon,lat,pop,rank,cap,ne_id in records():
        if len(name)>36:continue
        x,y=G.merc(lon,lat);u=(x-x0)/(x1-x0);v=(y1-y)/(y1-y0)
        if .17<=u<=.83 and .29<=v<=.72:
            candidates.append((-cap,rank,-pop,name,lon,lat,u,v,ne_id))
    selected=[];anchors=[]
    for _,rank,pop,name,lon,lat,u,v,ne_id in sorted(candidates):
        if any(math.hypot((u-a)*G.W,(v-b)*G.H)<240 for a,b in anchors):continue
        selected.append({'label':name,'lonlat':[lon,lat],'source':SOURCE,'source_sha256':HASH,'source_id':ne_id,'role':'REFERENCE_ONLY','license_url':LICENSE});anchors.append((u,v))
        if len(selected)>=max(0,min(4,int(limit))):break
    return selected if limit>0 else []

def validate_reference_labels(src):
    # Only validate labels claiming this exact data set; fact-specific labels from
    # a different reviewed source continue through the source marker contract.
    rows={r[-1]:r for r in records()} if any(x.get('source')==SOURCE for x in src.get('context_labels',[])) else {}
    for x in src.get('context_labels',[]):
        if x.get('source')!=SOURCE:continue
        r=rows.get(x.get('source_id'))
        if (not r or x.get('label')!=r[0] or x.get('lonlat')!=list(r[1:3]) or x.get('source_sha256')!=HASH or x.get('role')!='REFERENCE_ONLY' or x.get('license_url')!=LICENSE):raise ValueError('E449_PLACES_BINDING')
