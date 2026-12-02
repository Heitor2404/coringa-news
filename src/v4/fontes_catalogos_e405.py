"""Official catalogue discovery. Metadata-only until a source-specific
download receipt and individual rights review are available."""
from urllib.parse import urlsplit,urljoin
from bs4 import BeautifulSoup
from src.v4.formatos.revisao_documental import termos_consulta

NOAA='https://videos.fisheries.noaa.gov/category/videos/b-roll-packages---all'
NPS='https://www.nps.gov/aboutus/news/photosmultimedia.htm'
USFWS='https://www.fws.gov/library'
CATALOGUES={
 'marine_broll':{'url':NOAA,'kind':'video','scope':'marine wildlife and fisheries','status':'LEAD_ONLY'},
 'national_parks':{'url':NPS,'kind':'video/photo','scope':'wildlife, geography and history','status':'ADAPTER_PENDING'},
 'wildlife_library':{'url':USFWS,'kind':'video/photo','scope':'wildlife and conservation','status':'ADAPTER_PENDING'},
}
MARINE={'whale','whales','humpback','cetacean','dolphin','dolphins','fish','shark','sharks','krill','coral','marine','turtle','seal','seals','ocean','estuary'}
def _safe(url):
    try:
        p=urlsplit(url)
        return p.scheme=='https' and p.hostname=='videos.fisheries.noaa.gov' and not p.username and not p.password and p.port in (None,443) and not p.fragment
    except (ValueError,TypeError):return False

def marine_pages(html,url,queries):
    soup=BeautifulSoup(html,'html.parser')
    terms=[set(termos_consulta(q)) for q in queries]
    items={};next_page=None
    for a in soup.find_all('a',href=True):
        dest=urljoin(url,a['href'])
        if not _safe(dest):continue
        path=urlsplit(dest).path
        title=a.get_text(' ',strip=True)
        if title.casefold()=='next page' and path==urlsplit(url).path:
            next_page=dest
        if '/detail/' not in path or '/video/' not in path or not title.casefold().startswith(('b-roll','b roll','broll')):continue
        words=set(termos_consulta(title))
        match=max((len(q&words)/len(q) for q in terms if q),default=0)
        if match<.5 or not words&MARINE:continue
        items[dest]={'page':dest,'title':title[:500],'source':'noaa_fisheries_broll','score':round(match,3),
            'status':'LEAD_ONLY_REVIEW_OPENING_SLATE_AND_DOWNLOAD','publish':False,'coverage_credit':False}
    return sorted(items.values(),key=lambda x:-x['score']),next_page

def discover(queries,transport):
    terms=set(termos_consulta(' '.join(queries)))
    report={'publish':False,'coverage_credit':False,'catalogues':CATALOGUES,'leads':[],'pages':[]}
    if not terms&MARINE:return report
    url=NOAA;seen=set();leads={}
    # This is a metadata scan, not a new film acquisition or a universal
    # production quota. Follow only the gallery's actual next-page link.
    while url and url not in seen:
        if not _safe(url) or urlsplit(url).path!=urlsplit(NOAA).path:break
        seen.add(url)
        try:raw=transport.get(url,{'videos.fisheries.noaa.gov'},2_000_000)
        except Exception as exc:
            report['error']=type(exc).__name__;break
        rows,next_page=marine_pages(raw,url,queries)
        report['pages'].append({'url':url,'leads':len(rows)})
        for row in rows:leads[row['page']]=row
        url=next_page
    report['leads']=sorted(leads.values(),key=lambda x:-x['score'])
    return report
