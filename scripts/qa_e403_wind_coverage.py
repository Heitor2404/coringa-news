"""Private E403 media intake; source pages, bounded public downloads, actual pixels.
Not a renderer, not an editorial coverage approval. Never use a preview URL as a license.
"""
import base64,hashlib,json,subprocess
from pathlib import Path
from urllib.parse import urljoin,urlsplit,urlencode
from PIL import Image,ImageDraw
from bs4 import BeautifulSoup
from src.v4.aquisicao_documental import Transporte
from src.v4 import politica_aquisicao as PA
from scripts.qa_pesquisa_documental_e246 import sample
from scripts.qa_documentario_geografia_e219 import frame,probe
ROOT=Path('qa_e403_wind')
PAGES={
 'pexels_aerial':('https://www.pexels.com/video/aerial-view-of-wind-turbine-on-rural-landscape-34159260/','1080x1920','registro aéreo contextual de turbina; abertura candidata'),
 'vertical':('https://mixkit.co/free-stock-video/arid-sunny-countryside-with-wind-energy-mills-51789/','1080x1920','parque eólico, plano aéreo contextual'),
 'rotor':('https://mixkit.co/free-stock-video/wind-energy-generator-spinning-windfarm-4481/','1920x1080','rotor em ação; velocidade não medida'),
 'usgs':('https://www.usgs.gov/media/videos/mapping-nations-wind-power-using-us-wind-turbine-database',None,'registro contextual; não usar mapas do vídeo como ATLAS')
}
# Explicit source-page candidates; no theme-specific rendering or guessed URLs.
USGS_CREDITS={'usgs':'USGS Energy Resources Program',
              'usgs_kilauea_fountain':'USGS Hawaiian Volcano Observatory · M. Zoeller'}
PAGES['usgs_kilauea_fountain']=('https://www.usgs.gov/media/videos/january-22-2025-kilauea-episode-5-lava-fountain-high-resolution-video',
                               None,'Historic January 22, 2025 eruption; lava fountain and vent context only')
PAGES['usgs_kilauea_flow']=('https://www.usgs.gov/media/videos/april-1-2025-kilauea-episode-16-lava-fountain-and-flow-video',None,
                            'Aerial episode 16 lava flow on April 1, 2025; candidate only')
USGS_CREDITS['usgs_kilauea_flow']='USGS Hawaiian Volcano Observatory · M. Patrick'
PAGES['usgs_kilauea_timelapse']=('https://www.usgs.gov/media/videos/timelapse-video-episode-16-lava-fountaining',None,'Timelapse episode 16, accelerated time, fountain and cone spatter; not direct proof of crater-floor advance')
USGS_CREDITS['usgs_kilauea_timelapse']='USGS Hawaiian Volcano Observatory'
PAGES['usgs_kilauea_2018_front']=('https://www.usgs.gov/media/videos/kilauea-volcano-slow-moving-lava-flow',None,'20 May 2018 lower East Rift Zone slow lava front; historical distinct event, never April 2025 footage')
USGS_CREDITS['usgs_kilauea_2018_front']='USGS Hawaiian Volcano Observatory / Volcano Hazards Program'
PHOTO_CASES={
 'usgs_kilauea_thermal_pair':('https://www.usgs.gov/media/images/april-1-and-2-2025-thermal-maps-episode-16-summit-activity-kilauea','Comparacao termica de 1 e 2 de abril de 2025; preservar legenda, datas e escala; nao prova filmada de movimento','comparacao_termica'),
 'usgs_kilauea_solidified':('https://www.usgs.gov/media/images/january-24-2025-kilauea-summit-sampling','Amostragem de lava do episódio 5 já solidificada em 24/01/2025; não prova resfriamento em movimento','retorno'),
 'usgs_kilauea_caldera':('https://www.usgs.gov/media/images/april-2-2025-aerial-overview-kilaueas-summit','Vista aérea de Halemaʻumaʻu após episódio 16; não prova movimento','aereo'),
 'usgs_kilauea_tephra':('https://www.usgs.gov/media/images/april-2-2025-aerial-view-eruptive-vents-and-tephra-deposit-kilaueas-summit','Depósito de tefra e respiradouros após episódio 16; não prova queda de fragmentos','deposito'),
}
for ident,(page,scope,need) in PHOTO_CASES.items():
    PAGES[ident]=(page,None,scope)
    USGS_CREDITS[ident]='USGS Hawaiian Volcano Observatory · K. Lynn'
