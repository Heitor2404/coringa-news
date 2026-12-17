"""NASA SVS page-to-original receipt, separate from open-web discovery.
Only direct declared media on the official hosts, no guessed URLs or player bypass.

E415: a NASA migrou a SVS. /ID/ responde 301 para science.nasa.gov/svs/<nome>/ e os arquivos, com o mesmo
caminho por ID, ficam em assets.science.nasa.gov. A página nova declara o ID original no próprio texto; é essa
declaração, e não o redirecionamento sozinho, que prova a identidade.
"""
import hashlib,re
from urllib.parse import urlsplit,urljoin
from bs4 import BeautifulSoup
HOST='svs.gsfc.nasa.gov'
NOVO='science.nasa.gov'
MIDIA='assets.science.nasa.gov'
CREDIT='NASA/Goddard Space Flight Center'
ORIGEM=r'originally published on the NASA Scientific Visualization Studio website as visualization ID\s*#\s*([0-9]{1,6})\b'
def exact(u,host=HOST):
    try:
        p=urlsplit(u)
        return p.scheme=='https' and p.hostname==host and not p.username and not p.password and p.port in (None,443) and not p.query and not p.fragment
    except (ValueError,TypeError):return False
def nova(u):
    return exact(u,NOVO) and re.fullmatch(r'/svs/[a-z0-9][a-z0-9-]{2,200}/?',urlsplit(u).path) is not None
def page_id(page):
    if not exact(page):raise ValueError('E410-SVS-PAGE')
    m=re.fullmatch(r'/([0-9]{1,6})/',urlsplit(page).path)
    if not m:raise ValueError('E410-SVS-ID')
    return int(m[1])
def midia(u,ident):
    """Arquivo oficial deste ID, no endereço antigo ou no novo."""
    for host,raiz in ((HOST,'/vis/'),(MIDIA,'/content/dam/science/cds/svs/')):
        if exact(u,host):
            c=urlsplit(u).path
            return c.startswith(raiz) and '..' not in c and c.lower().endswith(('.mp4','.webm')) and re.search(r'/a0*'+str(ident)+r'/',c) is not None
    return False
def parse(page,raw,filename=None):
    ident=None if nova(page) else page_id(page);s=BeautifulSoup(raw,'html.parser')
    text=' '.join(s.stripped_strings);ids={int(x) for x in re.findall(ORIGEM,text,re.I)}
    if ids:
        if len(ids)!=1 or ident not in (None,*ids):raise ValueError('E415-SVS-IDENTIDADE')
        ident=ids.pop()
    else:
        if ident is None:raise ValueError('E415-SVS-SEM-ID-DECLARADO')
        if not re.search(r'(?:NASA/Goddard Space Flight Center|NASA.s Goddard Space Flight Center)',text,re.I):
            raise ValueError('E410-SVS-CREDIT')
        if not re.search(r'Please give credit for this item to',text,re.I):raise ValueError('E410-SVS-INDIVIDUAL-CREDIT')
    rows={}
    for a in s.find_all('a',href=True):
        u=urljoin(page,a['href'])
        if not midia(u,ident):continue
        if filename and urlsplit(u).path.rsplit('/',1)[-1]!=filename:continue
        label=' '.join(a.stripped_strings)
        dim=re.search(r'(\d{3,5})\s*[x×]\s*(\d{3,5})',label)
        size=re.search(r'([\d.]+)\s*(MB|KB|GB)',label,re.I)
        rows[u]={'url':u,'width':int(dim[1]) if dim else None,'height':int(dim[2]) if dim else None,
            'size':int(float(size[1])*{'KB':1000,'MB':1000000,'GB':1000000000}[size[2].upper()]) if size else None}
    if not rows:raise ValueError('E410-SVS-NO-DECLARED-VIDEO')
    # sem dimensão declarada, 1080 antes de 2160: mesma cena, menos tráfego (o nome é só ordem, nunca medida)
    alvo=lambda r:abs(int((re.search(r'_(\d{3,4})p',r['url']) or [0,1080])[1])-1080) if r['width'] is None else 0
    return {'pagina':page,'svs_id':ident,'credito':CREDIT,'page_sha256':hashlib.sha256(raw).hexdigest(),
        'variantes':sorted(rows.values(),key=alvo),'direitos':'PENDENTE_AUDITORIA_INDIVIDUAL','guidelines':'https://svs.gsfc.nasa.gov/help/',
        'publish':False,'scope':'source-declared media, not semantic or commercial approval'}
def mesma_pagina(page):
    """Destinos aceitos: a própria página (com ou sem barra) ou a página nova da SVS; parse() confere o ID."""
    def ok(origem,destino):
        a,b=urlsplit(page),urlsplit(destino)
        return (exact(destino,a.hostname) and a.path.rstrip('/')==b.path.rstrip('/')) or nova(destino)
    return ok
def choices(c,t):
    page=c['pagina']
    if c.get('tipo')!='video' or c.get('source_id')!=page or c.get('url')!=page:raise ValueError('E410-SVS-BINDING')
    if not nova(page):page_id(page)
    rec=parse(page,t.get(page,{HOST,NOVO},2_000_000,redirect_policy=mesma_pagina(page)),c.get('filename'))
    c.update(recibo_svs=rec,credito=CREDIT,licenca='REVIEW_PENDING',direitos='DECLARACAO_INDIVIDUAL_PENDENTE_AUDITORIA')
    return rec['variantes'],{HOST,MIDIA}
def valid(asset,d,rec,url):
    try:
        pg=rec['pagina']
        return (asset.get('license')=='REVIEW_PENDING' and asset.get('page')==pg and type(rec['svs_id']) is int and (nova(pg) or page_id(pg)==rec['svs_id'])
          and asset.get('credit')==rec['credito']==CREDIT and rec['publish'] is False and bool(re.fullmatch('[a-f0-9]{64}',rec['page_sha256']))
          and midia(url,rec['svs_id']) and type(d.get('bytes')) is int and d['bytes']>0
          and any(r['url']==url for r in rec['variantes']))
    except (ValueError,TypeError,KeyError):return False
