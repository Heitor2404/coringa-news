"""NASA SVS page-to-original receipt, separate from open-web discovery.
Only direct declared media on the official host, no guessed URLs or player bypass.
"""
import hashlib,re
from urllib.parse import urlsplit,urljoin
from bs4 import BeautifulSoup
HOST='svs.gsfc.nasa.gov'
CREDIT='NASA/Goddard Space Flight Center'
def exact(u):
    try:
        p=urlsplit(u)
        return p.scheme=='https' and p.hostname==HOST and not p.username and not p.password and p.port in (None,443) and not p.query and not p.fragment
    except (ValueError,TypeError):return False
def page_id(page):
    if not exact(page):raise ValueError('E410-SVS-PAGE')
    m=re.fullmatch(r'/([0-9]{1,6})/',urlsplit(page).path)
    if not m:raise ValueError('E410-SVS-ID')
    return int(m[1])
def parse(page,raw,filename=None):
    ident=page_id(page);s=BeautifulSoup(raw,'html.parser')
    text=' '.join(s.stripped_strings)
    if not re.search(r'(?:NASA/Goddard Space Flight Center|NASA.s Goddard Space Flight Center)',text,re.I):
        raise ValueError('E410-SVS-CREDIT')
    if not re.search(r'Please give credit for this item to',text,re.I):raise ValueError('E410-SVS-INDIVIDUAL-CREDIT')
    rows={}
    for a in s.find_all('a',href=True):
        u=urljoin(page,a['href']);p=urlsplit(u)
        if not exact(u) or not p.path.startswith('/vis/') or not p.path.lower().endswith(('.mp4','.webm')):continue
        if not re.search(r'/a0*'+str(ident)+r'/',p.path):continue
        if filename and p.path.rsplit('/',1)[-1]!=filename:continue
        label=' '.join(a.stripped_strings)
        dim=re.search(r'(\d{3,5})\s*[x×]\s*(\d{3,5})',label)
        size=re.search(r'([\d.]+)\s*(MB|KB|GB)',label,re.I)
        rows[u]={'url':u,'width':int(dim[1]) if dim else None,'height':int(dim[2]) if dim else None,
            'size':int(float(size[1])*{'KB':1000,'MB':1000000,'GB':1000000000}[size[2].upper()]) if size else None}
    if not rows:raise ValueError('E410-SVS-NO-DECLARED-VIDEO')
    return {'pagina':page,'svs_id':ident,'credito':CREDIT,'page_sha256':hashlib.sha256(raw).hexdigest(),
        'variantes':list(rows.values()),'direitos':'PENDENTE_AUDITORIA_INDIVIDUAL','guidelines':'https://svs.gsfc.nasa.gov/help/',
        'publish':False,'scope':'source-declared media, not semantic or commercial approval'}
def choices(c,t):
    page=c['pagina']
    if c.get('tipo')!='video' or c.get('source_id')!=page or c.get('url')!=page:raise ValueError('E410-SVS-BINDING')
    # E415: o site responde /ID/ ou /ID conforme a época; a identidade continua sendo a página /ID/.
    mesma=lambda o,d:exact(d) and urlsplit(d).path.rstrip('/')==urlsplit(page).path.rstrip('/')
    raw=None
    for u in (page,page.rstrip('/')):
        try:raw=t.get(u,{HOST},2_000_000,redirect_policy=mesma);break
        except Exception as e:
            if u!=page or 'REDIRECT' not in str(e):raise
    rec=parse(page,raw,c.get('filename'))
    c.update(recibo_svs=rec,credito=CREDIT,licenca='REVIEW_PENDING',direitos='DECLARACAO_INDIVIDUAL_PENDENTE_AUDITORIA')
    return rec['variantes'],{HOST}
def valid(asset,d,rec,url):
    try:
        return (asset.get('license')=='REVIEW_PENDING' and asset.get('page')==rec['pagina'] and page_id(rec['pagina'])==rec['svs_id']
          and asset.get('credit')==rec['credito']==CREDIT and rec['publish'] is False and bool(re.fullmatch('[a-f0-9]{64}',rec['page_sha256']))
          and exact(url) and urlsplit(url).path.startswith('/vis/') and re.search(r'/a0*'+str(rec['svs_id'])+r'/',urlsplit(url).path) is not None
          and urlsplit(url).path.endswith(('.mp4','.webm')) and type(d.get('bytes')) is int and d['bytes']>0
          and any(r['url']==url for r in rec['variantes']))
    except (ValueError,TypeError,KeyError):return False
