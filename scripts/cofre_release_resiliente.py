"""Bounded retry of private draft release storage. No clobber or new destination."""
import hashlib,json,re,subprocess,sys,time
from pathlib import Path

REPO='Heitor2404/coringa-cofre'
TRANSIENT=re.compile(r'\bHTTP\s+(?:500|502|503|504)\b',re.I)
# E406: GitHub's secondary (content-creation) limit is temporary by definition
# ("wait a few minutes"); run 48127877449 lost a whole production to it.
SECONDARY=re.compile(r'secondary rate limit|abuse detection',re.I)
LOTE=20

def invoke(args):
    return subprocess.run(['gh',*args],capture_output=True,text=True,timeout=300)

def success(r):
    return r.returncode==0

def transient(r):
    return bool(TRANSIENT.search(r.stderr or '') or SECONDARY.search(r.stderr or ''))

def espera(r,attempt):
    return 75*(attempt+1) if SECONDARY.search(r.stderr or '') else 2**(attempt+1)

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
        if matches:
            rel=matches[0]
            return inventory(rel,run,pause)
        if len(rows)<100:break
    return None

def inventory(rel,run,pause):
    rid=rel.get('id')
    if type(rid) is not int or rid<=0:raise ValueError('COFRE_RELEASE_ID')
    if rel.get('draft') is not True:raise ValueError('COFRE_RELEASE_NAO_PRIVADA')
    assets=[]
    for p in range(1,101):
        batch=json.loads(retry_read(['api',f'repos/{REPO}/releases/{rid}/assets?per_page=100&page={p}'],run,pause))
        if not isinstance(batch,list):raise ValueError('COFRE_ASSETS_INVALIDOS')
        assets.extend(batch)
        if len(batch)<100:break
    else:raise ValueError('COFRE_ASSETS_PAGINACAO_INCOMPLETA')
    return {**rel,'assets':assets}


def exact_release(tag,run,pause,view=None,*,pages=12):
    """Prefer the REST release identity exposed by gh, not a possibly stale list."""
    if view is None:view=run(['release','view',tag,'--repo',REPO,'--json','isDraft,tagName,apiUrl'])
    if success(view):
        v=json.loads(view.stdout)
        if v.get('isDraft') is not True or v.get('tagName')!=tag:raise ValueError('COFRE_TAG_DIVERGENTE')
        url=v.get('apiUrl')
        if url:
            match=re.fullmatch(r'https://api\.github\.com/repos/'+re.escape(REPO)+r'/releases/([1-9][0-9]*)',url,re.I)
            if not match:raise ValueError('COFRE_API_URL_DIVERGENTE')
            rid=int(match[1])
            resp=run(['api',f'repos/{REPO}/releases/{rid}'])
            if success(resp):
                rel=json.loads(resp.stdout)
                if rel.get('id')!=rid or rel.get('tag_name')!=tag:raise ValueError('COFRE_RELEASE_ID_DIVERGENTE')
                return inventory(rel,run,pause)
            if not transient(resp) and not re.search(r'HTTP\s+404',resp.stderr or '',re.I):checked(resp)
    # E409: some sandboxes (agent sessions) refuse GitHub GraphQL, which
    # `gh release view` uses; the REST listing below is the same identity.
    elif not transient(view) and not re.search(r'HTTP\s+404|release not found|GraphQL is not available',view.stderr or '',re.I):checked(view)
    return find_recent(tag,run,pause,pages=pages)


# P17: append-only contract, ONLY for the incremental vault index release.
# Previous immutable deltas/bases of the index may exist remotely; normal
# documentary archives keep the strict "no unexpected asset" contract.
APPEND_ONLY={'review-indice-acervo':re.compile(r'indice-(?:delta|base)-[0-9]+-[0-9]+\.json')}
# P16: content-addressed run objects (obj-<sha256>) and versioned manifests.
APPEND_ONLY_PREFIXO=('review-objetos-',re.compile(
    r'obj-[0-9a-f]{64}(?:\.r[1-7])?|manifesto-[0-9]{6,}(?:-[A-Za-z0-9_]{1,64}-[0-9a-f]{12})?\.json'))

