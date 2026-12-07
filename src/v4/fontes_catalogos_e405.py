"""Official catalogue discovery. Metadata-only until a source-specific
download receipt and individual rights review are available."""
from urllib.parse import urlsplit,urljoin
import re,hashlib
from bs4 import BeautifulSoup
from src.v4.formatos.revisao_documental import termos_consulta

NOAA='https://videos.fisheries.noaa.gov/category/videos/b-roll-packages---all'
NPS='https://npgallery.nps.gov'
NPS_SEED_ITEMS={
 '26be359b-c937-4c58-8848-d67f10b071f5':'Acadia wildlife loons peregrine falcons white tail deer',
 '6fc09aec-7fc2-47ed-b8cc-e1b10861dd3e':'Acadia rocky coast coastal scenery waves ocean shoreline',
 'd2f72765-6363-4fe6-bcfa-483f41091a38':'Acadia park staff wildlife tagging research',
 '99ba7527-b163-432d-a1c4-f949b0140520':'Acadia forests trails mountains hiking',
}
FWS_LOGS=('https://www.fws.gov/NCTC-american-bird-b-rolls','https://www.fws.gov/NCTC-underwater-b-rolls','https://www.fws.gov/NCTC-fisheries-b-rolls')
USFWS='https://www.fws.gov/library'
CATALOGUES={
 'marine_broll':{'url':NOAA,'kind':'video','scope':'marine wildlife and fisheries','status':'LEAD_ONLY'},
 'national_parks':{'url':NPS,'kind':'video/photo','scope':'wildlife, geography and history','status':'INDIVIDUAL_RECEIPT_SUPPORTED'},
 'wildlife_library':{'url':USFWS,'kind':'video/photo','scope':'wildlife and conservation','status':'SHOT_LOG_DISCOVERY_ONLY'},
}
MARINE={'whale','whales','humpback','cetacean','dolphin','dolphins','fish','shark','sharks','krill','coral','marine','turtle','seal','seals','ocean','estuary'}
def _safe(url):
    try:
        p=urlsplit(url)
        return p.scheme=='https' and p.hostname=='videos.fisheries.noaa.gov' and not p.username and not p.password and p.port in (None,443) and not p.fragment
    except (ValueError,TypeError):return False

def marine_pages(html,url,queries,*,include_categories=False):
    soup=BeautifulSoup(html,'html.parser')
    terms=[set(termos_consulta(q)) for q in queries]
    items={};next_page=None
    # Follow topic-specific B-roll galleries advertised by NOAA itself.
    category_links={}
    for a in soup.find_all('a',href=True):
        dest=urljoin(url,a['href'])
        if not _safe(dest):continue
        path=urlsplit(dest).path
        title=a.get_text(' ',strip=True)
        if title.casefold()=='next page' and path==urlsplit(url).path:
            next_page=dest
        if path.startswith('/category/videos/') and path!=urlsplit(NOAA).path and title.casefold().startswith(('b-roll','b roll','broll')):
            words=set(termos_consulta(title));matched=max((len(q&words) for q in terms),default=0)
            if words&MARINE and matched:category_links[dest]=matched
        if '/detail/' not in path or '/video/' not in path or not title.casefold().startswith(('b-roll','b roll','broll')):continue
        words=set(termos_consulta(title))
        match=max((len(q&words)/len(q) for q in terms if q),default=0)
        if match<.5 or not words&MARINE:continue
        items[dest]={'page':dest,'title':title[:500],'source':'noaa_fisheries_broll','score':round(match,3),
            'status':'LEAD_ONLY_REVIEW_OPENING_SLATE_AND_DOWNLOAD','publish':False,'coverage_credit':False}
    result=(sorted(items.values(),key=lambda x:-x['score']),next_page)
    return (*result,sorted(category_links,key=lambda x:(-category_links[x],x))) if include_categories else result

def discover_marine(queries,transport):
    terms=set(termos_consulta(' '.join(queries)))
    report={'publish':False,'coverage_credit':False,'catalogues':CATALOGUES,'leads':[],'pages':[]}
    if not terms&MARINE:return report
    url=NOAA;seen=set();leads={};pending=[];categories=set()
    # This is a metadata scan, not a new film acquisition or a universal
    # production quota. Follow only the gallery's actual next-page link.
    while url:
        if url in seen or not _safe(url) or not urlsplit(url).path.startswith('/category/videos/'):
            url=pending.pop(0) if pending else None;continue
        seen.add(url)
        try:raw=transport.get(url,{'videos.fisheries.noaa.gov'},2_000_000)
        except Exception as exc:
            report['error']=type(exc).__name__;break
        rows,next_page,links=marine_pages(raw,url,queries,include_categories=True)
        for link in links:
            path=urlsplit(link).path
            if path not in categories:
                categories.add(path);pending.append(link)
        report['pages'].append({'url':url,'leads':len(rows)})
        for row in rows:leads[row['page']]=row
        if next_page and next_page not in seen:pending.append(next_page)
        url=pending.pop(0) if pending else None
    report['leads']=sorted(leads.values(),key=lambda x:-x['score'])
    return report


