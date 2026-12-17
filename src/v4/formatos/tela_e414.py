"""E414 — AUTORIDADE ÚNICA DE TELA: como cada foto ou vídeo real ocupa o quadro 1080x1920.

Substitui, para mídia real, os palcos quadrado/duplo/integral que encolhiam a imagem para
proteger faixas de texto. Uma câmera virtual 9:16 percorre a fonte por quadros-chave
``[t, cx, cy, s]`` (centro normalizado e escala em px de tela por px da fonte).

Ordem de decisão (a primeira que couber):
  1 COBERTURA   a prova revisada cabe na janela 9:16 -> tela cheia, com avanço leve;
  2 ACOMPANHA   a prova se move no vídeo -> a janela a segue, tela cheia;
    PERCORRE    a prova é um pouco mais larga que a janela -> travelling lento de ponta a ponta;
  3 EMPILHADO   díptico/mosaico -> um painel sobre o outro, tela cheia, comparação preservada;
  4 EXPANSÃO    vídeo comum sem recorte possível e com master Wan pronto -> tela cheia;
  5 APROXIMAÇÃO quadro inteiro e centralizado por um instante (a prova toda aparece) e depois
                avanço até encher a tela no núcleo revisado da prova (ou na região mais informativa). Nada é inventado: serve a
                satélite, foto larga e vídeo técnico;
  6 INTEGRAL    gráfico, tabela, texto: nunca cortado, centralizado na maior escala possível.

``vazio_evitavel`` diz se ainda há espaço vazio que expansão ou outro material resolveria.
Candidato privado: a aprovação visual é sempre humana.
"""
import math,re
from pathlib import Path
from .superficie_divisivel_e409 import _norm

W,H=1080,1920
ESC_MAX=1.8          # fonte 1080p cobre 9:16 com 1,78x; acima disso a perda aparece
ABRE_S,AVANCO_S=.45,.75
VEL_MAX=350          # px/s no travelling: acima disso a leitura se perde
MIN_APROX=2.2
FOLGA=.06            # respiro da prova dentro da janela
GRAFICO=('grafico','graficos','tabela','diagrama','infografico','esquema','placa','letreiro','texto','documento','manchete','legenda','chart','graph','diagram','infographic','table')
TECNICA=('satelite','satelital','satellite','goes','himawari','nesdis','modis','landsat','sentinel','viirs','svs','radar','infravermelho','infrared','timelapse','earth',
         'globo','globe','orbit','mapa','map','simulacao','simulation','visualization','visualizacao','animation','animacao','modelo','model','microscopio','microscope','microscopic')

def _termos(*xs):return set(re.findall('[a-z]+',_norm(' '.join(str(x or '') for x in xs))))
def natureza(need,c):
    """grafico (nunca cortar) | tecnica (nunca gerar) | comum."""
    alvo=str((need or {}).get('mostrar') or '').split('|')[0]
    if _termos(alvo)&set(GRAFICO) or (c.get('original_graphic') is True):return 'grafico'
    return 'tecnica' if _termos(alvo,c.get('titulo'),c.get('categories'),c.get('fonte'))&set(TECNICA) else 'comum'

def _caixa(b):
    return isinstance(b,(list,tuple)) and len(b)==4 and all(type(v) in (int,float) and math.isfinite(v) for v in b) and 0<=b[0]<b[2]<=1 and 0<=b[1]<b[3]<=1

def regioes(entry):
    """[(t, caixa)] da prova revisada. Foto: uma; vídeo: uma por instante observado."""
    d=entry['candidate'].get('decisao') or {};out=[]
    for p in (entry.get('framing') or {}).get('pontos') or []:
        bs=[e.get('bbox') for e in p.get('elementos') or []] or [p.get('area_essencial')]
        if not all(_caixa(b) for b in bs):return []
        out.append((float(p['at']),[min(b[0] for b in bs),min(b[1] for b in bs),max(b[2] for b in bs),max(b[3] for b in bs)]))
    if out:return sorted(out)
    r=d.get('evidencia_direta_normalizada') or d.get('enquadramento_contextual_normalizado') or {}
    return [(0.,list(r['bbox']))] if r.get('escala_origem') in ('xy_0_1','xy_0_1000') and _caixa(r.get('bbox')) else []

