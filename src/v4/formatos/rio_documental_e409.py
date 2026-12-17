"""Authenticated named river context for the native documentary bridge.

Source geometry is read from a verified private artifact, never interpolated
between disconnected segments. This is context, not measured river flow.
"""
import hashlib,json,math
from pathlib import Path

NAMES=('Amu Dária','Sir Dária')
EXPECTED='ae3825d17dd564ecb93ab4326997666b9b09c5ce81ed1a3493b1c927b67c3df1'
SOURCE_SHA='bb854a900ecbd3b408df46d5e16e3e0f974ba55993f9d8b5c26e855273c0905a'
DESTINATION={'name':'Mar de Aral','lonlat':[60,45],'source':'https://eol.jsc.nasa.gov/Collections/EarthFromSpace/photoinfo.pl?PHOTO=STS085-711-78','scope':'historical_photo_center_not_current_shoreline'}

def destination_label(labels):
    if len(labels)!=3 or [r.get('nome') for r in labels[:2]]!=list(NAMES):return None
    r=labels[2]
    if r.get('nome')!=DESTINATION['name'] or r.get('lonlat')!=DESTINATION['lonlat'] or r.get('estilo')!='ponto' or not 2.8<=r.get('t0',-1)<=3.7 or r.get('t1')!=5.:return None
    return dict(DESTINATION)
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def geometry(root,geo_path):
    ROOT=Path(root)
    receipt=json.loads((ROOT/'receipt.json').read_text())
    if sha(ROOT/'rivers.geojson')!=EXPECTED or receipt['extracted_sha256']!=EXPECTED or receipt['publish'] is not False:
        raise ValueError('E409-ARAL-ARTIFACT-SHA')
    if receipt.get('original_sha256')!=SOURCE_SHA or receipt['license']!='Natural Earth public domain' or receipt['feature_counts']!={'Amu Dária':1,'Sir Dária':2}:
        raise ValueError('E409-ARAL-ARTIFACT-SOURCE')
    g=json.loads(Path(geo_path).read_text())
    topo=g['topo']; transform=topo.pop('transform',None)
    if transform:
        sx,sy=transform['scale'];tx,ty=transform['translate']
        for i,arc in enumerate(topo['arcs']):
            x=y=0; coords=[]
            for dx,dy in arc:
                x+=dx;y+=dy;coords.append([x*sx+tx,y*sy+ty])
            topo['arcs'][i]=coords
    features=json.loads((ROOT/'rivers.geojson').read_text())['features']
    geoms=[];groups={name:[] for name in NAMES}
    for f in features:
        name=f['properties']['name_pt'];gg=f['geometry']
        lines=[gg['coordinates']] if gg['type']=='LineString' else gg['coordinates']
        for line in lines:
            ids=[len(topo['arcs'])];topo['arcs'].append([p[:2] for p in line])
            geoms.append({'type':'LineString','arcs':ids,'properties':{'name':name}})
            groups[name].extend(line)
    topo['objects']['rios']={'type':'GeometryCollection','geometries':geoms}
    g['meta']['river_source']=receipt
    if any(len(v)<2 for v in groups.values()):raise ValueError('E409-ARAL-GEOMETRY')
    return g,groups


def aplicar(props,root,geo_path,*,span):
    if props.get('documentary_layout') is not True or props.get('e409_wide_panel') or props.get('rotas') or props.get('destaques') or len(props['palco'])!=1:
        raise ValueError('E409-RIVER-CANONICAL-SCOPE')
    g,groups=geometry(root,geo_path)
    labels=props.get('rotulos') or []
    target=destination_label(labels)
    if [r['nome'] for r in labels]!=list(NAMES) and not target:
        raise ValueError('E409-RIVER-CANONICAL-NAMES')
    for r in labels[:2]:
        if not any(r['lonlat']==q[:2] for q in groups[r['nome']]):
            raise ValueError('E409-RIVER-CANONICAL-VERTEX')
    if span!=5.:raise ValueError('E409-RIVER-CANONICAL-TIMING')
    props['geo']=g
    props['e409_river_reveals']=[{'nome':name,'t0':.65+i*1.5,'t1':span+.3} for i,name in enumerate(NAMES)]
    return {'schema':'E409_RIVER_SOURCE_V1','source_sha256':EXPECTED,
            'source_original_sha256':SOURCE_SHA,'names':list(NAMES),
            'geo_sha256':hashlib.sha256(json.dumps(g,sort_keys=True).encode()).hexdigest(),
            'scope':'historical geographic context','human_approval':'PENDING',**({'destination':target} if target else {})}
