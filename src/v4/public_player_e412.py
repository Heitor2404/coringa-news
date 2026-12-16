"""Opt-in public player metadata resolution. No cookies, bypass, download or licence inference."""
import re,json,subprocess
from pathlib import Path
from urllib.parse import urlsplit

ALLOWED={"videos.fisheries.noaa.gov","oceanexplorer.noaa.gov","www.fisheries.noaa.gov","players.brightcove.net"}
def _extract(page,*,authorized_public_reference=False,extractor=None):
    if authorized_public_reference is not True:raise ValueError("PUBLIC_REFERENCE_REQUIRED")
    p=urlsplit(page)
    if p.scheme!="https" or p.hostname not in ALLOWED or p.username or p.password or p.port not in (None,443):raise ValueError("PLAYER_ORIGIN")
    if extractor is None:
        import yt_dlp
        def extractor(url):
            with yt_dlp.YoutubeDL({"skip_download":True,"quiet":True,"no_warnings":True,"noplaylist":True,"socket_timeout":15,"retries":0,"extractor_retries":0,"cachedir":False,"ignoreconfig":True}) as y:
                return y.extract_info(url,download=False)
    row=extractor(page)
    if not isinstance(row,dict) or row.get("_type") in ("playlist","multi_video") or row.get("has_drm") or row.get("availability") not in (None,"public"):
        raise ValueError("RESTRICTED_OR_UNRESOLVED")
    return row

def _variants(row):
    formats=[]
    for f in row.get("formats") or []:
        u=urlsplit(f.get("url") or "")
        if f.get("has_drm") or f.get("vcodec") in (None,"none") or f.get("protocol")!="https" or u.scheme!="https" or not u.hostname or u.username or u.password or u.port not in (None,443):continue
        # Expiring signed media URLs are not persisted as authorized sources.
        formats.append(({"format_id":str(f.get("format_id","")),"height":f.get("height"),"width":f.get("width"),"ext":f.get("ext"),"host":u.hostname},f["url"]))
    return formats

def resolve(page,*,authorized_public_reference=False,extractor=None):
    row=_extract(page,authorized_public_reference=authorized_public_reference,extractor=extractor)
    formats=[meta for meta,_ in _variants(row)]
    return {"page":page,"title":str(row.get("title") or "")[:200],"duration":row.get("duration"),"variants":formats[:30],"status":"METADATA_ONLY_RIGHTS_AND_BYTES_PENDING","coverage_credit":False,"download_authorized":False,"publish":False}

NOAA_CDN={"fastly-signed-us-east-1-prod.brightcovecdn.com"}

def acquire_noaa_broll(page,dest,*,transport=None,extractor=None,authorized_public_reference=False,max_bytes=130_000_000):
    """Only NOAA's public-domain B-roll package, actual bytes through existing transport.
    No authenticated session, no access-control bypass, no persistent signed URL.
    """
    from src.v4.fontes_catalogos_e405 import marine_receipt
    from src.v4.aquisicao_documental import Transporte
    if authorized_public_reference is not True:raise ValueError("PUBLIC_REFERENCE_REQUIRED")
    if not 0<max_bytes<=130_000_000:raise ValueError("PLAYER_BYTE_LIMIT")
    t=transport or Transporte(max_http=5,max_bytes=max_bytes+3_000_000,max_wait=15,max_elapsed=150)
    policy=marine_receipt(page,t)
    if policy["status"] not in ("PLAYER_DOWNLOAD_NOT_EXPOSED","SLATE_REVIEW_REQUIRED"):raise ValueError("NOAA_POLICY")
    row=_extract(page,authorized_public_reference=True,extractor=extractor)
    choices=[(m,u) for m,u in _variants(row) if m["host"] in NOAA_CDN and m["ext"]=="mp4" and isinstance(m["height"],int)]
    if not choices:raise ValueError("NOAA_NO_PUBLIC_MP4")
    meta,url=max(choices,key=lambda x:x[0]["height"])
    path=Path(dest);receipt=t.get_file(url,NOAA_CDN,max_bytes,path)
    try:
        s=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height,codec_name:format=duration","-of","json",str(path)],timeout=30))
        stream=s["streams"][0];duration=float(s["format"]["duration"])
        if duration<2 or stream["width"]!=meta["width"] or stream["height"]!=meta["height"]:raise ValueError("NOAA_MEDIA_MISMATCH")
    except Exception:
        path.unlink(missing_ok=True);raise
    return {"page":page,"page_sha256":policy["page_sha256"],"title":str(row.get("title",""))[:200],"variant":meta,"duration_s":duration,**receipt,"status":"ACQUIRED_PENDING_SLATE_RIGHTS_AND_CANONICAL_REVIEW","license_declared":"NOAA B-roll package public domain policy","coverage_credit":False,"publish":False,"rights_review_pending":True}