def append_only(tag):
    if tag in APPEND_ONLY:return APPEND_ONLY[tag]
    if tag.startswith(APPEND_ONLY_PREFIXO[0]):return APPEND_ONLY_PREFIXO[1]
    return None

def missing_files(rel,expected,*,append_only=None):
    if rel.get('draft') is not True:raise ValueError('COFRE_RELEASE_NAO_PRIVADA')
    assets=rel.get('assets')
    if not isinstance(assets,list):raise ValueError('COFRE_ASSETS_INVALIDOS')
    names=set()
    for a in assets:
        name=a.get('name')
        if name in names:raise ValueError('COFRE_ASSET_INESPERADO')
        if name not in expected:
            if append_only is not None and isinstance(name,str) and append_only.fullmatch(name):
                names.add(name);continue
            raise ValueError('COFRE_ASSET_INESPERADO')
        path,size,sha=expected[name]
        if a.get('size')!=size or a.get('digest')!='sha256:'+sha:
            raise ValueError('COFRE_ASSET_DIVERGENTE')
        names.add(name)
    return [str(x[0]) for n,x in expected.items() if n not in names]

_COFRE_CONFIRMADO=set()

def confirmar_cofre(run,pause):
    """E406: the vault identity is constant within a process; checking it
    once per run instead of once per persisted object saves one API call per
    object (runs 48141124239/48141200450 exhausted the hourly core limit)."""
    key=run   # the callable itself (kept alive): never an id() reused later
    if key in _COFRE_CONFIRMADO:return
    meta=json.loads(retry_read(['api','repos/'+REPO],run,pause))
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('COFRE_PRIVADO_NAO_CONFIRMADO')
    _COFRE_CONFIRMADO.add(key)

def enviar_direto(rel,expected,run,pause):
    """E406: append-only object upload addressed by the authenticated release
    ID (one request) and verified from the API's own asset receipt (name,
    size, sha256 digest). Avoids gh's tag lookup over every release page and a
    full asset re-listing per object. Returns the updated release, or None when
    the receipt is not conclusive (caller falls back to the verified path)."""
    from urllib.parse import quote
    files=missing_files(rel,expected,append_only=append_only(rel['tag_name']))
    assets=list(rel['assets'])
    for f in files:
        name=Path(f).name;_,size,sha=expected[name]
        url=f"https://uploads.github.com/repos/{REPO}/releases/{rel['id']}/assets?name={quote(name)}"
        for attempt in range(4):
            r=run(['api','--method','POST','-H','Content-Type: application/octet-stream',url,'--input',str(f)])
            if success(r) or not transient(r):break
            pause(espera(r,attempt))
        if not success(r):return None
        try:a=json.loads(r.stdout)
        except ValueError:return None
        if a.get('name')!=name or a.get('size')!=size or a.get('digest')!='sha256:'+sha or type(a.get('id')) is not int:return None
        assets.append(a)
    rel={**rel,'assets':assets}
    if missing_files(rel,expected,append_only=append_only(rel['tag_name'])):return None
    print('COFRE_RELEASE_VERIFICADA',rel['tag_name'],flush=True)
    return rel

