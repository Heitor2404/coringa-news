"""Real public HTML metadata-only proof. No AI, no media files, no credentials.
The URLs are externally discovered benchmark inputs, NOT production templates.
"""
import json,time
from pathlib import Path
from urllib.parse import urlsplit
from src.v4.aquisicao_documental import Transporte,AquisiçãoErro
from src.v4 import descoberta_universal_e407 as U

def main():
    d=json.loads(Path('benchmarks/e407/descoberta_web_publica.json').read_text())
    if d.get('publish') is not False:raise ValueError('E407-PRIVATE')
    hosts={'coast.noaa.gov','www.coast.noaa.gov','www.dvidshub.net','www.energy.gov','videos.fisheries.noaa.gov'}
    t=Transporte(max_http=float('inf'),max_bytes=16_000_000,max_wait=12,max_elapsed=150)
    start=time.monotonic();rows=[];audit=[]
    for topic in d['topics']:
        for page in topic['pages']:
            # Exact public benchmark allowlist; search-result URLs never supply
            # arbitrary hosts to the transport. No media-origin requests here.
            if urlsplit(page).hostname not in hosts or not U.url(page):raise ValueError('E407-BENCHMARK-URL')
            before=t.bytes
            try:
                html=t.get(page,hosts,2_000_000,redirect_policy=lambda a,b:urlsplit(a).hostname==urlsplit(b).hostname)
                found=U.page_media(page,html);rows.extend(found)
                audit.append({'subject':topic['subject'],'host':urlsplit(page).hostname,'status':'HTML_PARSED','leads':len(found),'media_hints':sum(bool(x['media_hint']) for x in found),'bytes':t.bytes-before})
            except (AquisiçãoErro,RuntimeError,OSError,ValueError) as exc:
                audit.append({'subject':topic['subject'],'host':urlsplit(page).hostname,'status':'UNAVAILABLE','reason':str(exc)[:100],'bytes':t.bytes-before})
    result={**U.summary(rows),'pages':audit,'http':t.http,'metadata_bytes':t.bytes,'elapsed_s':round(time.monotonic()-start,2)}
    print('E407 PUBLIC DISCOVERY '+json.dumps(result,ensure_ascii=False),flush=True)
    # A page or link is never counted as video seconds. Require at least one
    # genuine media hint in real HTML; failure is reported, not hidden.
    if result['media_hints']<1:raise SystemExit('E407-NO-REAL-MEDIA-HINT')
if __name__=='__main__':main()
