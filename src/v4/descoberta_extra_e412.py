"""Keyless footage discovery, metadata only. Independent of the acquisition ledger."""
import json
from urllib.parse import urlencode,urlsplit
from src.v4 import descoberta_universal_e407 as U

def _get(t,host,path,params):
    return json.loads(t.get("https://"+host+path+"?"+urlencode(params),{host},3_000_000))

def loc_video(t,kind,q):
    if kind!="video":return []
    d=_get(t,"www.loc.gov","/film-and-videos/",{"q":q[:160],"fo":"json","c":15})
    if not isinstance(d.get("results"),list):raise ValueError("LOC_RESPONSE")
    out=[]
    for row in d["results"][:15]:
        if not isinstance(row,dict):continue
        page=U.url(row.get("url") or row.get("id"))
        if not page or urlsplit(page).hostname not in ("www.loc.gov","loc.gov") or not urlsplit(page).path.startswith("/item/"):continue
        desc=row.get("description") or ""
        if isinstance(desc,list):desc=" ".join(str(x) for x in desc[:4])
        thumbs=row.get("image_url") or []
        preview=thumbs[0] if isinstance(thumbs,list) and thumbs else None
        x=U.lead(page,"video",row.get("title"),desc,preview=preview,provider="loc_video",license_hint=row.get("rights_advisory"))
        if x:out.append(x)
    return out

def peertube(t,kind,q):
    if kind!="video":return []
    d=_get(t,"sepiasearch.org","/api/v1/search/videos",{"search":q[:160],"count":15,"start":0,"nsfw":"false"})
    if not isinstance(d.get("data"),list):raise ValueError("SEPIA_RESPONSE")
    out=[]
    for row in d["data"][:15]:
        if not isinstance(row,dict) or row.get("nsfw") is True or not isinstance(row.get("duration"),(int,float)) or row["duration"]<2:continue
        # Federated instance URLs stay metadata, never arbitrary download targets.
        lic=row.get("licence") or row.get("license")
        hint=lic.get("label") if isinstance(lic,dict) else None
        x=U.lead(row.get("url"),"video",row.get("name"),row.get("description"),provider="peertube",license_hint=hint)
        if x:out.append(x)
    return out
