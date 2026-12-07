"""Resolve only explicitly offered institutional download controls.
No guessed playback endpoint, credential extraction, DRM or narrative reuse.
This is acquisition evidence, not a rights decision or a film candidate.
"""
import re
from urllib.parse import urlsplit,urljoin
from bs4 import BeautifulSoup
from src.v4.fontes_catalogos_e405 import _safe

NOAA_HOSTS={'videos.fisheries.noaa.gov','media.fisheries.noaa.gov','www.fisheries.noaa.gov'}
# Exact hostnames for public Brightcove delivery, plus tightly scoped service domains.
def media_host(host):
    return bool(host and (host in NOAA_HOSTS or host.endswith('.brightcove.com') or host.endswith('.brightcovecdn.com') or host.endswith('.bcove.video') or re.fullmatch(r'bcbolt[a-z0-9-]+\.akamaihd\.net',host)))

def permitted_variant(url):
    try:
        u=urlsplit(url)
        return u.scheme=='https' and media_host(u.hostname) and not u.username and not u.password and u.port in (None,443) and not u.fragment and bool(re.search(r'\.(mp4|mov|webm)$',u.path,re.I))
    except (ValueError,TypeError):return False

def broll_page(page):
    return _safe(page) and bool(re.fullmatch(r'/detail/(?:videos/[^/]+/)?video/\d+/b-roll(?:%3[aA]|:|-)[^/]+',urlsplit(page).path,re.I))

def eligible_downloads(page,html):
    """Called with the HTTP or rendered DOM. Links only, not hidden scripts."""
    if not broll_page(page):raise ValueError('INSTITUCIONAL_PAGINA')
    soup=BeautifulSoup(html,'html.parser')
    body=soup.get_text(' ',strip=True)
    if not re.search(r'B-roll packages are in the public domain',body,re.I):raise ValueError('INSTITUCIONAL_POLITICA')
    out=[]
    for a in soup.find_all('a',href=True):
        label=' '.join((a.get_text(' ',strip=True),str(a.get('aria-label') or ''),str(a.get('title') or ''))).strip()
        if not (re.search(r'\bdownload\b',label,re.I) or a.has_attr('download')):continue
        url=urljoin(page,a['href'])
        if permitted_variant(url) and url not in out:out.append(url)
    return out

def public_browser_links(page):
    """Render a public official page and read actual visible download anchors.
    No logins, cookies exported, API keys, hidden manifests or guessed endpoints.
    Prevent playback and media prefetch; download through accounted transport.
    """
    if not broll_page(page):raise ValueError('INSTITUCIONAL_PAGINA')
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=['--autoplay-policy=user-gesture-required'])
        try:
            context=browser.new_context(accept_downloads=False)
            def route(r):
                u=urlsplit(r.request.url)
                # Public page scripts and styles may be needed to render the control;
                # forbid all media loads and non-HTTPS/local network targets.
                host=u.hostname or ''
                allowed=(host in NOAA_HOSTS or media_host(host) or host.endswith('.brightcove.net') or host.endswith('.boltdns.net'))
                if u.scheme!='https' or not allowed or r.request.resource_type in ('media','image','font') or permitted_variant(r.request.url):
                    return r.abort()
                return r.continue_()
            context.route('**/*',route)
            tab=context.new_page()
            response=tab.goto(page,wait_until='domcontentloaded',timeout=35000)
            if response is None or response.status!=200 or not broll_page(tab.url):raise ValueError('INSTITUCIONAL_BROWSER_HTTP')
            tab.wait_for_timeout(6500)
            if not re.search(r'B-roll packages are in the public domain',tab.locator('body').inner_text(),re.I):raise ValueError('INSTITUCIONAL_POLITICA')
            links=[]
            for a in tab.locator('a[href]').all():
                if not a.is_visible():continue
                label=' '.join([a.inner_text(),a.get_attribute('aria-label') or '',a.get_attribute('title') or ''])
                if not (re.search(r'\bdownload\b',label,re.I) or a.get_attribute('download') is not None):continue
                url=urljoin(tab.url,a.get_attribute('href'))
                if permitted_variant(url) and url not in links:links.append(url)
            return links
        finally:browser.close()

def resolve(page,transport,browser=None):
    if not broll_page(page):raise ValueError('INSTITUCIONAL_PAGINA')
    raw=transport.get(page,{'videos.fisheries.noaa.gov'},3_000_000,
                      redirect_policy=lambda a,b:broll_page(b) and re.search(r'/video/(\d+)/',a).group(1)==re.search(r'/video/(\d+)/',b).group(1))
    links=eligible_downloads(page,raw)
    mode='LINK_OFICIAL'
    if not links and browser is not None:
        links=[u for u in browser(page) if permitted_variant(u)];mode='CONTROLE_PUBLICO_RENDERIZADO'
    return {'page':page,'page_sha256':__import__('hashlib').sha256(raw).hexdigest(),'mode':mode,
            'variants':list(dict.fromkeys(links)),'status':'SLATE_REVIEW_REQUIRED' if links else 'NO_EXPLICIT_DOWNLOAD',
            'publish':False,'coverage_credit':False}

def download(receipt,transport,dest):
    """Download an offered file; preserve its complete bytes and probe decode.
    The slate and all permit/third-party requirements must still be reviewed.
    """
    import subprocess,json
    from pathlib import Path
    if receipt.get('publish') is not False or receipt.get('coverage_credit') is not False or not broll_page(receipt.get('page','')) or receipt.get('status')!='SLATE_REVIEW_REQUIRED':raise ValueError('INSTITUCIONAL_RECIBO')
    url=next((u for u in receipt.get('variants',[]) if permitted_variant(u)),None)
    if not url:raise ValueError('INSTITUCIONAL_SEM_ARQUIVO')
    host=urlsplit(url).hostname
    dest=Path(dest)
    transfer=transport.get_file(url,{host},600_000_000,dest,
                               redirect_policy=lambda a,b:permitted_variant(b) and urlsplit(a).hostname==urlsplit(b).hostname)
    try:
        meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(dest)],timeout=30))
        video=next(s for s in meta['streams'] if s['codec_type']=='video')
        duration=float(meta['format']['duration'])
        if not 0<duration<=1800 or min(video['width'],video['height'])<700:raise ValueError('INSTITUCIONAL_QUALIDADE')
        subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(dest),'-map','0:v:0','-f','null','-'],check=True,timeout=240)
        return {**transfer,'duration_s':duration,'width':video['width'],'height':video['height'],'decode':True,'rights':'SLATE_REVIEW_REQUIRED','publish':False,'coverage_credit':False}
    except Exception:
        dest.unlink(missing_ok=True);raise
