"""Private native Aral geographic sequence from the already acquired artifact."""
import hashlib,json,math,os,subprocess
from pathlib import Path
from io import BytesIO
from PIL import Image
import numpy as np
from src.v4.formatos import plano as A, ponte_mapa_atlas as B
from scripts import qa_documentario_geografia_e219 as G
from scripts.qa_e409_wide_source_pixels import expected,score

ROOT=Path('stage_documental/e409-aral-rivers')
OUT=Path('stage_documental/e409-aral-native')
NAMES=('Amu Dária','Sir Dária')
EXPECTED='ae3825d17dd564ecb93ab4326997666b9b09c5ce81ed1a3493b1c927b67c3df1'

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def geometry():
    receipt=json.loads((ROOT/'receipt.json').read_text())
    if sha(ROOT/'rivers.geojson')!=EXPECTED or receipt['extracted_sha256']!=EXPECTED or receipt['publish'] is not False:
        raise ValueError('E409-ARAL-ARTIFACT-SHA')
    if receipt['license']!='Natural Earth public domain' or receipt['feature_counts']!={'Amu Dária':1,'Sir Dária':2}:
        raise ValueError('E409-ARAL-ARTIFACT-SOURCE')
    g=json.loads(Path('motor4/formatos/dados/mundo.topo.json').read_text())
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

def frame(path,t):
    raw=subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(path),'-frames:v','1','-f','image2pipe','-vcodec','png','pipe:1'],timeout=40)
    return Image.open(BytesIO(raw)).convert('RGB')

def cyan(im):
    x=np.asarray(im,dtype=np.int16)
    return (x[:,:,2]>215)&(x[:,:,1]>180)&(x[:,:,0]<120)&(x[:,:,2]-x[:,:,0]>110)

def main():
    if os.environ.get('GITHUB_REF')!='refs/heads/chatgpt-e409-integracao-20261214':raise ValueError('E409-SCOPE')
    OUT.mkdir(parents=True,exist_ok=True)
    g,groups=geometry()
    pts=[p for v in groups.values() for p in v]
    bounds=[min(p[0] for p in pts)-.6,min(p[1] for p in pts)-.6,max(p[0] for p in pts)+.6,max(p[1] for p in pts)+.6]
    print('E409 ARAL RIVER BOUNDS '+json.dumps(bounds),flush=True)
    # Two distinct lessons, each revealing real lines without water-flow simulation.
    span=5.;spec={'raster':'ne2_mundo'}
    ch={'title':'Rios do Mar de Aral','atlas':{'label':'Mar de Aral','lonlat':[60,45],'raster':spec['raster'],'roi':bounds}}
    p=G.mapplan(ch,span)
    p['rotulos']=[]
    # The central point is historical context; named river labels use observed vertices.
    for i,name in enumerate(NAMES):
        target=(60.8,41.5) if i==0 else (66.5,43.5)
        q=min(groups[name],key=lambda v:(v[0]-target[0])**2+(v[1]-target[1])**2)
        p['rotulos'].append({'nome':name,'lonlat':q[:2],'t0':1.1+i*1.5,'t1':span,'estilo':'ponto'})
    B.verificar_plano(p,0,span)
    proof=B.preparar(p,0,span,OUT,G.PUBLIC,documentary_layout=True)
    props=json.loads((OUT/'props_atlas_formato.json').read_text())
    props['geo']=g
    props['e409_river_reveals']=[{'nome':name,'t0':.65+i*1.5,'t1':span+.3} for i,name in enumerate(NAMES)]
    # Not the original bridge receipt: the props gained a new verified line source.
    B.jwrite(OUT/'river_props.json',props)
    clip=OUT/'rivers.mp4'
    subprocess.run(['npx','--no-install','remotion','render','remotion/src/index.ts','Formato',str(clip.resolve()),
      '--props='+str((OUT/'river_props.json').resolve()),'--frames=0-149','--codec=h264','--crf=22','--concurrency=1','--public-dir=remotion/public','--log=error'],cwd='motor4',check=True,timeout=420)
    from scripts.qa_e409_native_wide_panel import verify
    # Whole video decodes; sample a central region that contains the rivers.
    box=[100,350,980,1500]
    check=verify(clip,{'safe_slot':box},OUT)
    cam=A.camera_em(p['palco'],.2);ws=512*2**cam['zoom']
    pixq={'safe_slot':box,'center_merc':[cam['fx']+((box[0]+box[2])/2-cam['ancora'][0])/ws,
      cam['fy']+((box[1]+box[3])/2-cam['ancora'][1])/ws],'zoom':cam['zoom']}
    source=score(frame(clip,.2).crop(tuple(box)),expected(spec,pixq))
    # Test actual line-color pixels near independently projected source vertices.
    actual=cyan(frame(clip,4.6))
    before=cyan(frame(clip,.2))
    c=A.camera_em(p['palco'],4.6)
    rows=[]
    for name,points in groups.items():
        tested=matched=0
        for q in points[::max(1,len(points)//120)]:
            x,y=map(round,A.projetar(c,*q[:2]))
            if not 12<x<1068 or not 12<y<1908:continue
            tested+=1
            if actual[y-7:y+8,x-7:x+8].any():matched+=1
        rows.append({'name':name,'tested':tested,'matched':matched,'ratio':matched/max(1,tested)})
    if not source['pass'] or any(r['tested']<10 or r['ratio']<.65 for r in rows) or int(actual.sum())<int(before.sum())+400:
        raise ValueError('E409-ARAL-PIXELS '+json.dumps({'source':source,'lines':rows,'before':int(before.sum()),'after':int(actual.sum())}))
    result={'status':'PRIVATE_NATIVE_RIVER_PROOF','publish':False,'coverage_credit':False,'canonical_receipt':False,
            'source_sha256':EXPECTED,'geometry_bounds':bounds,'source_pixels':source,'line_pixels':rows,**check}
    B.jwrite(OUT/'summary.json',result);print('E409 ARAL NATIVE '+json.dumps(result),flush=True)
if __name__=='__main__':main()
