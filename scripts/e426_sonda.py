"""Sonda de metadados no Wikimedia Commons (sem baixar mídia): título, tipo, tamanho, duração e licença comercial.
python -m scripts.e426_sonda <pedido.json> <saida.json>; pedido = {"grupo":{"categorias":[...],"buscas":[...],"mime":"video|image|"}}"""
import json,re,sys,time
import requests
API='https://commons.wikimedia.org/w/api.php';UA={'User-Agent':'CoringaExplica/QA-Research/1.0 (documentary evidence; contact via repository)'}
S=requests.Session();S.headers.update(UA)
def api(**k):
    for i in range(7):
        r=S.get(API,params={'action':'query','format':'json','formatversion':2,**k},timeout=40)
        if r.status_code in(429,503):time.sleep(min(90,max(15*(i+1),int(r.headers.get('Retry-After') or 0) if str(r.headers.get('Retry-After') or '').isdigit() else 0)));continue
        r.raise_for_status();time.sleep(1.5);d=r.json()
        # E451: busca do Commons ocupada responde 200 com "error" e sem "query" (run 51130808332: 3 pautas caíram com KeyError)
        if 'error' in d:
            if re.search('busy|ratelimit|maxlag|readonly|timeout|internal_api',str(d['error'].get('code'))):time.sleep(12*(i+1));continue
            raise RuntimeError('COMMONS-API '+str(d['error'].get('code'))[:80])
        return d
    raise RuntimeError('COMMONS-RATE')
def linhas(**gen):
    d=api(prop='imageinfo',iiprop='url|size|mime|extmetadata',iiextmetadatafilter='LicenseShortName|Artist|ImageDescription|Restrictions',**gen);o=[]
    for p in (d.get('query') or {}).get('pages') or []:
        i=(p.get('imageinfo') or [{}])[0];m=i.get('extmetadata') or {};x=lambda k:re.sub(r'\s+',' ',re.sub('<[^>]+>',' ',str((m.get(k) or {}).get('value') or ''))).strip()
        if i:o.append({'t':p['title'],'mime':i.get('mime'),'w':i.get('width'),'h':i.get('height'),'s':i.get('duration'),'mb':round((i.get('size') or 0)/1e6,1),'lic':x('LicenseShortName'),'autor':x('Artist')[:60],'desc':x('ImageDescription')[:220]})
    return o
def do_tema(consultas,*,max_categorias=6,max_arquivos=400):
    """Acervo de um tema QUALQUER: categorias cujo nome casa com o tema (em qualquer língua) + buscas. Só metadados."""
    v={};cats=[]
    for q in dict.fromkeys(consultas):
        try:
            for z in (api(list='search',srsearch=q,srnamespace=14,srlimit=4).get('query') or {}).get('search') or []:
                if z['title'] not in cats:cats.append(z['title'])
            for x in linhas(generator='search',gsrsearch=q,gsrnamespace=6,gsrlimit=40):v[x['t']]=x
            # vídeo é o que mais falta: busca própria por tipo (E444), sem depender do nome da categoria
            for x in linhas(generator='search',gsrsearch=q+' filetype:video',gsrnamespace=6,gsrlimit=50):v.setdefault(x['t'],x)
        except RuntimeError as e:print('E426-ACERVO-FALHA',q,e,flush=True)
    for c in cats[:max_categorias]:
        try:
            for x in linhas(generator='categorymembers',gcmtitle=c,gcmtype='file',gcmlimit=100):v.setdefault(x['t'],x)
        except RuntimeError as e:print('E426-ACERVO-FALHA',c,e,flush=True)
        if len(v)>=max_arquivos:break
    return {'schema':'coringa.e426.acervo_tema.v1','publicar':False,'credito_cobertura':False,'categorias':cats[:max_categorias],'arquivos':list(v.values())}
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
