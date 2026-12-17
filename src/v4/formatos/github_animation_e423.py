"""Asset-specific commercial rights, immutable upstream blobs and bounded discovery.
A repository licence is NOT proof that its released videos or third-party assets are licensed.
Unknown, NC, ND and not-yet-supported SA assets never become candidates. No arbitrary code execution.
"""
import hashlib,json,re
from pathlib import Path
from urllib.parse import quote
from .escala_cartografica_e409 import norm

CATALOG=Path(__file__).resolve().parents[3]/'benchmarks/e423/github_assets.json'
LICENSES={'CC0-1.0':'CC0','CC-BY-4.0':'CC BY 4.0'}
def entries():
    d=json.loads(CATALOG.read_text(encoding='utf8'))
    if d.get('schema')!='coringa.github.asset.catalog.v1':raise ValueError('E423-CATALOG')
    return d['assets']
def valid(r):
    if not isinstance(r,dict):return False
    if r.get('license') not in LICENSES:return False
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',str(r.get('repo',''))):return False
    if any(not re.fullmatch('[a-f0-9]{40}',str(r.get(k,''))) for k in ('commit','blob','license_blob')):return False
    for k in ('path','license_path'):
        v=r.get(k)
        if not isinstance(v,str) or not re.fullmatch(r'[A-Za-z0-9_./ -]+',v) or any(p in ('','.','..') for p in v.split('/')):return False
    return (Path(r['path']).suffix.lower() in ('.mp4','.webm','.ogv','.mov')
            and type(r.get('size')) is int and 0<r['size']<=120_000_000
            and all(isinstance(r.get(k),str) and len(r[k].strip())>=5 for k in ('license_clause','author','scope'))
            and isinstance(r.get('terms'),list) and bool(r['terms']) and all(isinstance(x,str) and len(norm(x))>=4 for x in r['terms']))
def candidate(r):
    if not valid(r):raise ValueError('E423-ASSET-RIGHTS')
    base='https://github.com/'+r['repo']+'/blob/'+r['commit']+'/'
    url='https://raw.githubusercontent.com/'+r['repo']+'/'+r['commit']+'/'
    license_url='https://creativecommons.org/publicdomain/zero/1.0/' if r['license']=='CC0-1.0' else 'https://creativecommons.org/licenses/by/4.0/'
    return {'fonte':'github_animation','source_id':'github-'+r['blob'],'github_asset':r,'pagina':base+quote(r['path']),
            'url':url+quote(r['path']),'licenca':LICENSES[r['license']],'licenca_url':license_url,
            'autor_integral':r['author'],'credito':r['author']+' · '+LICENSES[r['license']],
            'titulo':r['scope'],'restricoes':'','natureza_preliminar':'REPRESENTACAO_DECLARADA',
            'direitos':'DECLARACAO_INDIVIDUAL_PENDENTE_AUDITORIA','estado':'PISTA_ANIMACAO_NAO_INSPECIONADA'}
def discover(n):
    text=norm(' '.join([str(n.get('sujeito','')),str(n.get('mostrar','')),*(str(x) for x in (n.get('pesquisa') or {}).get('consultas_en',[]))]))
    return [candidate(r) for r in entries() if valid(r) and any(re.search(r'(?<!\w)'+re.escape(norm(term))+r'(?!\w)',text) for term in r['terms'])]
def licensed(c):
    r=c.get('github_asset')
    return valid(r) and r in entries() and c==candidate(r)
def blob(data):
    return hashlib.sha1(('blob '+str(len(data))+'\0').encode()+data).hexdigest()
def verify_license(c,t):
    if not licensed(c):raise ValueError('E423-ASSET-NOT-ALLOWLISTED')
    r=c['github_asset']
    u='https://raw.githubusercontent.com/'+r['repo']+'/'+r['commit']+'/'+quote(r['license_path'])
    data=t.get(u,{'raw.githubusercontent.com'},128_000)
    if blob(data)!=r['license_blob'] or r['license_clause'] not in data.decode('utf8'):
        raise ValueError('E423-LICENSE-BLOB-OR-SCOPE')
    return {'schema':'coringa.github.asset.rights.v1','asset_blob':r['blob'],'commit':r['commit'],
            'repo':r['repo'],'path':r['path'],'license':r['license'],'license_blob':r['license_blob'],
            'license_sha256':hashlib.sha256(data).hexdigest(),'license_url':u,'scope':'ASSET_SPECIFIC_DECLARATION',
            'commercial_allowed':True,'publish':False}
def verify_file(c,path):
    if not licensed(c):raise ValueError('E423-ASSET-NOT-ALLOWLISTED')
    r=c['github_asset'];p=Path(path)
    if p.stat().st_size!=r['size']:raise ValueError('E423-ASSET-SIZE')
    h=hashlib.sha1(('blob '+str(r['size'])+'\0').encode())
    with p.open('rb') as f:
        for data in iter(lambda:f.read(1024*1024),b''):h.update(data)
    if h.hexdigest()!=r['blob']:raise ValueError('E423-ASSET-BLOB')

def repository_leads(query,t):
    """Discover publicly licensed repositories, not individual video rights.
    No clone, execution, API token or unmetered request. Metadata cannot enter
    the planner; a reviewed immutable asset record is still required.
    """
    from urllib.parse import urlencode
    query=' '.join(str(query).split())[:96]
    if not query:return []
    out={}
    for license_key in ('cc0-1.0','cc-by-4.0'):
        u='https://api.github.com/search/repositories?'+urlencode({'q':query+' animation license:'+license_key,'per_page':5})
        result=json.loads(t.get(u,{'api.github.com'},512_000))
        for row in result.get('items',[])[:5]:
            name=row.get('full_name','');lic=(row.get('license') or {}).get('spdx_id')
            if row.get('private') is not False or row.get('archived') is True or lic not in LICENSES or not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',name):continue
            out[name]={'repo':name,'repository_license':lic,'status':'ASSET_RIGHTS_UNVERIFIED','publish':False,'coverage_credit':False}
    return list(out.values())
