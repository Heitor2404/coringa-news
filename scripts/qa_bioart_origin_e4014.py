"""One alternate source: actual NIH origin instead of rate-limited Commons CDN.
Do not retry the CDN or change IP/authentication to evade its rate limit."""
import hashlib
from io import BytesIO
from urllib.parse import urlsplit
import requests
from PIL import Image
from scripts import qa_bioart_candidates_e4014 as B
blocked=False
def acquire(r):
    global blocked
    if blocked:raise ValueError('NIH_ORIGIN_RATE_LIMIT_STOP')
    url=r['origin'];u=urlsplit(url)
    assert u.scheme=='https' and u.netloc=='bioart.niaid.nih.gov' and u.path==f"/api/bioarts/{r['entry']}/files/{r['file']}" and not u.query and not u.fragment
    with requests.get(url,headers={'User-Agent':'CoringaExplica-ScientificReview/1.0'},timeout=(10,30),stream=True,allow_redirects=False) as res:
        if res.status_code in (403,429):
            blocked=True
            raise ValueError('NIH_ORIGIN_BLOCK_'+str(res.status_code))
        if res.status_code!=200:raise ValueError('NIH_ORIGIN_HTTP_'+str(res.status_code))
        data=bytearray()
        for block in res.iter_content(65536):
            data.extend(block)
            if len(data)>2_000_000:raise ValueError('CAP')
    raw=bytes(data)
    if len(raw)!=r['size'] or r.get('sha1') and hashlib.sha1(raw).hexdigest()!=r['sha1']:raise ValueError('SOURCE_PIN')
    with Image.open(BytesIO(raw)) as im:
        if im.format!='PNG' or list(im.size)!=r['dimensions']:raise ValueError('PNG_IDENTITY')
        im.load();rgba=im.convert('RGBA')
    return url,raw,rgba
if __name__=='__main__':
    B.acquire=acquire
    B.main()
