"""Generate a licensed regional ATLAS base from the registered full-resolution TIFF."""
import hashlib
import json
import math
from pathlib import Path
from scripts import formatos_ne2 as NE


def regional(roi, source):
    from src.v4.formatos import plano as A
    meta = json.loads((A.RASTER_DIR/'ne2_mundo.json').read_text())
    with Path(source).open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=meta['fonte']['sha256']:
            raise ValueError('E430_NE2_HASH')
    # Derive the raster envelope from a wider view than either end of the shot.
    cam = A.camera_roi(roi,[0,0,1080,1920],6.3,.50)
    fx,fy = A.merc(*cam['foco'])
    w,s,e,n = A.tela_lonlat(dict(cam,fx=fx,fy=fy))
    bounds = [math.floor(w-1),math.floor(s-1),math.ceil(e+1),math.ceil(n+1)]
    if bounds[1]<-85 or bounds[3]>85 or bounds[2]-bounds[0]>55:
        raise ValueError('E430_REGIONAL_EXTENT')
    name = 'ne2_region_'+hashlib.sha256(json.dumps(bounds).encode()).hexdigest()[:12]
    NE.main(Path(source),name,*bounds,ppg_saida=50)
    return name
