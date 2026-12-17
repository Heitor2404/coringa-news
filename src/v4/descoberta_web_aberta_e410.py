"""E410: search beyond catalogues; only metadata, no automatic usage rights.

SearXNG is an operator-controlled service, not a rotating public proxy.
Keyless scientific/news sources remain independent fallback routes.
"""
import html,json,os
from urllib.parse import urlencode,urlsplit
import requests
from src.v4 import descoberta_universal_e407 as U
from src.v4.fontes_svs_e410 import nova

def api(t,host,path,params):
    return json.loads(t.get('https://'+host+path+'?'+urlencode(params),{host},3_000_000))

def crossref(t,kind,q):
    if kind!='web':return []
    d=api(t,'api.crossref.org','/works',{'query.bibliographic':q,'rows':12,'select':'DOI,title,URL,container-title,license'})
    return [x for r in d['message']['items'] if (x:=U.lead('https://doi.org/'+r['DOI'],'web',(r.get('title') or [''])[0],(r.get('container-title') or [''])[0],provider='crossref'))]

def svs(t,kind,q):
    if kind!='web':return []
    # The specialist catalogue ANDs terms; a full web query can yield zero.
    # Back off to a short topic phrase, not an unrelated stock asset.
    tokens=q.split()
    for term in dict.fromkeys([q,' '.join(tokens[:4]),' '.join(tokens[:2])]):
        # E415: a API antiga acabou na migração; busca pública oficial da NASA, só páginas da SVS.
        d=api(t,'science.nasa.gov','/wp-json/wp/v2/search',{'search':term,'per_page':50})
        if not isinstance(d,list):raise ValueError('E415-SVS-BUSCA')
        rows=[x for r in d if isinstance(r,dict) and nova(r.get('url')) and (x:=U.lead(r['url'],'web',html.unescape(str(r.get('title') or '')),provider='nasa_svs'))]
        if rows:return rows
    return []

def gdelt(t,kind,q):
    if kind!='web':return []
    d=api(t,'api.gdeltproject.org','/api/v2/doc/doc',{'query':q,'mode':'artlist','format':'json','maxrecords':20,'sort':'hybridrel'})
    return [x for r in d.get('articles',[]) if (x:=U.lead(r.get('url'),'web',r.get('title'),preview=r.get('socialimage'),provider='gdelt'))]

def searx_rows(d,kind):
    if not isinstance(d,dict) or not isinstance(d.get('results'),list):raise ValueError('E410-SEARX-RESPONSE')
    rows=[]
    for r in d['results']:
        if not isinstance(r,dict):continue
        # Search result page != image URL != video player. Keep distinction.
        k='image' if kind=='image' else 'video' if kind=='video' else 'web'
        x=U.lead(r.get('url'),k,r.get('title'),r.get('content'),
                 preview=r.get('thumbnail') or r.get('thumbnail_src'),
                 media=r.get('img_src') if k=='image' else None,provider='searxng')
        if x:rows.append(x)
    if not rows and d.get('unresponsive_engines'):raise ValueError('E410-SEARX-UPSTREAM-UNAVAILABLE')
    return rows

def searx(t,kind,q):
    endpoint=os.getenv('CORINGA_SEARXNG_URL','').rstrip('/')
    if not endpoint:return []
    u=urlsplit(endpoint)
    if u.username or u.password or u.query or u.fragment or u.path not in ('','/search'):
        raise ValueError('E410-SEARX-CONFIG')
    # Only the specifically configured local service; no arbitrary local URL
    # from a result and no use of random public instances.
    if u.scheme=='http' and u.hostname=='127.0.0.1' and u.port==8080:
        address='http://127.0.0.1:8080/search'
    elif u.scheme=='https' and u.hostname and u.port in (None,443):
        address='https://'+u.hostname+'/search'
    else:raise ValueError('E410-SEARX-CONFIG')
    category={'image':'images','video':'videos','animation':'videos'}.get(kind,'general')
    if t.http>=t.max_http or t.bytes>=t.max_bytes:raise ValueError('E410-SEARCH-BUDGET')
    if hasattr(t,'_check_time'):t._check_time()
    t.http+=1
    try:
        with requests.get(address,params={'q':q,'format':'json','categories':category,'language':'all','safesearch':1},
                          headers={'User-Agent':'CoringaExplica/4.0'},timeout=(5,20),allow_redirects=False,stream=True) as r:
            t.events.append({'host':'configured_searxng','status':r.status_code})
            if r.status_code!=200:raise ValueError('E410-SEARX-HTTP '+str(r.status_code))
            data=bytearray()
            for chunk in r.iter_content(65536):
                t.bytes+=len(chunk);data.extend(chunk)
                if hasattr(t,'_check_time'):t._check_time()
                if t.bytes>t.max_bytes or len(data)>3_000_000:raise ValueError('E410-SEARCH-BUDGET')
            d=json.loads(data)
    except requests.RequestException as exc:raise ValueError('E410-SEARX-NETWORK') from exc
    return searx_rows(d,'video' if kind=='animation' else kind)

def providers():
    p={'crossref':crossref,'nasa_svs':svs,'gdelt':gdelt}
    if os.getenv('CORINGA_SEARXNG_URL'):p={'searxng':searx,**p}
    return p
