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
 'escrita':{'page':'https://mixkit.co/free-stock-video/hand-of-a-man-writing-on-a-sheet-on-a-39855/','credit':'Mixkit / clip 39855','license':'Mixkit Stock Video Free License','kind':'video','scope':'ILUSTRAÇÃO: mão escrevendo em escritório, não é registro médico nem do Afeganistão','portrait_required':True},
 'livro':{'page':'https://mixkit.co/free-stock-video/conceptual-video-of-book-pages-21603/','credit':'Mixkit / clip 21603','license':'Mixkit Stock Video Free License','kind':'video','scope':'ILUSTRAÇÃO: páginas de livro, não é registro de escola afegã','portrait_required':True},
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
        # Use the publisher's visible free-download button, not inferred CDN paths.
        # No CAPTCHA, auth, rate-limit bypass, or preview substitution.
        from playwright.sync_api import sync_playwright
        src=ROOT/'source.mp4'
        with sync_playwright() as p:
            browser=p.chromium.launch(channel='chrome',headless=True)
            ctx=browser.new_context(accept_downloads=True)
            tab=ctx.new_page()
            try:
                response=tab.goto(page,wait_until='domcontentloaded',timeout=30000)
                assert response and response.status==200,'PAGE_UNAVAILABLE'
                tab.get_by_text('Mixkit Stock Video Free License',exact=True).first.wait_for(timeout=10000)
                hd=tab.get_by_text('Full HD 1080x1920',exact=True)
                hd.first.click(timeout=10000)
                button=tab.get_by_role('button',name=re.compile(r'^Download Free (?:Full HD )?Video$'))
                if button.count()==0:
                    button=tab.get_by_role('link',name=re.compile(r'^Download Free (?:Full HD )?Video$'))
                assert button.count()==1,'PUBLIC_DOWNLOAD_CONTROL_NOT_UNIQUE'
                with tab.expect_download(timeout=45000) as info:
                    button.click(timeout=10000)
                download=info.value
                assert not download.failure(),'DOWNLOAD_FAILED'
                assert download.suggested_filename.lower().endswith('.mp4'),'NOT_MP4_DOWNLOAD'
                download.save_as(str(src))
                r['download_method']='VISIBLE_FREE_DOWNLOAD_CONTROL'
                r['url']=download.url
            finally:
                ctx.close();browser.close()
        assert 0<src.stat().st_size<=90_000_000,'SIZE_LIMIT'
        data=src.read_bytes()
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
