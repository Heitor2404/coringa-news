"""Bounded retry of private draft release storage. No clobber or new destination."""
import hashlib,json,re,subprocess,sys,time
from pathlib import Path

REPO='Heitor2404/coringa-cofre'
TRANSIENT=re.compile(r'\bHTTP\s+(?:500|502|503|504)\b',re.I)

def invoke(args):
    return subprocess.run(['gh',*args],capture_output=True,text=True,timeout=300)

def success(r):
    return r.returncode==0

def transient(r):
    return bool(TRANSIENT.search(r.stderr or ''))

def checked(r):
    if not success(r):raise RuntimeError('COFRE_GH '+(r.stderr or '')[:500])
    return r.stdout

def retry_read(args,run,pause):
    for i in range(3):
        r=run(args)
        if success(r):return r.stdout
        if not transient(r) or i==2:checked(r)
        pause(2**(i+1))
    raise AssertionError('unreachable')

def find_recent(tag,run,pause,*,pages=1):
    for page in range(1,pages+1):
        rows=json.loads(retry_read(['api',f'repos/{REPO}/releases?per_page=100&page={page}'],run,pause))
        matches=[r for r in rows if r.get('tag_name')==tag]
        if len(matches)>1:raise ValueError('COFRE_TAG_DUPLICADA')
        if matches:return matches[0]
        if len(rows)<100:break
    return None

def missing_files(rel,expected):
    if rel.get('draft') is not True:raise ValueError('COFRE_RELEASE_NAO_PRIVADA')
    assets=rel.get('assets')
    if not isinstance(assets,list):raise ValueError('COFRE_ASSETS_INVALIDOS')
    names=set()
    for a in assets:
        name=a.get('name')
        if name in names or name not in expected:raise ValueError('COFRE_ASSET_INESPERADO')
        path,size,sha=expected[name]
        if a.get('size')!=size or a.get('digest')!='sha256:'+sha:
            raise ValueError('COFRE_ASSET_DIVERGENTE')
        names.add(name)
    return [str(x[0]) for n,x in expected.items() if n not in names]

def archive(tag,paths,*,run=invoke,pause=time.sleep):
    if not re.fullmatch(r'review-[a-z0-9-]+',tag):raise ValueError('COFRE_TAG')
    meta=json.loads(retry_read(['api','repos/'+REPO],run,pause))
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('COFRE_PRIVADO_NAO_CONFIRMADO')
    expected={}
    for p in map(Path,paths):
        if not p.is_file() or p.is_symlink() or not p.stat().st_size or p.name in expected:raise ValueError('COFRE_ARQUIVO_INVALIDO')
        with p.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
        expected[p.name]=(p,p.stat().st_size,h)
    if not expected:raise ValueError('COFRE_SEM_ARQUIVOS')
    view=run(['release','view',tag,'--repo',REPO,'--json','isDraft,tagName'])
    if success(view):
        v=json.loads(view.stdout)
        if v.get('isDraft') is not True or v.get('tagName')!=tag:raise ValueError('COFRE_TAG_DIVERGENTE')
        rel=find_recent(tag,run,pause,pages=12)
        if rel is None:raise ValueError('COFRE_RELEASE_NAO_LOCALIZADA')
    elif re.search(r'HTTP\s+404|release not found',view.stderr or '',re.I):
        rel=find_recent(tag,run,pause)
    else:
        checked(view)
    # Retry only transient HTTP errors. Reconcile remote state before every
    # retry. Existing bytes must match exactly; never delete or overwrite.
    for attempt in range(3):
        if rel is not None:
            if rel.get('tag_name')!=tag:raise ValueError('COFRE_TAG_DIVERGENTE')
            files=missing_files(rel,expected)
            if not files:
                print('COFRE_RELEASE_VERIFICADA',tag,flush=True);return
            args=['release','upload',tag,*files,'--repo',REPO]
        else:
            args=['release','create',tag,*[str(x[0]) for x in expected.values()],'--repo',REPO,'--draft','--title','Revisão documental privada '+tag,'--notes','Arquivos de trabalho para revisão humana. Não publicados em redes.']
        r=run(args)
        if not success(r) and not transient(r):checked(r)
        if not success(r):
            print('COFRE_HTTP_TRANSITORIO tentativa',attempt+1,flush=True)
            pause(2**(attempt+1))
        rel=find_recent(tag,run,pause)
        if rel is not None:
            if not missing_files(rel,expected):
                print('COFRE_RELEASE_VERIFICADA',tag,flush=True);return
        # A successful creation/upload with an invisible receipt must not
        # blindly create another release or reupload ambiguous assets.
        if success(r):raise ValueError('COFRE_RECIBO_INCOMPLETO_APOS_SUCESSO')
    raise RuntimeError('COFRE_TENTATIVAS_ESGOTADAS')

if __name__=='__main__':archive(sys.argv[1],sys.argv[2:])