def _https(url,hosts):
    try:
        p=urlsplit(url)
        return p.scheme=='https' and p.hostname in hosts and not p.username and not p.password and p.port in (None,443) and not p.fragment
    except (TypeError,ValueError):return False


def nps_page(url):
    return _https(url,{'npgallery.nps.gov'}) and bool(re.fullmatch(r'/AssetDetail/[0-9a-fA-F-]{36}',urlsplit(url).path)) and not urlsplit(url).query


def nps_receipt(page,transport):
    """Narrow individual NPGallery receipt; no blanket government license."""
    if not nps_page(page):raise ValueError('NPS_PAGE')
    ident=urlsplit(page).path.split('/')[-1]
    raw=transport.get(page,{'npgallery.nps.gov'},3_000_000)
    soup=BeautifulSoup(raw,'html.parser');body=soup.get_text(' ',strip=True)
    if not re.search(r'Constraints Information:\s*Public domain:\s*Full Granting Rights\b',body,re.I):raise ValueError('NPS_INDIVIDUAL_RIGHTS')
    if not re.search(r'Asset ID:\s*'+re.escape(ident)+r'\b',body,re.I) or not re.search(r'Resource Type:\s*Video\b',body,re.I):raise ValueError('NPS_ASSET_ID')
    credit=re.search(r'PhotoCredit:\s*(.*?)\s*Constraints Information:',body,re.I)
    if not credit or not credit[1].strip() or len(credit[1])>180 or not re.fullmatch(r'NPS(?: Video| Photo)?',credit[1].strip(),re.I):raise ValueError('NPS_CREDIT')
    variants=[]
    for a in soup.find_all('a',href=True):
        u=urljoin(page,a['href']);label=a.get_text(' ',strip=True)
        if not _https(u,{'npgallery.nps.gov'}) or urlsplit(u).query:continue
        if not re.fullmatch(r'/GetAsset/'+re.escape(ident)+r'/(?:original|proxyhires|proxymedres|proxylowres)',urlsplit(u).path,re.I):continue
        res=re.search(r'(\d{3,5})\s*[x×]\s*(\d{3,5})',label)
        if not res:continue
        size=re.search(r'([\d.]+)\s*MB',label,re.I)
        variants.append({'url':u,'width':int(res[1]),'height':int(res[2]),'size':int(float(size[1])*1_048_576) if size else None})
    if not variants:raise ValueError('NPS_NO_EXPLICIT_VARIANT')
    return {'pagina':page,'asset_id':ident,'page_sha256':hashlib.sha256(raw).hexdigest(),'credit':credit[1].strip(),
            'licenca_declarada':'Public Domain','variantes':variants,'direitos':'PENDENTE_AUDITORIA_INDIVIDUAL','publicar':False}


def nps_candidates(queries):
    """Verified public catalogue entries are seeds, not a topic template."""
    terms=[set(termos_consulta(q)) for q in queries]
    return [{'page':NPS+'/AssetDetail/'+ident,'title':title,'source':'nps_gallery','status':'LEAD_ONLY','publish':False,'coverage_credit':False}
            for ident,title in NPS_SEED_ITEMS.items() if any(len(q&set(termos_consulta(title)))>=2 for q in terms)]


def fws_shot_logs(raw,page,queries):
    if page not in FWS_LOGS:return []
    soup=BeautifulSoup(raw,'html.parser');terms=[set(termos_consulta(q)) for q in queries]
    out=[]
    for a in soup.find_all('a',href=True):
        u=urljoin(page,a['href'])
        if not _https(u,{'fws.rev.vbrick.com'}):continue
        text=a.get_text(' ',strip=True);parent=a.parent
        # Shot logs follow each video link. Never assign the whole page to one item.
        log=parent.find_next_sibling() if parent else None
        if log is not None and log.name in ('ul','ol'):text+=' '+log.get_text(' ',strip=True)
        words=set(termos_consulta(text))
        if any(len(q&words)>=2 and len(q&words)/max(1,len(q))>=.5 for q in terms):
            out.append({'page':page,'player':u,'title':a.get_text(' ',strip=True),'shot_log':text[:2500],
                        'source':'usfws_shot_log','status':'LEAD_ONLY_DOWNLOAD_AND_RIGHTS_PENDING','publish':False,'coverage_credit':False})
    return out


