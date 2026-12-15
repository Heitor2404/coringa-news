"""Check actual MapLibre geographic pixels against authenticated source.

A nonblack background, graticule and labels alone do not prove raster
visibility. Compare a pre-label still to the source projected in the
same Mercator viewport. Test antimeridian-safe source tiles only when
the original fails; never give either diagnostic coverage credit.
"""
import json, math, os, subprocess
from pathlib import Path
import numpy as np
from PIL import Image
from src.v4.formatos import plano as A, ponte_mapa_atlas as B
from scripts.qa_e409_native_wide_panel import prepare, REG, PUBLIC

OUT=Path('stage_documental/e409-wide-raster')
def expected(spec,q):
    m=A.raster_info(spec['raster'])
    src=A.RASTER_DIR/(m.get('arquivo') or spec['raster']+'.jpg')
    if B.sha256(src)!=m['sha256']:raise ValueError('E409-RASTER-SHA')
    w,s,e,n=m['bbox'];bx0,by0=A.merc(w,n);bx1,by1=A.merc(e,s)
    l,t,r,b=q['safe_slot'];cx,cy=q['center_merc'];ws=512*2**q['zoom']
    with Image.open(src) as im:
        ix=lambda x:(x-bx0)/(bx1-bx0)*im.width
        iy=lambda y:(y-by0)/(by1-by0)*im.height
        ext=(ix(cx-(r-l)/2/ws),iy(cy-(b-t)/2/ws),
             ix(cx+(r-l)/2/ws),iy(cy+(b-t)/2/ws))
        if ext[0]<0 or ext[1]<0 or ext[2]>im.width or ext[3]>im.height:raise ValueError('E409-RASTER-EXTENT')
        return im.convert('RGB').transform((r-l,b-t),Image.Transform.EXTENT,ext,resample=Image.Resampling.BILINEAR)

def source_tiles(spec,props):
    """Exact pixel subdivision of registered Mercator raster; no new data."""
    m=A.raster_info(spec['raster']);src=A.RASTER_DIR/(m.get('arquivo') or spec['raster']+'.jpg')
    if B.sha256(src)!=m['sha256']:raise ValueError('E409-RASTER-SHA')
    west,south,east,north=m['bbox'];r=props['rasters'][0]
    cuts=[west]+[float(x) for x in range(-360,721,60) if west<x<east]+[east]
    tiles=[];records=[]
    with Image.open(src) as im:
        for a,b in zip(cuts,cuts[1:]):
            i=round((a-west)/(east-west)*im.width);j=round((b-west)/(east-west)*im.width)
            if j<=i:raise ValueError('E409-RASTER-TILE')
            # Geographic edges derive from the actual integer crop, not rounded degrees.
            aa=west+i/im.width*(east-west);bb=west+j/im.width*(east-west)
            wrap=360*math.floor(((aa+bb)/2+180)/360)
            name=spec['raster']+'_e409_'+str(i)
            dest=PUBLIC/(name+'.png')
            im.crop((i,0,j,im.height)).convert('RGB').save(dest)
            tiles.append({**r,'nome':name,'src':'_formato/raster/'+dest.name,
                          'cantos':[[aa-wrap,north],[bb-wrap,north],[bb-wrap,south],[aa-wrap,south]]})
            records.append({'source_sha256':m['sha256'],'tile_sha256':B.sha256(dest),'columns':[i,j],'bbox':[aa,south,bb,north]})
    props['rasters']=tiles
    return records

def score(actual,ref):
    # Blur by downsampling to tolerate borders, raster filtering and labels
    # (the still is before any marker). Evaluate spatial texture separately
    # from color so a uniform ocean-colored placeholder cannot pass.
    a=np.asarray(actual.resize((40,40),Image.Resampling.BOX),dtype=float)
    e=np.asarray(ref.resize((40,40),Image.Resampling.BOX),dtype=float)
    ac=a-a.mean(axis=(0,1));ec=e-e.mean(axis=(0,1))
    norm=float(np.linalg.norm(ac)*np.linalg.norm(ec))
    corr=float((ac*ec).sum()/norm) if norm>1e-9 else 0.
    mae=float(np.abs(a-e).mean())
    refstd=float(ec.std());actualstd=float(ac.std())
    ratio=actualstd/max(refstd,1e-9)
    return {'mae':round(mae,3),'texture_correlation':round(corr,4),'reference_texture_std':round(refstd,3),
            'actual_texture_std':round(actualstd,3),'texture_ratio':round(ratio,3),
            'pass':bool(refstd>=4 and mae<=24 and corr>=.65 and .45<=ratio<=1.8)}

def still(props,dest,q,ref):
    B.jwrite(dest/'props.json',props)
    shot=dest/'frame.png'
    subprocess.run(['npx','--no-install','remotion','still','remotion/src/index.ts','Formato',str(shot.resolve()),
      '--props='+str((dest/'props.json').resolve()),'--frame=6','--public-dir=remotion/public','--log=error'],
      cwd='motor4',check=True,timeout=180)
    with Image.open(shot) as im:
        if im.size!=(1080,1920):raise ValueError('E409-RASTER-STILL-SIZE')
        return score(im.convert('RGB').crop(tuple(q['safe_slot'])),ref)

def main():
    if os.environ.get('GITHUB_REF')!='refs/heads/chatgpt-e409-integracao-20261214':raise ValueError('E409-BRANCH')
    OUT.mkdir(parents=True,exist_ok=True)
    rows=[]
    for s in json.loads(REG.read_text())['cases']:
        if len(s['points'])<2:continue
        dest=OUT/s['id'];dest.mkdir(exist_ok=True)
        q=prepare(s,dest)
        ref=expected(s,q);ref.save(dest/'reference.png')
        props=json.loads((dest/'props.json').read_text())
        row={'id':s['id'],'publish':False,'coverage_credit':False,'canonical_receipt':False,'geometry':q,'variants':[]}
        for kind in ('original','tiles'):
            folder=dest/kind;folder.mkdir(exist_ok=True)
            try:
                records=source_tiles(s,props) if kind=='tiles' else []
                result=still(props,folder,q,ref)
                row['variants'].append({'kind':kind,'result':result,'tiles':records})
                if result['pass']:row['source_pixel_pass']=kind;break
            except (ValueError,OSError,subprocess.SubprocessError) as exc:
                row['variants'].append({'kind':kind,'error':str(exc)[:300]})
        rows.append(row)
        B.jwrite(OUT/'summary.json',{'publish':False,'coverage_credit':False,'canonical_receipt':False,'proofs':rows})
        print('E409 SOURCE PIXELS '+json.dumps(row),flush=True)
    if len(rows)!=2 or any(not x.get('source_pixel_pass') for x in rows):raise SystemExit(1)
if __name__=='__main__':main()
