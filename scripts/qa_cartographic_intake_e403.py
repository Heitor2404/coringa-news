"""Official static cartographic source intake, never an automatic ATLAS certificate."""
import hashlib,json,os
from pathlib import Path
from urllib.parse import urljoin,urlsplit
from io import BytesIO
from bs4 import BeautifulSoup
from PIL import Image
from src.v4.aquisicao_documental import Transporte
from src.v4.politica_aquisicao import PHOTO_CAP
from scripts.qa_pesquisa_documental_e246 import sample

ROOT=Path('qa_cartographic_e403')

def nps_asset(c,transport):
    page=c['page'];target=c['asset'];p=urlsplit(target)
    if urlsplit(page).hostname!='www.nps.gov' or p.scheme!='https' or p.hostname!='www.nps.gov' or p.username or p.password or p.port not in (None,443):
        raise ValueError('NPS-ORIGEM')
    raw=transport.get(page,{'www.nps.gov'},5_000_000)
    soup=BeautifulSoup(raw,'html.parser')
    text=' '.join(soup.get_text(' ',strip=True).split())
    if 'NPS Map' not in text:raise ValueError('NPS-CREDITO-NAO-CONFIRMADO')
    # Match only the reviewed exact file on the credited page, not guessed
    # higher resolution, thumbnails from another item, or arbitrary redirects.
    matches=[]
    for tag in soup.find_all(['a','img']):
        value=tag.get('href') if tag.name=='a' else tag.get('src')
        if not value:continue
        x=urlsplit(urljoin(page,value))
        if x.scheme=='https' and x.hostname=='www.nps.gov' and x.path==p.path and not x.username and not x.password and x.port in (None,443):
            matches.append(value)
    if not matches:raise ValueError('NPS-LINK-PUBLICO-AUSENTE')
    data=transport.get(target,{'www.nps.gov'},PHOTO_CAP)
    return data,{'page_sha256':hashlib.sha256(raw).hexdigest(),'url_adquirida':target,'credit_evidence':'NPS Map','license_reference':c['license_reference'],'license_declared':'NPS general public-domain policy, individual audit pending'}

def main():
    spec=json.loads(Path('benchmarks/e403/cartographic-sources.json').read_text())
    assert spec['publish'] is False
    c=next(x for x in spec['cases'] if x['id']==os.environ['MAP_CASE'])
    ROOT.mkdir(exist_ok=True);t=Transporte(max_http=3,max_bytes=PHOTO_CAP+6_000_000,max_wait=0,max_elapsed=180)
    r={'publish':False,'case':c['id'],'page':c['page'],'scope':c['scope'],'need_id':c['need'],'media_type':'cartographic_reference','rights_status':'REVIEW_PENDING','review':'PENDING','errors':[]}
    try:
        if c['provider']=='nps':
            raw,receipt=nps_asset(c,t)
            r.update(receipt)
        elif c['provider']=='usgs':
            req={'fonte':'usgs_pagina','tipo':'foto','pagina':c['page'],'url':c['page'],'source_id':c['page'],'credito':c['credit']}
            a,_,p=sample(req,ROOT,t,progressivo=True,max_variantes=1)
            raw=p.read_bytes()
            if c.get('asset') and a['url_adquirida']!=c['asset']:raise ValueError('USGS-ORIGINAL-DIVERGENTE')
            r.update(receipt=req['recibo_usgs'],url_adquirida=a['url_adquirida'],license_declared='Public Domain')
            p.unlink()
        else:raise ValueError('CARTO-PROVIDER')
        with Image.open(BytesIO(raw)) as im:
            im.load()
            if im.format not in ('PNG','JPEG') or min(im.size)<400:raise ValueError('CARTO-FORMATO')
            filename='original.png' if im.format=='PNG' else 'original.jpg'
            (ROOT/filename).write_bytes(raw)
            preview=im.copy().convert('RGB');preview.thumbnail((1600,1600));preview.save(ROOT/'contact.jpg',quality=92)
            r.update(filename=filename,dimensions=list(im.size),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),credit=c['credit'],decode=True)
        r.update(atlas_certificate=False,semantic_approval=False,continuous_motion=False)
    except Exception as exc:
        r['errors'].append(str(exc)[:300]);r['review']='BLOCKED_NO_VALIDATED_BYTES'
        for p in ROOT.glob('original.*'):p.unlink(missing_ok=True)
    finally:
        r['network']=t.resumo();(ROOT/'acquisition.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
    if r['errors']:raise SystemExit('E403_CARTO_BLOCKED '+r['errors'][0])
if __name__=='__main__':main()
