"""Opt-in public player metadata resolution. No cookies, bypass, download or licence inference."""
import re
from urllib.parse import urlsplit

ALLOWED={"videos.fisheries.noaa.gov","oceanexplorer.noaa.gov","www.fisheries.noaa.gov","players.brightcove.net"}
def resolve(page,*,authorized_public_reference=False,extractor=None):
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
    formats=[]
    for f in row.get("formats") or []:
        u=urlsplit(f.get("url") or "")
        if f.get("has_drm") or f.get("vcodec") in (None,"none") or f.get("protocol")!="https" or u.scheme!="https" or not u.hostname or u.username or u.password or u.port not in (None,443):continue
        # Expiring signed media URLs are not persisted as authorized sources.
        formats.append({"format_id":str(f.get("format_id","")),"height":f.get("height"),"width":f.get("width"),"ext":f.get("ext"),"host":u.hostname})
    return {"page":page,"title":str(row.get("title") or "")[:200],"duration":row.get("duration"),"variants":formats[:30],"status":"METADATA_ONLY_RIGHTS_AND_BYTES_PENDING","coverage_credit":False,"download_authorized":False,"publish":False}
