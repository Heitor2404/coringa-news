"""Lossless pixel subdivisions for MapLibre image sources spanning the date line.

Use the registered Mercator raster, never a new geographic dataset. Preserve
source attribution and original SHA in every derived tile receipt.
"""
import math
from pathlib import Path
from PIL import Image
from . import plano as A

def subdividir(raster, public_raster, *, force=False):
    from .ponte_mapa_atlas import sha256
    m=A.raster_info(raster['nome'])
    src=A.RASTER_DIR/(m.get('arquivo') or raster['nome']+'.jpg')
    if sha256(src)!=m['sha256']:raise ValueError('E409-RASTER-SHA')
    west,south,east,north=m['bbox']
    if not force and east-west<180 and -180<=west<east<=180:
        return [raster],[]
    destdir=Path(public_raster);destdir.mkdir(parents=True,exist_ok=True)
    cuts=[west]+[float(x) for x in range(-360,721,60) if west<x<east]+[east]
    tiles=[];records=[]
    with Image.open(src) as im:
        for a,b in zip(cuts,cuts[1:]):
            i=round((a-west)/(east-west)*im.width);j=round((b-west)/(east-west)*im.width)
            if j<=i:raise ValueError('E409-RASTER-TILE')
            aa=west+i/im.width*(east-west);bb=west+j/im.width*(east-west)
            wrap=360*math.floor(((aa+bb)/2+180)/360)
            name=raster['nome']+'_e409_'+str(i)
            dest=destdir/(name+'.png')
            tile=im.crop((i,0,j,im.height)).convert('RGB')
            tile.save(dest)
            tiles.append({**raster,'nome':name,'src':'_formato/raster/'+dest.name,
                          'cantos':[[aa-wrap,north],[bb-wrap,north],[bb-wrap,south],[aa-wrap,south]]})
            records.append({'source_sha256':m['sha256'],'tile_sha256':sha256(dest),
                            'columns':[i,j],'bbox':[aa,south,bb,north],'source_name':raster['nome']})
    return tiles,records
