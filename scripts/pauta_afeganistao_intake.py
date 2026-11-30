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
 'medico':{'page':'https://www.pexels.com/video/a-doctor-writing-on-the-paper-8375490/','credit':'Tima Miroshnichenko / Pexels','license':'Pexels License','kind':'video','scope':'ILUSTRAÇÃO: mãos anotando; não é registro do Afeganistão ou da denúncia','portrait_required':True},
 'estudo':{'page':'https://www.pexels.com/video/student-writing-in-her-notebook-6929091/','credit':'Pexels contributor (verify author on source page)','license':'Pexels License','kind':'video','scope':'ILUSTRAÇÃO: mãos e caderno; não é aluna afegã identificada','portrait_required':True},
 'farah':{'page':'https://www.dvidshub.net/image/238020/prt-probes-pressing-needs-facing-farah-girls-school','url':'https://d1ldvf68ux039x.cloudfront.net/thumbs/photos/1001/238020/1000w_q95.jpg','credit':'Karl Wiest / DVIDS','license':'Public domain declared','kind':'photo','scope':'ARQUIVO: Farah, 2010, sala de aula, não fechamento de escolas em 2026'},
 'zabul':{'page':'https://www.dvidshub.net/video/71512/afghanistan-girls-school','credit':'US Air Forces Central / DVIDS','license':'Public domain declared','kind':'video','scope':'ARQUIVO: Zabul, 2009, preparação de escola feminina; não situação atual'},
 'clinica':{'page':'https://www.dvidshub.net/video/46025/womens-health-b-roll','credit':'Sgt. Jennifer Emmons / DVIDS','license':'Public domain declared','kind':'video','scope':'ARQUIVO: clínica feminina em 2004; usar somente planos sem pacientes identificáveis'},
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
        else:
            assert 'Free to use' in txt or 'Pexels License' in txt
        if 'url' not in r:
            # Only explicit public MP4 URLs in publisher page/player; no guessed paths.
            strings=html.decode('utf8','replace').replace('\\/','/')
            if host=='www.dvidshub.net':
                vid=page.split('/')[4]
                player=get('https://www.dvidshub.net/video/embed/'+vid,3_000_000,{host})
                strings+=' '+player.decode('utf8','replace').replace('\\/','/')
                hosts={'media-cdn.dvidshub.net','d1ldvf68ux039x.cloudfront.net'}
            else:hosts={'videos.pexels.com','player.vimeo.com','www.pexels.com'}
            urls=list(dict.fromkeys(re.findall(r'https://[^"\'<>\\\s]+?\.mp4(?:\?[^"\'<>\\\s]*)?',strings)))
            urls=[x.replace('&amp;','&') for x in urls if urlsplit(x).hostname in hosts]
            if host=='www.pexels.com':
                urls=[x for x in urls if urlsplit(x).hostname=='videos.pexels.com']
                # Prefer explicit HD portrait variants over 4k files.
                urls.sort(key=lambda u:(not bool(re.search(r'720[_x]1280|1080[_x]1920',u)), '2160' in u,'3840' in u))
            if not urls:raise RuntimeError('NO_PUBLIC_MEDIA_VARIANT')
            r['url']=urls[0]
        u=r['url'];allowed={'videos.pexels.com','media-cdn.dvidshub.net','d1ldvf68ux039x.cloudfront.net'}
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
