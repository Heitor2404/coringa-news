"""E407: discovery is NOT acquisition, factual proof or permission to use.

Search adapters return metadata from any public indexed domain, without a
commercial-license filter. Unknown rights never enter the canonical renderer.
No automatic fetch of arbitrary domains, no media download in this layer.
Search cache can be persisted privately between production attempts.
"""
from __future__ import annotations
import hashlib,json,re,unicodedata
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit,urljoin,parse_qsl,urlencode
from bs4 import BeautifulSoup

SCHEMA='coringa.discovery.universal.v1'
KINDS={'web','image','video','animation','vector','model3d'}
STOP={'a','an','the','of','in','for','to','and','with','from','de','da','do','em','e','um','uma','para','video','animation','image','footage','photo','b','roll','visual','illustration'}

def text(v):
    return ' '.join(str(v or '').split())[:1200]

def tokens(s):
    s=unicodedata.normalize('NFKD',str(s or '')).encode('ascii','ignore').decode().lower()
    return set(re.findall(r'[a-z0-9]{2,}',s))-STOP

def url(value,base=None):
    if not isinstance(value,str) or not value or len(value)>4096:return None
    try:
        p=urlsplit(urljoin(base,value) if base else value)
        if p.scheme!='https' or not p.hostname or p.username or p.password or p.port not in (None,443):return None
        # Metadata links only. Never make network requests to these arbitrary hosts.
        import ipaddress
        if '.' not in p.hostname or p.hostname.endswith(('.local','.internal','.localhost')):return None
        try:ipaddress.ip_address(p.hostname);return None
        except ValueError:pass
        q=urlencode([(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if not k.lower().startswith('utm_') and k.lower() not in ('fbclid','gclid')])
        return urlunsplit(('https',p.hostname.lower(),p.path or '/',q,''))
    except (ValueError,TypeError):return None

def lead(page,kind,title='',description='',*,preview=None,media=None,provider='unknown',license_hint=None):
    page=url(page)
    if not page or kind not in KINDS:return None
    media=url(media);preview=url(preview)
    return {'id':hashlib.sha256((page+'|'+kind+'|'+str(media or '')).encode()).hexdigest(),
            'page':page,'kind':kind,'title':text(title),'description':text(description),
            'preview':preview,'media_hint':media,'provider':text(provider),
            'license_hint':text(license_hint) or None,'rights':'UNVERIFIED',
            'route':'DISCOVERY_ONLY','coverage_credit':False,'download_authorized':False,'publish':False}

def valid(x):
    if not isinstance(x,dict):return False
    try:
        expected=lead(x['page'],x['kind'],x['title'],x['description'],preview=x['preview'],media=x['media_hint'],provider=x['provider'],license_hint=x['license_hint'])
        return expected is not None and expected==x
    except (KeyError,TypeError,ValueError):return False

def from_brave(payload,vertical):
    """Normalize official API responses; no API call, key, billing or use grant.
    The caller supplies the authenticated, separately budgeted search adapter.
    """
    if vertical not in ('web','image','video','animation'):raise ValueError('E407-VERTICAL')
    if not isinstance(payload,dict):raise ValueError('E407-SEARCH-RESPONSE')
    raw=(payload.get('web') or {}).get('results',[]) if vertical=='web' else payload.get('results',[])
    out=[]
    for r in raw:
        if not isinstance(r,dict):continue
        props=r.get('properties') or {};thumb=r.get('thumbnail') or {}
        item=lead(r.get('url'),vertical,r.get('title'),r.get('description'),preview=thumb.get('src'),media=props.get('url') if vertical=='image' else None,provider='brave')
        if item:out.append(item)
    return out

def from_youtube(payload):
    """Official search.list metadata, not downloading video from YouTube."""
    out=[]
    for r in payload.get('items',[]):
        if not isinstance(r,dict):continue
        video=(r.get('id') or {}).get('videoId');s=r.get('snippet') or {}
        if not isinstance(video,str) or not re.fullmatch(r'[A-Za-z0-9_-]{11}',video):continue
        thumb=(s.get('thumbnails') or {}).get('high') or (s.get('thumbnails') or {}).get('default') or {}
        item=lead('https://www.youtube.com/watch?v='+video,'video',s.get('title'),s.get('description'),preview=thumb.get('url'),provider='youtube')
        if item:out.append(item)
    return out

def queries(subject):
    """One topic portfolio, not repeated sentence-by-sentence searches."""
    subject=text(subject)[:160]
    if not tokens(subject):raise ValueError('E407-SUBJECT')
    return [('web',subject+' educational media'),('video',subject+' footage b-roll'),
            ('image',subject+' diagram photograph'),('animation',subject+' animation simulation'),
            ('web',subject+' 3D model vector illustration')]

def rank(items,subject,kind=None):
    wanted=tokens(subject)
    def score(x):
        words=tokens(x['title']+' '+x['description']+' '+urlsplit(x['page']).path)
        coverage=len(words&wanted)/max(1,len(wanted))
        return (int(kind is None or x['kind']==kind),coverage,int(bool(x['preview'] or x['media_hint'])),int(bool(x['description'])))
    # Rights are deliberately absent from discovery ranking. Later admission
    # must check the exact item, author, derivative permissions and provenance.
    return sorted((x for x in items if valid(x)),key=lambda x:(score(x),x['id']),reverse=True)

class Portfolio:
    def __init__(self,path=None):
        self.path=Path(path) if path else None;self.cache={};self.calls=0;self.hits=0;self.errors=[]
        if self.path and self.path.is_file():
            d=json.loads(self.path.read_text())
            if d.get('schema')!=SCHEMA or d.get('publish') is not False:raise ValueError('E407-CACHE')
            for k,rows in d['queries'].items():
                if not isinstance(rows,list) or not all(valid(x) for x in rows):raise ValueError('E407-CACHE-LEADS')
                self.cache[k]=rows
    def save(self):
        if self.path:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            tmp=self.path.with_suffix('.tmp')
            tmp.write_text(json.dumps({'schema':SCHEMA,'publish':False,'queries':self.cache},ensure_ascii=False))
            tmp.replace(self.path)
    def discover(self,subject,search,*,provider,continue_on_error=False):
        """search(kind,query) -> normalized leads. No repeated query on replay.
        Provider errors stop that provider's batch, never become zero results.
        """
        for kind,q in queries(subject):
            k=provider+'|'+kind+'|'+' '.join(q.casefold().split())
            if k in self.cache:self.hits+=1;continue
            self.calls+=1
            try:
                rows=search(kind,q)
                if not isinstance(rows,list) or not all(valid(x) for x in rows):raise ValueError('E407-LEADS')
                self.cache[k]=rows
                self.save()
            # E415: resposta malformada de UMA fonte (KeyError/TypeError) derrubava a busca inteira.
            except (ValueError,RuntimeError,OSError,KeyError,TypeError,AttributeError) as exc:
                self.errors.append({'provider':provider,'kind':kind,'error':type(exc).__name__,'reason':str(exc)[:120]})
                if not continue_on_error:break
        matching={provider+'|'+k+'|'+' '.join(q.casefold().split()) for k,q in queries(subject)}
        return rank(dedupe(x for k,rows in self.cache.items() if k in matching for x in rows),subject)

def dedupe(items):
    found={}
    for x in items:
        if valid(x):found.setdefault(x['id'],x)
    return list(found.values())

def page_media(page,html):
    """Generic structured-media resolver for one already-authorized public HTML
    response. Extracts URLs, not video bytes. No scripts executed; no hidden
    endpoints guessed; an embed is a reference, never a download instruction.
    """
    if not url(page) or not isinstance(html,(str,bytes)):raise ValueError('E407-PAGE')
    if len(html)>2_000_000:raise ValueError('E407-PAGE-SIZE')
    s=BeautifulSoup(html,'html.parser')
    title=text(s.title.get_text(' ',strip=True) if s.title else '')
    desc='';rights=None;rows=[]
    def add(kind,media=None,preview=None):
        item=lead(page,kind,title,desc,media=url(media,page),preview=url(preview,page),provider='public_page',license_hint=rights)
        if item:rows.append(item)
    for m in s.find_all('meta'):
        key=str(m.get('property') or m.get('name') or '').lower()
        if key in ('og:description','description') and not desc:desc=text(m.get('content'))
    for a in s.find_all('a'):
        if 'license' in (a.get('rel') or []):
            rights=url(a.get('href'),page);break
    for m in s.find_all('meta'):
        key=str(m.get('property') or m.get('name') or '').lower()
        if key in ('og:image','og:image:url','twitter:image'):add('image',preview=m.get('content'))
        elif key in ('og:video','og:video:url','og:video:secure_url','twitter:player'):add('video',media=m.get('content'))
    # Public inline images and lazy-loaded media, not just social preview.
    for v in s.find_all('img'):
        for attr in ('src','data-src','data-original'):
            if v.get(attr):add('image',media=v[attr])
        for attr in ('srcset','data-srcset'):
            for part in str(v.get(attr) or '').split(','):
                bits=part.strip().split()
                if bits:add('image',media=bits[0])
    for v in s.find_all('iframe',src=True):
        # Keep embeds as a reference (not a file or permission).
        item=lead(page,'video',title,desc,preview=url(v['src'],page),provider='public_page',license_hint=rights)
        if item:rows.append(item)
    for v in s.find_all(['video','audio']):
        if v.name!='video':continue
        if v.get('src'):add('video',media=v['src'],preview=v.get('poster'))
        for a in v.find_all('source'):
            if a.get('src'):add('video',media=a['src'],preview=v.get('poster'))
    for a in s.find_all('a',href=True):
        href=url(a['href'],page)
        if not href:continue
        ext=Path(urlsplit(href).path.lower()).suffix
        if ext in ('.mp4','.webm','.mov','.m4v'):add('video',media=href)
        elif ext in ('.gif','.apng'):add('animation',media=href)
        elif ext in ('.jpg','.jpeg','.png','.webp','.tif','.tiff'):add('image',media=href)
        elif ext in ('.m3u8','.mpd'):add('video',media=href)
        elif ext=='.svg':add('vector',media=href)
        elif ext in ('.glb','.gltf','.obj','.fbx'):add('model3d',media=href)
    for script in s.find_all('script',type='application/ld+json'):
        try:d=json.loads(script.string or '')
        except (ValueError,TypeError):continue
        queue=d if isinstance(d,list) else [d]
        for obj in queue:
            if not isinstance(obj,dict):continue
            graph=obj.get('@graph') or []
            objects=[obj]+(graph if isinstance(graph,list) else [])
            for v in objects:
                if not isinstance(v,dict):continue
                types=v.get('@type');types=types if isinstance(types,list) else [types]
                if 'VideoObject' in types:
                    for k in ('contentUrl','embedUrl'):
                        if v.get(k):add('video',media=v[k])
                if 'ImageObject' in types and v.get('contentUrl'):add('image',media=v['contentUrl'])
    return dedupe(rows)

def summary(rows):
    rows=dedupe(rows)
    return {'schema':SCHEMA,'publish':False,'leads':len(rows),'domains':len({urlsplit(r['page']).hostname for r in rows}),
            'kinds':dict(Counter(r['kind'] for r in rows)),'media_hints':sum(bool(r['media_hint']) for r in rows),
            'previews':sum(bool(r['preview']) for r in rows),'coverage_s':0,'approved_for_use':0,'media_downloads':0}
