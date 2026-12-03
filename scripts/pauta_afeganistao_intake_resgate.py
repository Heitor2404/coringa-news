"""Assisted newsroom intake, not an automatic rights or visual approval.
One bounded public download per candidate, portrait-first, no bypass of login/rate limits."""
import base64,hashlib,json,os,re,subprocess
from pathlib import Path
from urllib.parse import urlsplit
from io import BytesIO
import requests
from bs4 import BeautifulSoup
from PIL import Image,ImageDraw
ROOT=Path('qa_afeganistao')
CASES={
 'escrita':{'page':'https://mixkit.co/free-stock-video/hand-of-a-man-writing-on-a-sheet-on-a-39855/','credit':'Mixkit / clip 39855','license':'Mixkit Stock Video Free License','kind':'video','scope':'ILUSTRAÇÃO: mão escrevendo em escritório; não é registro médico nem do Afeganistão','portrait_required':True},
 'hospital':{'page':'https://www.dvidshub.net/image/9154201/paktia-provincial-hospital-afghanistan-struggles-with-lack-electricity','url':'https://d1ldvf68ux039x.cloudfront.net/thumbs/photos/2507/9154201/1000w_q95.jpg','credit':'Fred W. Baker III / DoD via DVIDS','license':'Public domain declared','kind':'photo','scope':'ARQUIVO: hospital provincial em Gardez, Paktia, 2009; não é Balkh nem denúncia atual'},
}
HEAD={'User-Agent':'CoringaExplica/1.0 (editorial review)'}
def get(url,limit,hosts):
    assert urlsplit(url).scheme=='https' and urlsplit(url).hostname in hosts
    with requests.get(url,headers=HEAD,stream=True,timeout=(10,45),allow_redirects=False) as rr:
        if rr.status_code!=200:raise RuntimeError('HTTP '+str(rr.status_code))
        out=bytearray()
        for x in rr.iter_content(65536):
            out.extend(x)
            if len(out)>limit:raise ValueError('SIZE_LIMIT')
        return bytes(out)
def main():
    case=os.environ['MEDIA_CASE'];r={'publish':False,**CASES[case],'case':case,'review':'PENDING','errors':[]};ROOT.mkdir(exist_ok=True)
    try:
        page=r['page'];host=urlsplit(page).hostname
        html=get(page,6_000_000,{host});r['page_sha256']=hashlib.sha256(html).hexdigest()
        soup=BeautifulSoup(html,'html.parser');txt=soup.get_text(' ',strip=True)
        if host=='www.dvidshub.net':
            assert 'PUBLIC DOMAIN' in txt.upper()
        elif host=='mixkit.co':
            assert 'Mixkit Stock Video Free License' in txt and 'commercial or personal use' in txt
        else:
            raise ValueError('UNSUPPORTED_PROVIDER')
        if 'url' not in r:
            # Only a published free download link, never a watermarked preview.
            from urllib.parse import urljoin
            links=[]
            for el in soup.find_all(['a','input','button','option']):
                for key,val in el.attrs.items():
                    if not isinstance(val,str):continue
                    if '.mp4' not in val or 'download' not in val.lower():continue
                    u=urljoin(page,val)
                    if urlsplit(u).hostname=='assets.mixkit.co' and 'preview' not in u.lower():
                        links.append(u)
            links=list(dict.fromkeys(links))
            links.sort(key=lambda u:('1080' not in u,'720' not in u))
            if not links:raise RuntimeError('NO_EXPLICIT_FREE_DOWNLOAD')
            r['url']=links[0]
        u=r['url'];allowed={'assets.mixkit.co','d1ldvf68ux039x.cloudfront.net'}
        data=get(u,90_000_000,allowed)
        src=ROOT/('source.jpg' if r['kind']=='photo' else 'source.mp4');src.write_bytes(data)
        r.update(bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),file=src.name)
        if r['kind']=='photo':
            with Image.open(src) as im:
                r['dimensions']=list(im.size);im.thumbnail((900,700));im.convert('RGB').save(ROOT/'contact.jpg',quality=85)
            assert min(r['dimensions'])>=600
        else:
            m=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(src)]))
            v=next(s for s in m['streams'] if s['codec_type']=='video');dur=float(m['format']['duration'])
            w,h=v['width'],v['height'];r.update(dimensions=[w,h],duration_s=dur,portrait=h>w)
            assert dur>=3 and min(w,h)>=600
            if r.get('portrait_required'):assert h>w,'NOT_NATIVE_PORTRAIT'
            subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(src),'-map','0:v:0','-f','null','-'],check=True)
            sheet=Image.new('RGB',(900,1000),'#111');d=ImageDraw.Draw(sheet);times=[round((dur-.3)*i/8,3) for i in range(9)]
            for i,t in enumerate(times):
                im=Image.open(BytesIO(subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(src),'-frames:v','1','-f','image2pipe','-vcodec','png','-']))).convert('RGB')
                im.thumbnail((300,305));x=i%3*300;y=i//3*333;sheet.paste(im,(x+(300-im.width)//2,y));d.text((x+8,y+309),f'{t:.2f}s',fill='white')
            sheet.save(ROOT/'contact.jpg',quality=85);r['sample_times']=times
        r['decode']=True
        b=(ROOT/'contact.jpg').read_bytes();(ROOT/'contact-envelope.json').write_text(json.dumps({'mime':'image/jpeg','base64':base64.b64encode(b).decode(),'sha256':hashlib.sha256(b).hexdigest()}))
    except Exception as e:
        r['errors'].append(str(e)[:250]);raise
    finally:
        (ROOT/'acquisition.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