USGS_CREDITS['usgs_kilauea_solidified']='USGS Hawaiian Volcano Observatory · J. Barnett'
USGS_CREDITS['usgs_kilauea_thermal_pair']='USGS Hawaiian Volcano Observatory'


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
        fields={};matched=False
        for x in form.find_all('input'):
            name=x.get('name');v=x.get('value','')
            if not name:continue
            kind=(x.get('type') or '').lower()
            if kind=='hidden' and not any(k in name.lower() for k in ('token','csrf','auth','key')):fields[name]=v
            if kind=='radio':
                label=form.find('label',attrs={'for':x.get('id')}) if x.get('id') else None
                txt=(label.get_text(' ',strip=True) if label else '')+' '+v
                if res in txt.replace(' ','').replace('×','x'):fields[name]=v;matched=True
        if fields and matched:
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
def pexels(page,res,t,out):
    # Explicit public Free download link on the individual page, not API,
    # guessed CDN paths, premium assets or a workaround for a denied request.
    import re
    raw=t.get(page,{'www.pexels.com'},5_000_000)
    soup=BeautifulSoup(raw,'html.parser')
    match=re.fullmatch(r'/video/[a-z0-9-]+-(\d+)/',urlsplit(page).path)
    if not match:raise ValueError('PEXELS-ID')
    ident=match.group(1)
    txt=soup.get_text(' ',strip=True)
    if 'Matthias Groeneveld' not in txt or not any('license' in (a.get('href') or '').lower() and 'free' in a.get_text(' ',strip=True).lower() for a in soup.find_all('a',href=True)):
        raise ValueError('PEXELS-CREDITO-LICENCA')
    links=set()
    for a in soup.find_all('a',href=True):
        u=urljoin(page,a['href']);x=urlsplit(u)
        if x.scheme=='https' and x.hostname=='www.pexels.com' and x.path==f'/download/video/{ident}/' and not x.query and 'free download' in a.get_text(' ',strip=True).lower():
            links.add(u)
    if len(links)!=1:raise ValueError('PEXELS-LINK-PUBLICO-AUSENTE')
    def redirect(a,b):
        x=urlsplit(b)
        return x.hostname=='videos.pexels.com' and x.path.startswith('/video-files/'+ident+'/') and x.path.lower().endswith('.mp4')
    data=t.get(next(iter(links)),{'www.pexels.com','videos.pexels.com'},70_000_000,redirect_policy=redirect)
    p=out/'original.mp4';p.write_bytes(data)
    w,h,d=probe(p)
    if [w,h]!=[int(v) for v in res.split('x')] or not 20<d<40:raise ValueError('PEXELS-FORMATO')
    return p,{'page_sha256':sha(raw),'sha256':sha(data),'bytes':len(data),'dimensions':[w,h],'duration_s':d,'license_declared':'Pexels free license','credit':'Matthias Groeneveld / Pexels','rights_status':'REVIEW_PENDING','public_download':next(iter(links))}
# A persistent editorial source exclusion, based on actual runner evidence.
# Reopening an excluded provider requires an explicit reviewed configuration change.
SOURCE_EXCLUSIONS={
    'pexels_aerial':{'status':'ACCESS_DENIED','run':46569900397,'reason':'HTTP 403'},
    'vertical':{'status':'DOWNLOAD_NOT_DISCOVERED','run':46567738665,'reason':'MIXKIT-DOWNLOAD-PUBLICO-NAO-IDENTIFICADO'},
    'usgs':{'status':'SEMANTIC_REJECTED','run':46567738665,'reason':'Gravacao de interface cartografica, nao filmagem de turbinas'}
}
def review_id(case,run,attempt):
    import re
    # Validate each part before constructing the canonical, portable ID.
    if not re.fullmatch(r'[a-z0-9]+(?:[_-][a-z0-9]+)*',case) or not re.fullmatch(r'[0-9]+',str(run)) or not re.fullmatch(r'[0-9]+',str(attempt)):
        raise ValueError('E403_REVIEW_ID')
    prefix='e403-media' if case.startswith('usgs_kilauea_') else 'e403-wind'
    ident=f'{prefix}-{case.replace("_","-")}-{run}-{attempt}'
    if len(ident)>100:raise ValueError('E403_REVIEW_ID')
    return ident
