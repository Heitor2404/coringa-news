"""E415 — moldura de digitalização (rebate de filme, passe-partout, margem de escaneio) não é fotografia.

Fotos de arquivo chegam com tarja preta/branca em volta. Sem medir isso, o plano "cobre a tela" e mostra a moldura.
Só conta como moldura quando está em pelo menos três lados, é estreita e termina numa borda clara: céu estourado,
noite e fundo preto de estúdio, que crescem por um lado ou não têm fim, continuam sendo imagem.
"""
import tempfile
from pathlib import Path
MAX=.12;MIN=.004
_C={}
def area_util(path,sha):
    """[x0,y0,x1,y1] normalizado da fotografia dentro da moldura, ou None."""
    if sha in _C:return _C[sha]
    import cv2,numpy as np
    im=cv2.imread(str(path),cv2.IMREAD_GRAYSCALE);_C[sha]=None
    if im is None:return None
    k=min(1.,900/max(im.shape));im=cv2.resize(im,None,fx=k,fy=k,interpolation=cv2.INTER_AREA);ext=((im<=26)|(im>=232)).astype(np.float32)
    def lado(v):
        n=len(v);fim=0;falha=0
        for i,x in enumerate(v[:int(n*MAX*1.6)]):
            if x>=.72:fim=i+1;falha=0
            else:
                falha+=1
                if falha>max(2,n*.008):break
        else:return None                     # não termina: é conteúdo, não moldura
        dentro=v[fim+2:fim+2+max(3,n//50)]
        return fim/n if MIN<=fim/n<=MAX and len(dentro) and float(np.mean(dentro))<.4 else None
    l,c=ext.mean(1),ext.mean(0);b=[lado(c),lado(l),lado(c[::-1]),lado(l[::-1])]
    if sum(x is not None for x in b)<3:return None
    f=.004;b=[0. if x is None else x+f for x in b]
    _C[sha]=[round(b[0],4),round(b[1],4),round(1-b[2],4),round(1-b[3],4)];return _C[sha]

def _para(b,u):
    q=[(min(max(b[0],u[0]),u[2])-u[0])/(u[2]-u[0]),(min(max(b[1],u[1]),u[3])-u[1])/(u[3]-u[1]),(min(max(b[2],u[0]),u[2])-u[0])/(u[2]-u[0]),(min(max(b[3],u[1]),u[3])-u[1])/(u[3]-u[1])]
    return q if q[2]>q[0] and q[3]>q[1] else None

def recortar(entry):
    """(entry só com a fotografia, voltar(plano)) ou None. Nada é regravado na mídia revisada."""
    c=entry['candidate'];src=c.get('local_source');a=c['aquisicao']
    if entry.get('kind')!='photo' or entry.get('expansao') or not src or not Path(src).is_file() or not a.get('sha256'):return None
    u=area_util(src,a['sha256'])
    if not u:return None
    import cv2
    w,h=a['width'],a['height'];px=[round(u[0]*w),round(u[1]*h),round(u[2]*w),round(u[3]*h)];d={**(c.get('decisao') or {})}
    for k in ('evidencia_direta_normalizada','enquadramento_contextual_normalizado'):
        r=d.get(k)
        if r and r.get('bbox'):
            q=_para(r['bbox'],u)
            if not q:return None             # prova está na moldura: não mexer
            d[k]={**r,'bbox':q}
    dest=Path(tempfile.gettempdir())/'moldura-e415'/(a['sha256']+'.jpg')
    if not dest.is_file():
        im=cv2.imread(str(src))
        if im is None:return None
        dest.parent.mkdir(exist_ok=True);cv2.imwrite(str(dest),im[px[1]:px[3],px[0]:px[2]])
    n={**entry,'candidate':{**c,'local_source':str(dest),'decisao':d,'aquisicao':{**a,'sha256':a['sha256']+'|moldura','width':px[2]-px[0],'height':px[3]-px[1]}}}
    def voltar(q):
        cam=lambda ks:[[k[0],round(u[0]+k[1]*(u[2]-u[0]),5),round(u[1]+k[2]*(u[3]-u[1]),5),k[3]] for k in ks]
        q={**q,'sha256':a['sha256'],'dims':[w,h],'camera':cam(q['camera']),'moldura_fonte':u}
        if q.get('paineis'):q['paineis']=[{**p,'camera':cam(p['camera']),**({'limites':[round(u[0]+x*(u[2]-u[0]),5) for x in p['limites']]} if p.get('limites') else {})} for p in q['paineis']]
        return q
    return n,voltar
