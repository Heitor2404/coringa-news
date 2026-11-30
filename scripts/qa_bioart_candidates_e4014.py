"""Source selection before full render. Acquire only exact bounded PNGs and preserve originals."""
import json,hashlib,subprocess
from pathlib import Path
from io import BytesIO
from urllib.parse import quote
import requests
from PIL import Image,ImageDraw
ROOT=Path('qa_bioart_e4014')
def acquire(r):
    # Commons stores exact filename under md5 path, using bytes from NIH source recorded on file page.
    h=hashlib.md5(r['filename'].encode()).hexdigest()
    url='https://upload.wikimedia.org/wikipedia/commons/'+h[0]+'/'+h[:2]+'/'+quote(r['filename'])
    with requests.get(url,headers={'User-Agent':'CoringaExplica-ScientificReview/1.0 (educational asset review)'},timeout=(10,30),stream=True,allow_redirects=False) as res:
        res.raise_for_status()
        if res.status_code!=200:raise ValueError('HTTP_'+str(res.status_code))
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
def main():
    ROOT.mkdir(exist_ok=True);records=json.loads(Path('benchmarks/e401/bioart_candidates.json').read_text())['assets'];report={'publish':False,'assets':[],'errors':[]}
    sheet=Image.new('RGB',(900,420),'#101820');d=ImageDraw.Draw(sheet)
    for i,r in enumerate(records):
        try:
            url,raw,im=acquire(r);sha=hashlib.sha256(raw).hexdigest()
            f=ROOT/(r['name']+'.png');f.write_bytes(raw)
            meta={'publish':False,'source':r,'download':url,'sha256':sha,'bytes':len(raw),'alpha':im.getextrema()[3],'commercial_clearance':'pending','visual_approval':'PENDING'}
            m=ROOT/(r['name']+'.json');m.write_text(json.dumps(meta,ensure_ascii=False,indent=2))
            tag='review-bioart-'+sha[:24]
            subprocess.run(['bash','scripts/arquivar_cofre_review.sh',tag,str(f),str(m)],check=True)
            meta['archive']=tag;report['assets'].append(meta)
            im.thumbnail((270,320));sheet.paste(im,(i*300+(300-im.width)//2,55+(320-im.height)//2),im);d.text((i*300+10,15),'NIH BioArt '+str(r['entry']),fill='white')
        except (ValueError,requests.RequestException,subprocess.SubprocessError,OSError) as e:
            report['errors'].append({'id':r['name'],'error':str(e)[:250]})
        (ROOT/'bioart.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    sheet.save(ROOT/'bioart-contact.jpg',quality=90)
    assert not report['errors'],report['errors']
if __name__=='__main__':main()
