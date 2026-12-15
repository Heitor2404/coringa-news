"""Acquire only named public-domain river geometry, not footage or AI."""
import hashlib,json,math,re,unicodedata
from pathlib import Path
from urllib.request import urlopen,Request

SOURCE='https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_10m_rivers_lake_centerlines.geojson'
OUT=Path('stage_documental/e409-aral-rivers')
NAMES={'amu darya':'Amu Dária','amudarya':'Amu Dária','amou daria':'Amu Dária','amudar ya':'Amu Dária',
       'syr darya':'Sir Dária','syrdarya':'Sir Dária','syrdar ya':'Sir Dária','syr daria':'Sir Dária'}
def norm(x):
    return ' '.join(re.findall(r'[a-z]+',unicodedata.normalize('NFKD',str(x or '')).encode('ascii','ignore').decode().lower()))

def extract(data):
    if data.get('type')!='FeatureCollection':raise ValueError('E409-GEO-FORMAT')
    groups={'Amu Dária':[],'Sir Dária':[]}
    for f in data['features']:
        p=f['properties']
        match={NAMES[norm(p.get(k))] for k in ('name','name_en','name_alt','name_pt','label') if norm(p.get(k)) in NAMES}
        if len(match)!=1:continue
        name=next(iter(match));g=f['geometry']
        if g['type']=='LineString':lines=[g['coordinates']]
        elif g['type']=='MultiLineString':lines=g['coordinates']
        else:raise ValueError('E409-GEO-TYPE')
        for line in lines:
            if len(line)<2 or any(len(pt)<2 or not all(type(v) in (int,float) and math.isfinite(v) for v in pt[:2]) or not (50<=pt[0]<=83 and 31<=pt[1]<=50) for pt in line):
                raise ValueError('E409-GEO-REGION')
        groups[name].append({'type':'Feature','geometry':g,'properties':{'name_pt':name,'source_name':p.get('name'),'source_id':p.get('ne_id')}})
    if any(not x for x in groups.values()):raise ValueError('E409-GEO-MISSING: '+str({k:len(v) for k,v in groups.items()}))
    return groups

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    with urlopen(Request(SOURCE,headers={'User-Agent':'Coringa-Geo-Source/1.0'}),timeout=40) as r:
        raw=r.read(20_000_001)
    if len(raw)>20_000_000:raise ValueError('E409-GEO-SIZE')
    groups=extract(json.loads(raw))
    result={'type':'FeatureCollection','features':[f for items in groups.values() for f in items]}
    geo=OUT/'rivers.geojson'
    geo.write_text(json.dumps(result,ensure_ascii=False,separators=(',',':')))
    receipt={'source':SOURCE,'version':'v5.1.2','license':'Natural Earth public domain',
        'license_page':'https://www.naturalearthdata.com/about/terms-of-use/',
        'original_sha256':hashlib.sha256(raw).hexdigest(),'extracted_sha256':hashlib.sha256(geo.read_bytes()).hexdigest(),
        'source_bytes':len(raw),'feature_counts':{k:len(v) for k,v in groups.items()},
        'scope':'historical geographic context, not contemporary discharge or invented paths',
        'publish':False,'coverage_credit':False,'human_approval':'PENDING'}
    (OUT/'receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2))
    print('E409 ARAL RIVERS '+json.dumps(receipt,ensure_ascii=False),flush=True)
if __name__=='__main__':main()
