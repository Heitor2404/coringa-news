"""Validate the exact shortlisted public file metadata; no downloads or approval."""
import json
from pathlib import Path
from src.v4.aquisicao_documental import Transporte
from src.v4 import descoberta_universal_rotas_e407 as D

def main():
    q=json.loads(Path('benchmarks/e409/referencias_comerciais_exatas_20261214.json').read_text())
    if q['publish'] is not False or q['coverage_credit'] is not False:raise ValueError('E409-SCOPE')
    t=Transporte(max_http=12,max_bytes=12_000_000,max_wait=10,max_elapsed=90)
    for case,spec in q['cases'].items():
        for ref in spec['refs']:
            row={'case':case,'file':ref['file'],'needs':ref['needs'],'coverage_credit':False}
            try:
                d=D._json(t,D.HOSTS['commons'],'/w/api.php',{'action':'query','format':'json',
                    'titles':ref['file'],'redirects':1,'prop':'imageinfo','iiprop':'size|mime|url|extmetadata'})
                pages=list(d.get('query',{}).get('pages',{}).values())
                if len(pages)!=1 or 'missing' in pages[0] or len(pages[0].get('imageinfo',[]))!=1:
                    raise ValueError('MISSING_EXACT_FILE')
                p=pages[0]; i=p['imageinfo'][0]; m=i.get('extmetadata') or {}
                mime=i.get('mime','');w=i.get('width');h=i.get('height')
                kind='animation' if mime=='image/gif' else 'video' if mime.startswith('video/') else 'other'
                row.update(status='METADATA_ONLY' if kind!='other' else 'NOT_MOTION',
                    title=p.get('title'),page=i.get('descriptionurl'),dimensions=[w,h],size=i.get('size'),
                    duration=i.get('duration'),mime=mime,geometry_hint=D.capacidade_vertical(kind,w,h),
                    license_hint=(m.get('LicenseShortName') or {}).get('value'))
            except Exception as e:row.update(status='UNVERIFIED',error=type(e).__name__)
            print('E409 EXACT LEAD '+json.dumps(row,ensure_ascii=True),flush=True)
if __name__=='__main__':main()