def archive(tag,paths,*,run=invoke,pause=time.sleep,known_release=None):
    if not re.fullmatch(r'review-[a-z0-9-]+',tag):raise ValueError('COFRE_TAG')
    confirmar_cofre(run,pause)
    expected={}
    for p in map(Path,paths):
        if not p.is_file() or p.is_symlink() or not p.stat().st_size or p.name in expected:raise ValueError('COFRE_ARQUIVO_INVALIDO')
        with p.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
        expected[p.name]=(p,p.stat().st_size,h)
    if not expected:raise ValueError('COFRE_SEM_ARQUIVOS')
    append=append_only(tag)
    if append is not None and any(not append.fullmatch(n) for n in expected):raise ValueError('COFRE_APPEND_SO_INDICE')
    if known_release is not None and append is None:raise ValueError('COFRE_CACHE_NAO_APPEND_ONLY')
    if known_release is not None:
        if known_release.get('tag_name')!=tag or known_release.get('draft') is not True or type(known_release.get('id')) is not int:raise ValueError('COFRE_CACHE_ESCOPO')
        rel=known_release
        if isinstance(rel.get('assets'),list):
            direto=enviar_direto(rel,expected,run,pause)
            if direto is not None:return direto
            # Inconclusive receipt: refresh by ID and continue on the verified path.
            rel=inventory(rel,run,pause)
    else:
        rel=None
    view=None if known_release is not None else run(['release','view',tag,'--repo',REPO,'--json','isDraft,tagName,apiUrl'])
    if view is None:
        pass
    elif success(view):
        v=json.loads(view.stdout)
        if v.get('isDraft') is not True or v.get('tagName')!=tag:raise ValueError('COFRE_TAG_DIVERGENTE')
        rel=exact_release(tag,run,pause,view)
        if rel is None:raise ValueError('COFRE_RELEASE_NAO_LOCALIZADA')
    elif re.search(r'HTTP\s+404|release not found',view.stderr or '',re.I):
        rel=find_recent(tag,run,pause)
    else:
        checked(view)
    # Retry only transient HTTP errors. Reconcile remote state before every
    # retry. Existing bytes must match exactly; never delete or overwrite.
    # E406: bounded batches (content-creation limit) and progress-aware retries:
    # a successful batch never counts as a failed attempt.
    failures=0;batches=0;limit=4+len(expected)//LOTE
    while failures<4 and batches<=limit:
        batch=[]
        if rel is not None:
            if rel.get('tag_name')!=tag:raise ValueError('COFRE_TAG_DIVERGENTE')
            files=missing_files(rel,expected,append_only=append)
            if not files:
                print('COFRE_RELEASE_VERIFICADA',tag,flush=True);return rel
            batch=files[:LOTE]
            args=['release','upload',tag,*batch,'--repo',REPO]
        else:
            batch=[str(x[0]) for x in expected.values()][:LOTE]
            args=['release','create',tag,*batch,'--repo',REPO,'--draft','--title','Revisão documental privada '+tag,'--notes','Arquivos de trabalho para revisão humana. Não publicados em redes.']
        attempt=failures
        r=run(args)
        if not success(r) and not transient(r) and rel is None:
            # A concurrent writer may have created the release first: adopt it
            # (read-only reconciliation) instead of failing; never recreate.
            rel=exact_release(tag,run,pause)
            if rel is not None:continue
        if not success(r) and not transient(r):checked(r)
        if not success(r):
            failures+=1
            print('COFRE_HTTP_TRANSITORIO tentativa',failures,flush=True)
            pause(espera(r,attempt))
        else:batches+=1
        # A successful upload can precede API visibility. Read-only
        # reconciliation; never issue a second write after ambiguous success.
        for check in range(4 if success(r) else 1):
            # Existing draft identity is already authenticated. Refresh only its
            # asset inventory, not the entire tag lookup and release list.
            rel=inventory(rel,run,pause) if rel is not None else exact_release(tag,run,pause)
            if rel is not None:
                missing=missing_files(rel,expected,append_only=append)
                if not missing:
                    print('COFRE_RELEASE_VERIFICADA',tag,flush=True);return rel
                print('COFRE_RECIBO_PENDENTE',len(expected)-len(missing),'/',len(expected),flush=True)
                # The batch just sent is visible: continue with the next one.
                if success(r) and not set(batch)&set(missing):break
            if success(r) and check<3:pause(2**(check+1))
        else:
            if success(r):raise ValueError('COFRE_RECIBO_INCOMPLETO_APOS_SUCESSO')
    raise RuntimeError('COFRE_TENTATIVAS_ESGOTADAS')

if __name__=='__main__':archive(sys.argv[1],sys.argv[2:])
