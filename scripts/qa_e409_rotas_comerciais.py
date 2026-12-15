"""Commercial source readiness: verify registered need bindings, direct HEAD and
exact Commons metadata. No media download, provider, voice, render or coverage.
"""
import json,sys
from pathlib import Path
from urllib.parse import urlsplit
import requests
from src.v4.aquisicao_documental import Transporte
from src.v4 import descoberta_universal_rotas_e407 as D

ROOT=Path('benchmarks/e409')
HOSTS={'sos.noaa.gov','cimss.ssec.wisc.edu','nctr.pmel.noaa.gov'}
def main():
    q=json.loads((ROOT/'rotas_comerciais_diretas_20261214.json').read_text())
    if any(q.get(k) is not False for k in ('publish','coverage_credit','authorized_production')):raise ValueError('E409-SCOPE')
    case=sys.argv[1];spec=q['cases'][case]
    brief=json.loads((ROOT/(case+'_brief.json')).read_text())['caso']
    needs={n['id']:n for n in brief['necessidades']}
    rows=[]
    for row in spec['direct']+spec['commons']:
        if not set(row['needs'])<=set(needs):raise ValueError('E409-NEED')
        if row.get('type')=='scientific_model' and any(needs[n]['necessidade']=='registro' for n in row['needs']):
            raise ValueError('E409-MODEL-NOT-RECORD')
    for ref in spec['direct']:
        u=urlsplit(ref['url'])
        if u.scheme!='https' or u.hostname not in HOSTS or u.username or u.password or u.port not in (None,443):raise ValueError('E409-URL')
        row={'url':ref['url'],'needs':ref['needs'],'type':ref['type'],'coverage_credit':False}
        try:
            with requests.head(ref['url'],allow_redirects=False,timeout=(5,10),headers={'User-Agent':'Coringa-Explica QA/1.0 (metadata only)'}) as r:
                row.update(http=r.status_code,mime=r.headers.get('Content-Type'),bytes=r.headers.get('Content-Length'),
                           status='HEAD_ONLY' if r.status_code==200 else 'UNVERIFIED')
        except requests.RequestException as e:row.update(status='UNVERIFIED',error=type(e).__name__)
        rows.append(row)
    t=Transporte(max_http=12,max_bytes=12_000_000,max_wait=8,max_elapsed=90)
    for ref in spec['commons']:
        row={'file':ref['file'],'needs':ref['needs'],'coverage_credit':False}
        try:
            d=D._json(t,D.HOSTS['commons'],'/w/api.php',{'action':'query','format':'json','titles':ref['file'],
                       'redirects':1,'prop':'imageinfo','iiprop':'size|mime|url|extmetadata'})
            pages=list(d.get('query',{}).get('pages',{}).values())
            if len(pages)!=1 or 'missing' in pages[0] or len(pages[0].get('imageinfo',[]))!=1:raise ValueError('MISSING')
            i=pages[0]['imageinfo'][0];m=i.get('extmetadata') or {}
            row.update(status='METADATA_ONLY',dimensions=[i.get('width'),i.get('height')],size=i.get('size'),
                       license_hint=(m.get('LicenseShortName') or {}).get('value'),
                       geometry_hint=D.capacidade_vertical('image',i.get('width'),i.get('height')))
        except Exception as e:row.update(status='UNVERIFIED',error=type(e).__name__)
        rows.append(row)
    for row in rows:print('E409 ROUTE '+json.dumps({'case':case,**row},ensure_ascii=True),flush=True)
    print('E409 PREPARATION '+json.dumps({'case':case,'references':len(rows),'coverage_credit':False,
          'production_authorized':False,'unresolved':spec['unresolved']}),flush=True)
if __name__=='__main__':main()
