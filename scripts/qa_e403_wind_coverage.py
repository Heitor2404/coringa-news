"""Private E403 media intake; source pages, bounded public downloads, actual pixels.
Not a renderer, not an editorial coverage approval. Never use a preview URL as a license.
"""
import base64,hashlib,json,subprocess
from pathlib import Path
from urllib.parse import urljoin,urlsplit,urlencode
from PIL import Image,ImageDraw
from bs4 import BeautifulSoup
from src.v4.aquisicao_documental import Transporte
from scripts.qa_pesquisa_documental_e246 import sample
from scripts.qa_documentario_geografia_e219 import frame,probe
ROOT=Path('qa_e403_wind')
PAGES={
 'vertical':('https://mixkit.co/free-stock-video/arid-sunny-countryside-with-wind-energy-mills-51789/','1080x1920','parque eólico, plano aéreo contextual'),
 'rotor':('https://mixkit.co/free-stock-video/wind-energy-generator-spinning-windfarm-4481/','1920x1080','rotor em ação; velocidade não medida'),
 'usgs':('https://www.usgs.gov/media/videos/mapping-nations-wind-power-using-us-wind-turbine-database',None,'registro contextual; não usar mapas do vídeo como ATLAS')
}
def sha(b):return hashlib.sha256(b).hexdigest()
def write(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2))
def mixkit(page,res,t,out):
    hosts={'mixkit.co','assets.mixkit.co'}
    raw=t.get(page,{'mixkit.co'},4_000_000)
    soup=BeautifulSoup(raw,'html.parser')
    if 'commercial or personal use' not in soup.get_text(' ',strip=True).lower() or 'stock video free license' not in soup.get_text(' ',strip=True).lower():
        raise ValueError('MIXKIT-LICENCA-NAO-CONFIRMADA')
    # Only the declared free download UI, never the watermarked preview or premium route.
    candidates=[]
    for form in soup.find_all('form'):
        if 'download free video' not in form.get_text(' ',strip=True).lower():continue
        if (form.get('method') or 'get').lower()!='get':continue
        action=urljoin(page,form.get('action') or '')
        u=urlsplit(action)
        if u.hostname!='mixkit.co' or u.scheme!='https' or 'download' not in u.path or u.query:continue
        fields={}
        for x in form.find_all('input'):
            name=x.get('name');v=x.get('value','')
            if not name:continue
            kind=(x.get('type') or '').lower()
            if kind=='hidden' and not any(k in name.lower() for k in ('token','csrf','auth','key')):fields[name]=v
            if kind=='radio':
                label=form.find('label',attrs={'for':x.get('id')}) if x.get('id') else None
                txt=(label.get_text(' ',strip=True) if label else '')+' '+v
                if res in txt.replace(' ','').replace('×','x'):fields[name]=v
        if fields and any(res in str(v).replace(' ','').replace('×','x') for v in fields.values()):
            candidates.append(action+'?'+urlencode(fields))
    for a in soup.find_all('a',href=True):
        label=a.get_text(' ',strip=True).lower();url=urljoin(page,a['href'])
        p=urlsplit(url)
        if 'download free video' in label and p.scheme=='https' and p.hostname in hosts and not p.username and not p.password and 'download' in p.path:
            candidates.append(url)
    candidates=list(dict.fromkeys(candidates))
    if len(candidates)!=1:raise ValueError('MIXKIT-DOWNLOAD-PUBLICO-NAO-IDENTIFICADO')
    url=candidates[0]
    data=t.get(url,hosts,25_000_000,redirect_policy=lambda a,b:urlsplit(b).hostname=='assets.mixkit.co' and urlsplit(b).path.lower().endswith('.mp4'))
    p=out/'original.mp4';p.write_bytes(data)
    w,h,d=probe(p)
    if [w,h]!=[int(x) for x in res.split('x')]:raise ValueError('MIXKIT-RESOLUCAO-DIVERGENTE')
    return p,{'page_sha256':sha(raw),'sha256':sha(data),'bytes':len(data),'dimensions':[w,h],'duration_s':d,'license_declared':'Mixkit Stock Video Free License','credit':'Mixkit; creator individual pending','rights_status':'REVIEW_PENDING'}
def main():
    import os
    case=os.environ['MEDIA_CASE'];page,res,scope=PAGES[case]
    out=ROOT;out.mkdir(exist_ok=True)
    t=Transporte(max_http=4,max_bytes=82_000_000,max_wait=0)
    r={'publish':False,'page':page,'case':case,'scope':scope,'review':'PENDING','rights_status':'REVIEW_PENDING','errors':[]}
    try:
        if case=='usgs':
            c={'fonte':'usgs_pagina','tipo':'video','pagina':page,'url':page,'source_id':page,'credito':'USGS Energy Resources Program'}
            a,_,p=sample(c,out,t,progressivo=True,max_variantes=1,min_video_px=700)
            r.update(a,receipt=c['recibo_usgs'],dimensions=[a['width'],a['height']],credit=c['credito'],license_declared='Public Domain')
        else:
            p,a=mixkit(page,res,t,out);r.update(a)
        w,h,d=probe(p)
        subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(p),'-map','0:v:0','-f','null','-'],check=True)
        # Preserve independent samples, with timestamps, not a guessed editorial window.
        times=[round((d-.25)*i/11,3) for i in range(12)]
        board=Image.new('RGB',(900,4*310),'#111');draw=ImageDraw.Draw(board)
        for i,s in enumerate(times):
            im=frame(p,s,width=640).convert('RGB');im.thumbnail((300,286))
            x=i%3*300;y=i//3*310;board.paste(im,(x+(300-im.width)//2,y))
            draw.text((x+5,y+289),f'{s:.2f}s',fill='white')
        jpg=out/'contact.jpg';board.save(jpg,quality=86)
        write(out/'contact-envelope.json',{'mime':'image/jpeg','base64':base64.b64encode(jpg.read_bytes()).decode()})
        if p!=out/'original.mp4':p.rename(out/'original.mp4')
        r.update(decode=True,sample_times=times)
    except Exception as e:
        r['errors'].append(str(e)[:300])
        (out/'original.mp4').unlink(missing_ok=True)
        r['review']='BLOCKED_NO_VALIDATED_BYTES'
    finally:
        r['network']=t.resumo();write(out/'acquisition.json',r)
    if r['errors']:raise SystemExit('E403_MEDIA_BLOCKED: '+r['errors'][0])
if __name__=='__main__':main()
