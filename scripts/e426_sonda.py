"""Sonda de metadados no Wikimedia Commons (sem baixar mídia): título, tipo, tamanho, duração e licença comercial.
python -m scripts.e426_sonda <pedido.json> <saida.json>; pedido = {"grupo":{"categorias":[...],"buscas":[...],"mime":"video|image|"}}"""
import json,re,sys,time
import requests
API='https://commons.wikimedia.org/w/api.php';UA={'User-Agent':'CoringaExplica/QA-Research/1.0 (documentary evidence; contact via repository)'}
S=requests.Session();S.headers.update(UA)
def api(**k):
    for i in range(5):
        r=S.get(API,params={'action':'query','format':'json','formatversion':2,**k},timeout=40)
        if r.status_code in(429,503):time.sleep(min(90,max(15*(i+1),int(r.headers.get('Retry-After') or 0) if str(r.headers.get('Retry-After') or '').isdigit() else 0)));continue
        r.raise_for_status();time.sleep(1.5);return r.json()
    raise RuntimeError('COMMONS-RATE')
def linhas(**gen):
    d=api(prop='imageinfo',iiprop='url|size|mime|extmetadata',iiextmetadatafilter='LicenseShortName|Artist|ImageDescription|Restrictions',**gen);o=[]
    for p in (d.get('query') or {}).get('pages') or []:
        i=(p.get('imageinfo') or [{}])[0];m=i.get('extmetadata') or {};x=lambda k:re.sub(r'\s+',' ',re.sub('<[^>]+>',' ',str((m.get(k) or {}).get('value') or ''))).strip()
        if i:o.append({'t':p['title'],'mime':i.get('mime'),'w':i.get('width'),'h':i.get('height'),'s':i.get('duration'),'mb':round((i.get('size') or 0)/1e6,1),'lic':x('LicenseShortName'),'autor':x('Artist')[:60],'desc':x('ImageDescription')[:220]})
    return o
def rodar(ped,out):
    r={}
    for g,q in json.load(open(ped)).items():
        v={};mime=q.get('mime') or ''
        for c in q.get('categorias') or []:
            for nome in [c]+([z['title'].split(':',1)[1] for z in api(list='categorymembers',cmtitle='Category:'+c,cmtype='subcat',cmlimit=60)['query']['categorymembers']] if q.get('sub') else []):
                for x in linhas(generator='categorymembers',gcmtitle='Category:'+nome,gcmtype='file',gcmlimit=200):v[x['t']]=x
        for b in q.get('buscas') or []:
            try:
                for x in linhas(generator='search',gsrsearch=b,gsrnamespace=6,gsrlimit=40):v[x['t']]=x
            except RuntimeError as e:print('E426-SONDA-FALHA',g,b,e,flush=True)
        r[g]=[x for x in v.values() if not mime or re.search(mime,str(x['mime']))];json.dump(r,open(out,'w'),ensure_ascii=False);print('E426-SONDA',g,len(r[g]),flush=True)
    json.dump(r,open(out,'w'),ensure_ascii=False)
if __name__=='__main__':rodar(*sys.argv[1:3])
