"""Replay explicit private receipts, authenticate exact bytes against their manifests."""
import base64,hashlib,json,re,sys
from pathlib import Path
from src.v4.historico_aquisicao import summarize
from src.v4.politica_aquisicao import DOCUMENTARY_CAP
from scripts import qa_clean_compositor_e4022 as Q

def read_verified(folder,name):
    if not re.fullmatch(r'[a-z0-9-]{1,100}',folder):raise ValueError('E404-HISTORY-FOLDER')
    index=Q.read(folder,'index.json')
    if index['id']!=folder or index['publicar'] is not False:raise ValueError('E404-HISTORY-INDEX')
    rows=[r for r in index['arquivos'] if r['arquivo']==name]
    if len(rows)!=1:raise ValueError('E404-HISTORY-ENTRY')
    d=json.loads(Q.gh('api',f'repos/{Q.COFRE}/contents/revisoes/{folder}/{name}?ref=revisao-privada'))
    raw=base64.b64decode(d['content'])
    if d['encoding']!='base64' or len(raw)!=d['size'] or len(raw)!=rows[0]['bytes'] or hashlib.sha256(raw).hexdigest()!=rows[0]['sha256']:
        raise ValueError('E404-HISTORY-MANIFEST')
    return json.loads(raw)

def main():
    spec=json.loads(Path(sys.argv[1]).read_text())
    if spec['publish'] is not False or Q.gh('api','repos/'+Q.COFRE,'--jq','.private and (.id == 1454059520)')!='true':
        raise ValueError('E404-HISTORY-PRIVATE')
    receipts=[(f,read_verified(f,'acquisition.json')) for f in spec['receipt_folders']]
    coverage=read_verified(spec['coverage_folder'],'coverage.json')
    result=summarize(receipts,coverage,DOCUMENTARY_CAP)
    result.update(coverage_folder=spec['coverage_folder'],episode=spec['episode'])
    root=Path('qa_e404_history');root.mkdir(exist_ok=True)
    (root/'history.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print('E404 HISTORICAL RECEIPTS',result['attempts'],result['network_bytes'],result['selected_private_seconds'],flush=True)
if __name__=='__main__':main()
