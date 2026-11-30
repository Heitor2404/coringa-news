from pathlib import Path
import json
from scripts.asset3d_e397e import read_catalog
from scripts.asset3d_cache_replay import restore
if __name__=='__main__':
    root=Path('qa_spatial_e397k');root.mkdir(exist_ok=True)
    r=restore(next(r for r in read_catalog() if r['id']=='ship'),Path('motor4/public/e397f'))
    (root/'acquisition.json').write_text(json.dumps(r,indent=2))
