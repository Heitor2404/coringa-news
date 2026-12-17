"""Bounded intake of Commons SVGs. No active rendering or execution."""
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlsplit


def fetch(url):
    request=Request(url,headers={'User-Agent':'CoringaDocumentary/1.0 (https://github.com/Heitor2404/coringa-news)'})
    with urlopen(request,timeout=40) as response:
        if urlsplit(response.url).hostname!=urlsplit(url).hostname:raise ValueError('E432_ORIGIN')
        data=response.read(1000001)
        if len(data)>1000000:raise ValueError('E432_OVERSIZE')
        return data


def obtain(filename,author,folder):
    if not filename.endswith('.svg') or not filename.isascii() or not filename.replace('_','').replace('-','').replace('.svg','').isalnum():
        raise ValueError('E432_FILENAME')
    page='https://commons.wikimedia.org/wiki/File:'+filename
    description=fetch(page)
    if author.encode() not in description or b'creativecommons.org/licenses/by/4.0/' not in description:
        raise ValueError('E432_MISSING_LICENSE_OR_AUTHOR')
    m=hashlib.md5(filename.encode(),usedforsecurity=False).hexdigest()
    url=f'https://upload.wikimedia.org/wikipedia/commons/{m[0]}/{m[:2]}/{filename}'
    if url.encode() not in description:raise ValueError('E432_SOURCE_MISMATCH')
    data=fetch(url)
    if b'<svg' not in data[:4000]:raise ValueError('E432_FORMAT')
    folder.mkdir(exist_ok=True,parents=True)
    (folder/filename).write_bytes(data)
    row=dict(source=url,page=page,author=author,license='https://creativecommons.org/licenses/by/4.0/',
             page_sha256=hashlib.sha256(description).hexdigest(),sha256=hashlib.sha256(data).hexdigest(),
             publish=False,coverage_credit=False,status='PENDING_DOCUMENTARY_REVIEW')
    (folder/(filename+'.json')).write_text(json.dumps(row,ensure_ascii=False,indent=2))
    print(json.dumps(row,ensure_ascii=False))


if __name__=='__main__':
    for i in (1,2):
        obtain(f'Pumped_Storage_Hydroelectric_Power_Plant_0{i}-ja.svg','Σ64',Path('stage_atlas/e432'))