def marine_receipt(page,transport):
    """Only an explicit download on the official item page. No guessed player
    endpoint, no extraction of restricted narrative content. Opening slate
    remains a separate mandatory review before any use in a film."""
    if not _safe(page) or not re.search(r'/detail/(?:videos/[^/]+/)?video/\d+/b-roll',urlsplit(page).path,re.I):raise ValueError('FISHERIES_BROLL_PAGE')
    raw=transport.get(page,{'videos.fisheries.noaa.gov'},3_000_000)
    soup=BeautifulSoup(raw,'html.parser')
    body=soup.get_text(' ',strip=True)
    if not re.search(r'B-roll packages are in the public domain',body,re.I):raise ValueError('FISHERIES_POLICY')
    variants=[]
    for a in soup.find_all('a',href=True):
        u=urljoin(page,a['href']);label=a.get_text(' ',strip=True)
        if _https(u,{'videos.fisheries.noaa.gov','media.fisheries.noaa.gov','www.fisheries.noaa.gov'}) and re.search(r'\.(mp4|mov|webm)$',urlsplit(u).path,re.I) and ('download' in label.lower() or a.has_attr('download')):
            variants.append({'url':u})
    return {'pagina':page,'page_sha256':hashlib.sha256(raw).hexdigest(),'variantes':variants,'status':'SLATE_REVIEW_REQUIRED' if variants else 'PLAYER_DOWNLOAD_NOT_EXPOSED','publicar':False,'coverage_credit':False}


# Published collection records are source seeds, not scene or topic templates.
# Match the actual documentary query before resolving any collection.
SCIENTIFIC_COLLECTIONS={4687511:'humpback whale pectoral herding foraging bubble net feeding aerial footage'}
def discover_scientific(queries,transport):
    from src.v4.fontes_cientificas import collection_candidates
    terms=[set(termos_consulta(q)) for q in queries]
    leads=[];errors=[]
    for ident,description in SCIENTIFIC_COLLECTIONS.items():
        words=set(termos_consulta(description))
        if not any(len(q&words)>=2 and len(q&words)/max(1,len(q))>=.5 for q in terms):continue
        try:
            for item in collection_candidates(ident,'video',transport):
                leads.append({'page':item['pagina'],'title':item['titulo'],'source':'figshare_collection','collection_id':ident,'candidate':item,'status':'INDIVIDUAL_REVIEW_REQUIRED','publish':False,'coverage_credit':False})
        except Exception as exc:
            errors.append({'collection_id':ident,'error':type(exc).__name__})
    return leads,errors

def discover(queries,transport):
    report=discover_marine(queries,transport)
    report['leads'].extend(nps_candidates(queries))
    scientific,errors=discover_scientific(queries,transport)
    report['leads'].extend(scientific)
    if errors:report.setdefault('errors',[]).extend(errors)
    terms=set(termos_consulta(' '.join(queries)))
    if terms&{'bird','birds','eagle','hawk','falcon','owl','heron','pelican','fish','underwater','salmon','trout','aquatic'}:
        for page in FWS_LOGS:
            try:
                raw=transport.get(page,{'www.fws.gov'},3_000_000)
                rows=fws_shot_logs(raw,page,queries)
                report['pages'].append({'url':page,'leads':len(rows)})
                report['leads'].extend(rows)
            except Exception as exc:
                report.setdefault('errors',[]).append({'page':page,'error':type(exc).__name__})
    return report


def audit_marine_downloads(report,subjects,transport):
    """Resolve relevant B-roll item receipts without pretending opening slates
    or external third-party clip rights were already checked."""
    queries=[set(termos_consulta(q)) for q in subjects]
    result=[]
    for row in report.get('leads',[]):
        if row.get('source')!='noaa_fisheries_broll':continue
        words=set(termos_consulta(row['title']))
        if not any(len(q)>=2 and q<=words for q in queries):continue
        try:receipt=marine_receipt(row['page'],transport)
        except Exception as exc:receipt={'status':'RECEIPT_BLOCKED','error':type(exc).__name__,'publicar':False,'coverage_credit':False}
        result.append({'page':row['page'],'title':row['title'],'receipt':receipt,'coverage_credit':False,'publish':False})
    return result

def acquisition_leads(report):
    """Only providers with a verified acquisition path enter the shared pool."""
    from src.v4.acervo_v4 import _candidato_documental
    for row in report['leads']:
        if row.get('source')=='figshare_collection':
            c=_candidato_documental(row['candidate'],'figshare','video')
            if c:yield c
            continue
        if row.get('source')!='nps_gallery':continue
        page=row['page']
        c=_candidato_documental({'titulo':row['title'],'descricao':row['title'],'url':page,'pagina':page,'source_id':page},'nps_gallery','video')
        if c:yield c
