"""Exact, private, persistent cartography. No origin acquisition or new render."""
import os,tempfile,json
from pathlib import Path
from src.v4.formatos import geometria_registrada_e426 as G
from src.v4.formatos import ponte_mapa_atlas as B

FILES=('mapa.mp4','comprovante_atlas.json','props_atlas_formato.json')
def verify_registered(n,m,store):
    r=G.match(n,m)
    if r is None:raise ValueError('E436_UNREGISTERED')
    d=G.resolve(n,m,store)
    if d['expected_sha256']!=r['archive']['video_sha256']:
        raise ValueError('E436_PINNED_VIDEO')
    pp=Path(d['atlas_proof']).parent/'props_atlas_formato.json'
    if not pp.is_file() or pp.is_symlink() or B.sha256(pp)!=json.loads(Path(d['atlas_proof']).read_text())['props_sha256']:
        raise ValueError('E436_PINNED_PROPS')
    return d

def transport(tag):
    from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,C
    from scripts.retomar_lancamento_e406 import localizar_por_tag
    client=LeituraExata()
    meta=client.get('/repos/'+C.REPO)
    if meta.get('private') is not True or meta.get('id')!=1454059520:
        raise ValueError('E436_PRIVATE_VAULT')
    return TransporteHistorico(client,localizar_por_tag(client,tag,paginas=10),tag)

def recover(n,m,store,*,open_archive=transport):
    r=G.match(n,m)
    if r is None:return None
    root=Path(store)
    if root.is_absolute() or '..' in root.parts or not root.parts or root.parts[0]!='stage_atlas' or not root.resolve().is_relative_to(Path('stage_atlas').resolve()):
        raise ValueError('E436_STORE_SCOPE')
    dest=root/r['key']
    if dest.exists():
        # Existing conflicts are errors, not a reason to overwrite an asset.
        return verify_registered(n,m,root)
    root.mkdir(parents=True,exist_ok=True)
    t=open_archive(r['archive']['tag'])
    if any(not t.existe(k) for k in FILES):raise ValueError('E436_ARCHIVE_INCOMPLETE')
    with tempfile.TemporaryDirectory(prefix='.restore-',dir=root) as tmp:
        # Python 3.12+ returns absolute mkdtemp paths even for relative dir.
        # The canonical bridge deliberately rejects absolute staging paths.
        stage=Path(os.path.relpath(tmp));d=stage/r['key'];d.mkdir()
        for k in FILES:t.baixar(k,d/k)
        verify_registered(n,m,stage)
        os.rename(d,dest)
    return verify_registered(n,m,root)

def obligation():
    r=json.loads(G.REGISTRY.read_text())['entries'][0]
    return {'necessidade':'territorio','id':r['need'],'fatos':r['facts'],'mostrar':r['show']},{'case_id':r['case'],'objective':'localizacao'}

if __name__=='__main__':
    import sys
    n,m=obligation()
    if sys.argv[1]=='verify':d=verify_registered(n,m,sys.argv[2])
    elif sys.argv[1]=='recover':d=recover(n,m,sys.argv[2])
    else:raise ValueError('E436_COMMAND')
    print('E436_REGISTERED_REUSE',json.dumps(d,ensure_ascii=False),flush=True)
