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

def explicit_download_label(label):
    """The public control must actually offer a video download."""
    label=' '.join(str(label or '').casefold().split())
    return bool(re.fullmatch(r'download(?: (?:this |the )?(?:original )?video| original)?',label))

def public_browser_links(page,diagnostics=None):
    """Activate only an explicit, visible download control on the B-roll page.
    A normal playback request is never taken as authorization to download.
    No browser cookies/credentials are exported; file transfer remains in the
    accounted transport. Capture a public direct media link, never HLS/DRM.
    """
    if not broll_page(page):raise ValueError('INSTITUCIONAL_PAGINA')
    from playwright.sync_api import sync_playwright
    info=diagnostics if diagnostics is not None else {}
    info.update(visible_controls=0,activated_controls=0,direct_links=0,media_requests_before_control=0,media_requests_after_control=0,blocked_hosts=[],status='BROWSER_PENDING')
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=['--autoplay-policy=user-gesture-required'])
        try:
            context=browser.new_context(accept_downloads=False,service_workers='block')
            links=[];active=False
            def route(r):
                u=urlsplit(r.request.url);host=u.hostname or ''
                allowed=(host in NOAA_HOSTS or media_host(host) or host.endswith('.brightcove.net') or host.endswith('.boltdns.net'))
                if u.scheme!='https' or u.username or u.password or u.port not in (None,443) or not allowed:
                    if host and host not in info['blocked_hosts'] and len(info['blocked_hosts'])<20:info['blocked_hosts'].append(host)
                    return r.abort()
                if permitted_variant(r.request.url):
                    key='media_requests_after_control' if active else 'media_requests_before_control'
                    info[key]+=1
                    # Only capture a navigation/download induced by the clicked
                    # control, not background player playback or preload.
                    if active and r.request.is_navigation_request() and r.request.method=='GET' and r.request.url not in links:links.append(r.request.url)
                    return r.abort()
                if r.request.resource_type in ('media','image','font'):return r.abort()
                return r.continue_()
            context.route('**/*',route)
            tab=context.new_page()
            response=tab.goto(page,wait_until='domcontentloaded',timeout=35000)
            if response is None or response.status!=200 or not broll_page(tab.url):raise ValueError('INSTITUCIONAL_BROWSER_HTTP')
            tab.wait_for_timeout(6500)
            if not re.search(r'B-roll packages are in the public domain',tab.locator('body').inner_text(),re.I):raise ValueError('INSTITUCIONAL_POLITICA')
            # The Gallery download control can be an anchor without a media
            # href, a button, or an element with an accessibility label.
            controls=[]
            for a in tab.locator('a,button,[role="button"]').all():
                if not a.is_visible():continue
                labels=[a.inner_text(),a.get_attribute('aria-label'),a.get_attribute('title')]
                if not any(explicit_download_label(x) for x in labels):continue
                info['visible_controls']+=1
                href=a.get_attribute('href')
                url=urljoin(tab.url,href) if href else ''
                if permitted_variant(url):
                    if url not in links:links.append(url)
                    continue
                controls.append(a)
            info['direct_links']=len(links)
            if not links and controls:
                # One public click per distinct page. Do not repeat when a
                # control fails; diagnostics must preserve the failure.
                active=True
                info['activated_controls']+=1
                try:
                    controls[0].click(timeout=5000,no_wait_after=True)
                except Exception as exc:
                    info['click_error_type']=type(exc).__name__
                tab.wait_for_timeout(3500)
                active=False
            info['status']='EXPLICIT_DOWNLOAD_RESOLVED' if links else ('VISIBLE_CONTROL_NO_DIRECT_FILE' if info['visible_controls'] else 'NO_VISIBLE_DOWNLOAD_CONTROL')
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