def classify_failure(events,error):
    statuses={x.get('status') for x in events}
    if statuses & {401,403}:return 'ACCESS_DENIED'
    if 429 in statuses:return 'RATE_LIMITED'
    if 'LINK-PUBLICO' in error or 'DOWNLOAD-PUBLICO' in error:return 'DOWNLOAD_NOT_DISCOVERED'
    if 'LICENCA' in error:return 'LICENSE_UNVERIFIED'
    if 'LIMITE_CONTENT_LENGTH' in error or 'LIMITE_BYTES' in error or 'LIMITE_DECLARADO_ANTES_HTTP' in error or any(x.get('resultado')=='LIMITE_CONTENT_LENGTH' for x in events):return 'FILE_SIZE_LIMIT'
    return 'ACQUISITION_ERROR'
def main(transport=None):
    import os
    case=os.environ['MEDIA_CASE'];page,res,scope=PAGES[case]
    out=ROOT;out.mkdir(exist_ok=True)
    file_cap=PA.PHOTO_CAP if case in PHOTO_CASES else PA.VIDEO_CAP
    t=transport if transport is not None else Transporte(max_http=4,max_bytes=file_cap+6_000_000,max_wait=0,max_elapsed=480)
    if t.max_bytes!=file_cap+6_000_000:raise ValueError('E404-INTAKE-CAP')
    r={'publish':False,'page':page,'case':case,'scope':scope,'review':'PENDING','rights_status':'REVIEW_PENDING','errors':[],'file_byte_cap':file_cap}
    try:
        if case in SOURCE_EXCLUSIONS:
            r['source_exclusion']=SOURCE_EXCLUSIONS[case]
            r['review']='SOURCE_EXCLUDED'
            r['network']=t.resumo()
            write(out/'acquisition.json',r)
            return
        if case in PHOTO_CASES:
            c={'fonte':'usgs_pagina','tipo':'foto','pagina':page,'url':page,'source_id':page,'credito':USGS_CREDITS[case]}
            a,_,p=sample(c,out,t,progressivo=True,max_variantes=1)
            with Image.open(p) as im:
                im.load();assert list(im.size)==[a['width'],a['height']]
                preview=im.copy().convert('RGB');preview.thumbnail((1280,1280))
                preview.save(out/'contact.jpg',quality=90)
            original=out/('original'+p.suffix.lower())
            p.rename(original)
            r.update(a,receipt=c['recibo_usgs'],dimensions=[a['width'],a['height']],credit=c['credito'],
                     license_declared='Public Domain',decode=True,media_type='photo',
                     filename=original.name,need_id=PHOTO_CASES[case][2])
            return
        if case in USGS_CREDITS:
            c={'fonte':'usgs_pagina','tipo':'video','pagina':page,'url':page,'source_id':page,'credito':USGS_CREDITS[case]}
            a,_,p=sample(c,out,t,progressivo=True,max_variantes=1,min_video_px=700)
            r.update(a,receipt=c['recibo_usgs'],dimensions=[a['width'],a['height']],credit=c['credito'],license_declared='Public Domain')
        elif case.startswith('pexels_'):
            p,a=pexels(page,res,t,out);r.update(a)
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
        for original in out.glob('original.*'):original.unlink(missing_ok=True)
        r['review']='BLOCKED_NO_VALIDATED_BYTES'
        r['failure_class']=classify_failure(t.events,str(e))
    finally:
        r['network']=t.resumo();write(out/'acquisition.json',r)
    if r['errors']:raise SystemExit('E403_MEDIA_BLOCKED: '+r['errors'][0])
if __name__=='__main__':main()
