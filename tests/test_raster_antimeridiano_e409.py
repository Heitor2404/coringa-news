import importlib
from PIL import Image
from src.v4.formatos import raster_antimeridiano_e409 as R, ponte_mapa_atlas as B

def test_split_registered_wide_raster_no_pixels_lost(tmp_path,monkeypatch):
    source=tmp_path/'s.png'
    im=Image.new('RGB',(240,12));im.putdata([(x%256,y,17) for y in range(12) for x in range(240)]);im.save(source)
    monkeypatch.setattr(R.A,'RASTER_DIR',tmp_path)
    monkeypatch.setattr(R.A,'raster_info',lambda name:{'arquivo':'s.png','bbox':[60,-85,300,85],'sha256':B.sha256(source)})
    r={'nome':'s','src':'old','dataset':'ne2_raster','atribuicao':'Natural Earth'}
    tiles,proof=R.subdividir(r,tmp_path/'out')
    assert len(tiles)==4 and [p['columns'] for p in proof]==[[0,60],[60,120],[120,180],[180,240]]
    joined=Image.new('RGB',im.size)
    for t,p in zip(tiles,proof):
        path=tmp_path/'out'/t['src'].split('/')[-1]
        assert B.sha256(path)==p['tile_sha256'] and p['source_sha256']==B.sha256(source)
        assert t['dataset']==r['dataset'] and t['atribuicao']==r['atribuicao']
        assert all(-180<=x<=180 for x,y in t['cantos'])
        with Image.open(path) as img:joined.paste(img,(p['columns'][0],0))
    assert joined.tobytes()==im.tobytes()