def _prende(c,janela):return .5 if janela>=1 else min(max(c,janela/2),1-janela/2)
def preenchimento(kf,w,h):
    s=kf[3];return min(1.,w*s/W)*min(1.,h*s/H)
def media_preenchimento(kfs,w,h,span):
    a=0.
    for x,y in zip(kfs,kfs[1:]+[[span,*kfs[-1][1:]]]):a+=max(0.,y[0]-x[0])*(preenchimento(x,w,h)+preenchimento(y,w,h))/2
    return a/span

_SAL={}
def saliente(path,sha,vw,vh,dentro=None,t=None,span=0.):
    """Centro da janela mais informativa (contraste local, cor rara), sem modelo nem rede."""
    k=(sha,round(vw,3),round(vh,3),tuple(dentro or ()),t,round(span,2))
    if k in _SAL:return _SAL[k]
    import cv2,numpy as np
    if t is None:im=cv2.imread(str(path))
    else:
        v=cv2.VideoCapture(str(path));ims=[]
        for q in (t+.1,t+span*.5,t+span*.95):
            v.set(cv2.CAP_PROP_POS_MSEC,q*1000);ok,x=v.read()
            if ok:ims.append(x)
        v.release();im=ims[len(ims)//2] if ims else None
    if im is None:return None
    n=256;hh=max(64,round(n*im.shape[0]/im.shape[1]));im=cv2.resize(im,(n,hh),interpolation=cv2.INTER_AREA)
    lab=cv2.cvtColor(im,cv2.COLOR_BGR2LAB).astype(np.float32);g=lab[:,:,0]
    borda=np.abs(g-cv2.GaussianBlur(g,(0,0),3));cor=np.linalg.norm(lab-np.median(lab.reshape(-1,3),0),axis=2)
    m=borda/(borda.mean()+1e-3)+.8*cor/(cor.mean()+1e-3)
    if t is not None and len(ims)>1:      # em vídeo, a informação está no que muda
        gs=[cv2.GaussianBlur(cv2.cvtColor(cv2.resize(x,(n,hh),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY),(0,0),2).astype(np.float32) for x in ims]
        mv=sum(np.abs(a-b) for a,b in zip(gs,gs[1:]));m=m+3*mv/(mv.mean()+1e-3)
    m=cv2.GaussianBlur(m,(0,0),4)
    ww,wh=max(8,round(vw*n)),max(8,round(vh*hh));I=cv2.integral(m);b=dentro or [0,0,1,1];best=None
    for y in range(0,hh-wh+1,max(1,(hh-wh)//24 or 1)):
        for x in range(0,n-ww+1,max(1,(n-ww)//48 or 1)):
            cx,cy=(x+ww/2)/n,(y+wh/2)/hh
            if not (b[0]<=cx<=b[2] and b[1]<=cy<=b[3]):continue
            v=(I[y+wh,x+ww]-I[y,x+ww]-I[y+wh,x]+I[y,x])/(ww*wh)*(1-.15*abs(cx-.5))
            if best is None or v>best[0]:best=(v,cx,cy)
    _SAL[k]=(best[1],best[2]) if best else None;return _SAL[k]

_MOS={}
def divisoria(path,sha):
    """Posição da divisória vertical de um díptico, ou None."""
    if sha in _MOS:return _MOS[sha]
    if not Path(path).is_file():return None
    import numpy as np
    from PIL import Image
    with Image.open(path) as im:a=np.asarray(im.convert('L').resize((min(im.size[0],2400),300),Image.Resampling.BOX),dtype=np.float32)
    n=a.shape[1];i0,i1=int(n*.15),int(n*.85);f=(a.std(0)[i0:i1]<6)&(np.abs(a-np.roll(a,6,1)).mean(0)[i0:i1]>18)
    xs=np.where(f)[0];_MOS[sha]=float((xs.mean()+i0)/n) if len(xs) and np.ptp(xs)<n*.03 else None;return _MOS[sha]

def datas_diptico(c):
    """Anos declarados na descrição da própria fonte ("left 2014 and right 2000"); nunca deduzidos."""
    t=_norm(' '.join(str(c.get(k) or '') for k in ('descricao','descricao_integral','titulo')))
    m=re.search(r'\bleft\b\D{0,24}((?:19|20)\d\d)\D{0,40}\bright\b\D{0,24}((?:19|20)\d\d)',t)
    return [m.group(1),m.group(2)] if m and m.group(1)!=m.group(2) else None

def planejar(entry,*,janela=None,span=None,rapido=False):
    """``_planejar`` + E415: moldura de escaneio não entra no quadro e letreiro gravado não sai cortado ao meio."""
    from .moldura_e415 import recortar
    m=None if janela else recortar(entry)
    if m:return m[1](_planejar(m[0],span=span,rapido=rapido))
    q=_planejar(entry,janela=janela,span=span,rapido=rapido);c=entry['candidate'];src=c.get('local_source')
    if rapido or entry.get('kind')!='video' or not src or not Path(src).is_file() or entry.get('expansao'):return q
    from .letreiro_e415 import corrigir,blocos,validar_percurso
    r=[b for _,b in regioes(entry)];n=min(r,key=lambda b:(b[2]-b[0])*(b[3]-b[1])) if r else None
    t0=float((entry.get('window') or {}).get('source_in_seconds') or 0)
    dur=float(span or entry.get('cap') or 3.8)
    if q['modo'] not in ('COBERTURA','APROXIMACAO','PERCORRE','ACOMPANHA'):return q
    sha=c['aquisicao']['sha256']
    candidato=corrigir(q,src,sha,t0,dur,n)
    return validar_percurso(q,candidato,blocos(src,sha,t0,dur),regioes(entry),dur)

def _planejar(entry,*,janela=None,span=None,rapido=False):
    """Decisão de tela para uma opção já aprovada pelos portões canônicos.
    ``janela``: centro [cx,cy] escolhido por verificação semântica (opcional).
    ``rapido``: só geometria (o preenchimento não depende de onde está a saliência)."""
    c=entry['candidate'];a=c['aquisicao'];w,h=a['width'],a['height'];span=float(span or entry.get('cap') or 3.8);n=entry.get('need') or {};nat=natureza(n,c)
    base={'schema':'coringa.tela.v1','sha256':a.get('sha256'),'dims':[w,h],'natureza':nat,'publicar':False,'revisao':'PENDENTE'}
    contem=min(W/w,H/h);cobre=max(W/w,H/h);esc=min(cobre,max(ESC_MAX,contem));reg=regioes(entry);src=c.get('local_source')
    def fim(modo,kfs,**k):
        kfs=[[round(v,5) for v in q] for q in kfs];m=k.pop('preenchimento',None) or media_preenchimento(kfs,w,h,span);pico=max(preenchimento(q,w,h) for q in kfs) if 'paineis' not in k else m
        return {**base,'modo':modo,'camera':kfs,'preenchimento_medio':round(m,3),'preenchimento_pico':round(pico,3),'vazio_evitavel':bool(nat=='comum' and m<.92),**k}
    if entry.get('expansao'):return fim('EXPANSAO',[[0,.5,.5,1.]],preenchimento=1.)
    if nat=='grafico' or (nat=='tecnica' and ((entry.get('framing') or {}).get('modo')=='fonte_integral' or c.get('protect_source_text') is True)):
        # nunca cortar dado: maior escala inteira; aproxima só até a prova revisada, se houver
        return fim('INTEGRAL',[[0,.5,.5,contem],[span,.5,.5,contem]],justificativa='DADO_OU_TEXTO_NAO_RECORTAVEL')
    if entry['kind']=='photo' and src and w/h>=1.5:
        x=divisoria(src,a['sha256'])
        if x:
            ps=[]
            for i,(l,r) in enumerate(((0.,x-.004),(x+.004,1.))):
                pw=(r-l)*w;s=max(W/pw,(H/2)/h)
                if s>ESC_MAX:break
                ps.append({'rect':[0,i*H//2,W,(i+1)*H//2],'camera':[[0,round((l+r)/2,5),.5,round(s,5)],[round(span,3),round((l+r)/2,5),.5,round(s*1.03,5)]],'limites':[round(l,5),round(r,5)]})
            anos=datas_diptico(c)
            if len(ps)==2 and anos:      # comparação no tempo: ordem cronológica e a data de cada lado
                for p,ano in zip(ps,anos):p['data']=ano
                if int(anos[0])>int(anos[1]):
                    ps.reverse()
                    for i,p in enumerate(ps):p['rect']=[0,i*H//2,W,(i+1)*H//2]
            if len(ps)==2:return fim('EMPILHADO',[[0,.5,.5,contem]],paineis=ps,preenchimento=1.)
    # E419: a reviewed still can fill portrait at a bounded higher scale,
    # but only if the entire reviewed union remains visible. Never apply to
    # technical footage, diagrams or unreviewed regions.
    if entry['kind']=='photo' and nat=='comum' and reg:
        from . import art_e419 as ART
        content=ART.content_box(src) if src and not rapido and Path(src).is_file() else None
        if content is not None or rapido or not src:
            portrait=ART.photo_cover((w,h),[b for _,b in reg],span,content=content)
            if portrait:
                kfs=portrait.pop('camera')
                return fim('COBERTURA',kfs,foto_roi_e419=portrait,preenchimento=1.)
    vw,vh=min(1.,W/(w*esc)),min(1.,H/(h*esc))
    cheio=preenchimento([0,0,0,esc],w,h)>=.92
    def cabe(b):return (b[2]-b[0])*(1+FOLGA)<=vw+1e-9 and (b[3]-b[1])<=vh+1e-9
    if reg and cheio and all(cabe(b) for _,b in reg):
        pts=[[min(t,span),_prende((b[0]+b[2])/2,vw),_prende((b[1]+b[3])/2,vh),esc] for t,b in reg if t<span]
        if not pts:
            return fim('INTEGRAL',[[0,.5,.5,contem],[span,.5,.5,contem]],justificativa='SEM_AMOSTRA_NO_CORTE')
        if len(pts)>1 and any(max(p[j] for p in pts)-min(p[j] for p in pts)>.02 for j in (1,2)):
            pts[0][0]=0.
            if pts[-1][0]<span:pts.append([span,*pts[-1][1:]])
            return fim('ACOMPANHA',pts)
        cx,cy=sum(p[1] for p in pts)/len(pts),sum(p[2] for p in pts)/len(pts)
        # avanço leve só quando a prova continua inteira
        z=1.05 if all((b[2]-b[0])*1.11<=vw and (b[3]-b[1])*1.05<=vh for _,b in reg) and esc*1.05<=ESC_MAX*1.02 else 1.
        # A centered zoom must preserve the entire reviewed ROI at its final scale,
        # not merely satisfy a width/height bound at an unrelated center.
        def preserves(scale):
            vx,vy=min(1.,W/(w*scale)),min(1.,H/(h*scale))
            xx,yy=_prende(cx,vx),_prende(cy,vy)
            return all(xx-vx/2<=b[0]+1e-7 and xx+vx/2>=b[2]-1e-7 and yy-vy/2<=b[1]+1e-7 and yy+vy/2>=b[3]-1e-7 for _,b in reg)
        if not preserves(esc*z):z=1.
        if not preserves(esc):
            pts[0][0]=0.
            if pts[-1][0]<span:pts.append([span,*pts[-1][1:]])
            return fim('ACOMPANHA',pts)
        if entry['kind']=='photo' and z==1.:      # foto parada: deriva só na folga que mantém a prova inteira
            b=reg[0][1];l,r=sorted((_prende(b[2]-vw/2,vw),_prende(b[0]+vw/2,vw)));d=min(r-l,40*span/(w*esc))
            if d*w*esc>=20:m=(l+r)/2;return fim('COBERTURA',[[0,m-d/2,cy,esc],[span,m+d/2,cy,esc]])
        return fim('COBERTURA',[[0,cx,cy,esc],[span,cx,cy,esc*z]])
    u=[min(b[0] for _,b in reg),min(b[1] for _,b in reg),max(b[2] for _,b in reg),max(b[3] for _,b in reg)] if reg else None
    nucleo=min((b for _,b in reg),key=lambda b:(b[2]-b[0])*(b[3]-b[1])) if reg else None
    if u and cheio and w/h>=W/H*1.12 and u[2]-u[0]<.97:
        pad=min(FOLGA/2*vw,max(0.,(1-(u[2]-u[0]))/2));x0,x1=_prende(u[0]+vw/2-pad,vw),_prende(u[2]-vw/2+pad,vw);yc=_prende((u[1]+u[3])/2,vh)
        if x1>x0 and (u[3]-u[1])<=vh+1e-9 and (x1-x0)*w*esc/max(.1,span-.6)<=VEL_MAX:
            if abs((nucleo[0]+nucleo[2])/2-x0)<abs((nucleo[0]+nucleo[2])/2-x1):x0,x1=x1,x0      # termina no núcleo da prova
            return fim('PERCORRE',[[0,x0,yc,esc],[.25,x0,yc,esc],[max(.3,span-.35),x1,yc,esc],[span,x1,yc,esc]])
    revisado=[(nucleo[0]+nucleo[2])/2,(nucleo[1]+nucleo[3])/2] if nucleo and nucleo[2]-nucleo[0]<.75 else None
    alvo=janela or revisado or (saliente(src,a['sha256'],vw,vh,u,None if entry['kind']=='photo' else float((entry.get('window') or {}).get('source_in_seconds') or 0),span) if src and not rapido else None) or ([(u[0]+u[2])/2,(u[1]+u[3])/2] if u else [.5,.5])
    cx,cy=_prende(alvo[0],vw),_prende(alvo[1],vh)
    if w/h<W/H*1.12:return fim('COBERTURA',[[0,.5,.5,esc],[span,.5,.5,esc]])
    if not reg and not janela:return fim('INTEGRAL',[[0,.5,.5,contem],[span,.5,.5,contem]],justificativa='SEM_REGIAO_REVISADA')   # sem prova localizada, não se escolhe corte
    if span<MIN_APROX:return fim('INTEGRAL',[[0,.5,.5,contem],[span,.5,.5,contem]],justificativa='CORTE_CURTO_SEM_RECORTE_SEGURO')
    k=[[0,.5,.5,contem],[ABRE_S,.5,.5,contem*1.02],[ABRE_S+AVANCO_S,cx,cy,esc]]
    # depois de cheio, deriva dentro da prova: movimento de leitura, não zoom decorativo
    resto=span-k[-1][0];b=u or [0,0,1,1];dest=_prende(min(max(cx+(1 if cx<(b[0]+b[2])/2 else -1)*min(.10*vw/.3164,.05*resto),b[0]),b[2]),vw)
    if resto>.8 and not (entry['kind']=='video' and revisado):k.append([span,dest,cy,esc])
    return fim('APROXIMACAO',k,janela_origem='VERIFICADA' if janela else 'NUCLEO_REVISADO' if revisado else 'SALIENCIA_LOCAL')

def conferir(tela,sha,dims):
    """Integridade antes do render: vínculo, limites e escala."""
    w,h=dims
    if tela.get('schema')!='coringa.tela.v1' or tela['sha256']!=sha or tuple(tela['dims'])!=(w,h) or tela.get('publicar') is not False:raise ValueError('E414-TELA-VINCULO')
    limite=max(ESC_MAX*1.16,min(W/w,H/h)*1.05)
    if 'foto_roi_e419' in tela:
        from . import art_e419 as ART
        if not ART.check_photo(tela):raise ValueError('E419-PHOTO-ROI')
        limite=ART.PHOTO_MAX+1e-5
    for cam in [tela['camera'],*[p['camera'] for p in tela.get('paineis') or []]]:
        if not cam or cam[0][0]!=0 or any(a[0]>b[0] for a,b in zip(cam,cam[1:])) or any(not all(math.isfinite(v) for v in k) or not 0<=k[1]<=1 or not 0<=k[2]<=1 or not 0<k[3]<=limite for k in cam):raise ValueError('E414-TELA-CAMERA')
    return {k:tela[k] for k in ('schema','sha256','dims','modo','camera','paineis','natureza','vazio_evitavel','justificativa','foto_roi_e419','letreiro') if k in tela}

def fundo(path,video=False,t=0.):
    """Tom das bordas da própria imagem, escurecido: o pouco que sobra nunca é preto chapado."""
    import cv2
    if video:
        v=cv2.VideoCapture(str(path));v.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,im=v.read();v.release();im=im if ok else None
    else:im=cv2.imread(str(path))
    if im is None:return None
    n=max(1,im.shape[0]//20)
    return ['#%02X%02X%02X'%tuple(int(v*.5) for v in f.reshape(-1,3).mean(0)[::-1]) for f in (im[:n],im[-n:])]
