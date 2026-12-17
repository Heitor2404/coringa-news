"""Sonda somente leitura da NASA SVS (sem IA, sem chave): mostra o que as rotas oficiais devolvem hoje."""
import re,sys,requests
UA={'User-Agent':'CoringaExplica/QA-Research/1.0'}
def ver(u,n=0):
    r=requests.get(u,headers={**UA,'Range':'bytes=0-1500000'},timeout=30,allow_redirects=False,stream=True)
    print('\n##',r.status_code,u,r.headers.get('Content-Type'),r.headers.get('Content-Range') or r.headers.get('Content-Length'),'->',r.headers.get('Location'))
    if r.status_code in (301,302,307,308) and n<3:return ver(requests.compat.urljoin(u,r.headers['Location']),n+1)
    if 'video' in (r.headers.get('Content-Type') or ''):r.close();return
    t=r.raw.read(1500000,decode_content=True).decode('utf8','replace')
    for m in dict.fromkeys(re.findall(r'[^"\'\s<>]+?\.(?:mp4|webm)[^"\'\s<>]*',t)):print('  midia',m[:200])
    for m in re.finditer(r'(?i)(please give credit|visualization credit|svs id|\bID:? ?\d{4,6}\b|canonical)',t):print('  texto',re.sub(r'\s+',' ',t[max(0,m.start()-60):m.end()+160]))
i=sys.argv[1]
for u in (f'https://svs.gsfc.nasa.gov/{i}/',f'https://svs.gsfc.nasa.gov/api/{i}/',f'https://svs.gsfc.nasa.gov/api/{i}',*sys.argv[2:]):
    try:ver(u)
    except Exception as e:print('ERRO',u,type(e).__name__,str(e)[:200])
