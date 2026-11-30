import json
from pathlib import Path
from scripts import preparar_exatas_e4013 as P
ROOT=Path('qa_clean_e402')
if __name__=='__main__':
    P.ROOT=ROOT
    P.main()
    f=ROOT/'props.json';p=json.loads(f.read_text());p['clean']=True
    f.write_text(json.dumps(p,ensure_ascii=False))
