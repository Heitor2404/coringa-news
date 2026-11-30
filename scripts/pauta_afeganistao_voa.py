"""Private source review only; not license approval or publication."""
import base64,hashlib,json,os,subprocess
from pathlib import Path
from urllib.parse import urlsplit,urljoin
from io import BytesIO
import requests
from bs4 import BeautifulSoup
from PIL import Image,ImageDraw
ROOT=Path('qa_afeganistao_voa')
CASES={
 'servicos2026':('https://ir.voanews.com/a/voa-farsi-report-afghanistan-women/8170965.html','VOA Persian (autoria de cada tomada pendente)','2026-07-13','Afeganistão; redução de financiamento e serviços das organizações de mulheres; não é registro de Balkh'),
 'contexto2024':('https://www.voanews.com/a/afghan-girls-and-women-suffer-3-years-after-us-withdrawal/7763559.html','Anita Powell / VOA (autoria de cada tomada pendente)','2024-08-28','Restrições às mulheres após 2021; reportagem de contexto, não registro de Balkh'),
 'escola':('https://www.voanews.com/a/afghan-girls-cling-to-dreams-as-taliban-continue-education-ban/6930230.html','Nazar ul Islam / VOA','2023-01-23','Kabul; educação e restrições'),
 'estudantes':('https://www.voanews.com/a/in-afghanistan-media-students-still-keen-to-learn-despite-taliban-restrictions-/7795895.html','VOA Afghan','2024-09-23','Afeganistão; formação jornalística'),
 'trabalho':('https://www.voanews.com/a/an-afghan-woman-seamstress-inspires-employment-amid-challenges/7225495.html','VOA Afghan','2023-08-15','Herat; oficina de costura e emprego feminino')
}
def download(url,hosts,limit,path=None,receipt=None):
    # Normal publisher CDN redirects, never retry access denials.
    hops=[]
    for attempt in range(4):
        u=urlsplit(url)
        permitted=u.hostname in hosts or (path is not None and (
            u.hostname in ('voa-video.voanews.eu','voa-video.voanews.com','voa-video-ns.voanews.eu','voa-video-ced.akamaized.net')
            or (u.hostname or '').endswith('.voanews.eu')))
        if not (u.scheme=='https' and permitted and not u.username and not u.password and u.port in (None,443)):
            raise ValueError('REDIRECT_HOST_NOT_APPROVED:'+str(u.hostname))
        with requests.get(url,headers={'User-Agent':'CoringaExplica/1.0 (private editorial source review)'},timeout=(10,45),stream=True,allow_redirects=False) as resp:
            hop={'url':url,'http':resp.status_code}
            hops.append(hop)
            if receipt is not None:receipt['download_hops']=hops
            if resp.status_code in (301,302,303,307,308):
                loc=resp.headers.get('Location')
                if not loc:raise ValueError('REDIRECT_WITHOUT_LOCATION')
                hop['location']=loc
                url=urljoin(url,loc)
                continue
            if resp.status_code!=200:raise ValueError('HTTP_'+str(resp.status_code))
            if path and 'text/html' in resp.headers.get('Content-Type','').lower():
                raise ValueError('MEDIA_IS_HTML')
            n=0
            with (path.open('wb') if path else BytesIO()) as f:
                for chunk in resp.iter_content(65536):
                    n+=len(chunk)
                    if n>limit:raise ValueError('SIZE_LIMIT')
                    f.write(chunk)
                if not path:return f.getvalue()
            if receipt is not None:receipt['final_url']=url
            return n
    raise ValueError('REDIRECT_LIMIT')
def main():
    case=os.environ['MEDIA_CASE'];page,credit,date,scope=CASES[case];ROOT.mkdir(exist_ok=True)
    r={'publish':False,'case':case,'page':page,'credit':credit,'date':date,'scope':scope,'rights':'REVIEW_PENDING_EXCLUSIVE_VOA_ONLY','terms':'https://www.voanews.com/p/5338.html','errors':[]}
    try:
        html=download(page,{'www.voanews.com','ir.voanews.com'},6_000_000)
        r['page_sha256']=hashlib.sha256(html).hexdigest()
        soup=BeautifulSoup(html,'html.parser')
        links=list(dict.fromkeys(a['href'] for a in soup.find_all('a',href=True) if '1080p' in a.get_text(' ',strip=True) and urlsplit(a['href']).hostname=='voa-video-ns.akamaized.net'))
        assert len(links)==1,'NO_UNIQUE_PUBLIC_1080_DOWNLOAD'
        url=links[0];r['url']=url
        src=ROOT/'source.mp4';r['bytes']=download(url,{'voa-video-ns.akamaized.net'},90_000_000,src,r)
        meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(src)]))
        v=next(s for s in meta['streams'] if s['codec_type']=='video');dur=float(meta['format']['duration'])
        assert dur>10 and min(v['width'],v['height'])>=720
        subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(src),'-map','0:v:0','-f','null','-'],check=True)
        times=[round((dur-.5)*i/23,3) for i in range(24)]
        sheet=Image.new('RGB',(1280,1200),'#111');d=ImageDraw.Draw(sheet)
        for i,t in enumerate(times):
            im=Image.open(BytesIO(subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(src),'-frames:v','1','-f','image2pipe','-vcodec','png','-']))).convert('RGB')
            im.thumbnail((320,180));x=i%4*320;y=i//4*200;sheet.paste(im,(x+(320-im.width)//2,y));d.text((x+4,y+181),f'{t:.2f}s',fill='white')
        f=ROOT/'contact.jpg';sheet.save(f,quality=80)
        (ROOT/'contact-envelope.json').write_text(json.dumps({'mime':'image/jpeg','base64':base64.b64encode(f.read_bytes()).decode()}))
        r.update(decode=True,dimensions=[v['width'],v['height']],duration_s=dur,sample_times=times,sha256=hashlib.sha256(src.read_bytes()).hexdigest(),file=src.name)
    except Exception as e:
        r['errors'].append(str(e)[:300]);raise
    finally:
        (ROOT/'acquisition.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
