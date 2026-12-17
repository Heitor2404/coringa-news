"""Sonda somente leitura da NASA SVS (sem IA, sem chave): crédito e busca no endereço novo."""
import json,re,requests
UA={'User-Agent':'CoringaExplica/QA-Research/1.0'}
t=requests.get('https://science.nasa.gov/svs/gravity-waves-from-hunga-tonga-eruption/',headers=UA,timeout=30).text
x=re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',re.sub(r'(?s)<(script|style).*?</\1>',' ',t)))
for m in re.finditer(r'(?i)credit|31277|goddard space flight',x):print('TXT',m.start(),x[max(0,m.start()-80):m.end()+160])
for m in list(re.finditer(r'three_geo_sats_1080p15\.mp4',t))[:4]:print('HTML',re.sub(r'\s+',' ',t[max(0,m.start()-350):m.end()+250]))
for u in ('https://science.nasa.gov/wp-json/','https://science.nasa.gov/wp-json/wp/v2/types','https://science.nasa.gov/wp-json/wp/v2/search?search=hunga+tonga&per_page=10','https://science.nasa.gov/svs/?s=hunga+tonga','https://science.nasa.gov/svs/?search=hunga+tonga'):
    try:
        r=requests.get(u,headers=UA,timeout=30);print('\nBUSCA',r.status_code,u,r.headers.get('Content-Type'),len(r.text))
        if 'json' in (r.headers.get('Content-Type') or ''):
            d=r.json();print('J',json.dumps(list(d) if isinstance(d,dict) and 'routes' not in d else [k for k in d.get('routes',{}) if re.search('svs|search|visual',k)] if isinstance(d,dict) else [{k:i.get(k) for k in('title','url','subtype')} for i in d],ensure_ascii=False)[:2500])
        else:print('L',list(dict.fromkeys(re.findall(r'https://science\.nasa\.gov/svs/[a-z0-9-]+/',r.text)))[:15], re.findall(r'<form[^>]*>',r.text)[:4])
    except Exception as e:print('ERRO',u,type(e).__name__,str(e)[:150])
