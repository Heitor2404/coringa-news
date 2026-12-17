"""E415 — letreiro gravado na fonte (data, satélite, legenda) nunca aparece cortado ao meio.

Acha blocos de texto que ficam PARADOS na imagem enquanto o resto muda (sem OCR, sem modelo) e
ajusta a janela: mostra o bloco inteiro ou o deixa inteiro de fora. Nunca apaga nem cobre."""
_C={}

def blocos(path,sha,t0=0.,dur=3.):
    """[[x0,y0,x1,y1]] normalizados; vazio quando nada é inequívoco."""
    k=(sha,round(t0,2),round(dur,2))
    if k in _C:return _C[k]
    import cv2,numpy as np
    v=cv2.VideoCapture(str(path));ms=[]
    for q in (.06,.35,.65,.94):
        v.set(cv2.CAP_PROP_POS_MSEC,(t0+dur*q)*1000);ok,im=v.read()
        if not ok:continue
        W=960;H=round(W*im.shape[0]/im.shape[1]);g=cv2.cvtColor(cv2.resize(im,(W,H),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
        ms.append((cv2.morphologyEx(g,cv2.MORPH_GRADIENT,np.ones((3,3),np.uint8))>70).astype(np.uint8))
    v.release();out=[]
    if len(ms)>=3:
        H,W=ms[0].shape;fixo=(sum(ms)>=len(ms)-0).astype(np.uint8)
        m=cv2.morphologyEx(fixo,cv2.MORPH_CLOSE,np.ones((3,27),np.uint8));n,_,st,_=cv2.connectedComponentsWithStats(m)
        cs=[]
        for x,y,w,h,_a in st[1:]:
            d=float(fixo[y:y+h,x:x+w].mean())
            if 9<=h<=.075*H and w>=2.6*h and .22<=d<=.85:
                # letras: muitas transições verticais ao longo da linha central
                l=fixo[y+h//2,x:x+w];tr=int(np.abs(np.diff(l.astype(int))).sum())
                if tr>=max(6,.5*w/h*2):cs.append([x/W,y/H,(x+w)/W,(y+h)/H])
        cs.sort()
        for c in cs:          # palavras da mesma linha viram um bloco
            p=next((o for o in out if abs(o[1]-c[1])<.03 and abs(o[3]-c[3])<.03 and c[0]-o[2]<.05),None)
            if p:p[0],p[1],p[2],p[3]=min(p[0],c[0]),min(p[1],c[1]),max(p[2],c[2]),max(p[3],c[3])
            else:out.append(list(c))
    # a ponta de um letreiro some sobre fundo claro: margem de segurança na linha
    out=[[max(0.,float(b[0])-.045),max(0.,float(b[1])-.008),min(1.,float(b[2])+.045),min(1.,float(b[3])+.008)] for b in out]
    _C[k]=out;return out

def cortados(bs,j):
    """Blocos que a janela j=[x0,y0,x1,y1] corta: nem inteiros dentro nem inteiros fora."""
    def r(b):
        a=max(0.,min(b[2],j[2])-max(b[0],j[0]))*max(0.,min(b[3],j[3])-max(b[1],j[1]));t=(b[2]-b[0])*(b[3]-b[1]);return a/t if t else 0
    return [b for b in bs if .02<r(b)<.985]

def ajustar(bs,cx,cy,esc,dims,*,nucleo=None,esc_max=1.92,tela=(1080,1920)):
    """(cx,cy,esc,resolvido). Menor mudança que não corta letreiro e mantém o núcleo da prova."""
    w,h=dims;c0=(cx,cy,esc)
    def jan(x,y,s):
        vw,vh=min(1.,tela[0]/(w*s)),min(1.,tela[1]/(h*s));x=.5 if vw>=1 else min(max(x,vw/2),1-vw/2);y=.5 if vh>=1 else min(max(y,vh/2),1-vh/2)
        return x,y,[x-vw/2,y-vh/2,x+vw/2,y+vh/2]
    def ok(j):return not cortados(bs,j) and (nucleo is None or (nucleo[2]-nucleo[0]>j[2]-j[0]) or (j[0]<=nucleo[0]+.01 and j[2]>=nucleo[2]-.01))
    if not bs or not cortados(bs,jan(*c0)[2]):return (*c0,True)
    melhor=None
    for s in (esc,esc*1.04,esc*1.08,esc*1.12,esc*1.16):
        if s>max(esc_max,esc)+1e-9:break
        for dx in range(-30,31):
            for yy in ((cy,) if s==esc else (0.,cy,1.)):
                x,y,j=jan(cx+dx*.01,yy,s)
                if ok(j):
                    k=abs(x-cx)+3*(s/esc-1)
                    if melhor is None or k<melhor[0]:melhor=(k,x,y,s)
    return (*melhor[1:],True) if melhor else (*c0,False)

def corrigir(plano,path,sha,t0,dur,nucleo=None):
    """Aplica ``ajustar`` às poses em tela cheia de um plano tela_e414. Devolve o plano."""
    if plano['modo'] not in ('COBERTURA','APROXIMACAO','PERCORRE','ACOMPANHA'):return plano
    bs=blocos(path,sha,t0,dur)
    if not bs:return plano
    w,h=plano['dims'];ks=[list(k) for k in plano['camera']];topo=max(k[3] for k in ks);cheias=[i for i,k in enumerate(ks) if k[3]>=topo*.94]
    def janela(k):
        vw,vh=min(1.,1080/(w*k[3])),min(1.,1920/(h*k[3]));return [k[1]-vw/2,k[2]-vh/2,k[1]+vw/2,k[2]+vh/2]
    if not any(cortados(bs,janela(ks[i])) for i in cheias):return plano
    xs={round(ks[i][1],3) for i in cheias};parada=plano['modo']!='PERCORRE' and max(xs)-min(xs)<.12
    if parada:
        i=cheias[0];x,y,s,ok=ajustar(bs,*ks[i][1:],[w,h],nucleo=nucleo)
        if ok:
            for j in cheias:ks[j][1:]=[round(x,5),round(y,5),round(s,5)]
            return {**plano,'camera':ks,'letreiro':'PRESERVADO_OU_FORA'}
    # janela que anda: encurta o percurso até o trecho em que nenhum letreiro é cortado
    vw=min(1.,1080/(w*topo));livres=[x/200 for x in range(201) if vw/2<=x/200<=1-vw/2 and not cortados(bs,janela([0,x/200,ks[cheias[0]][2],topo]))]
    trechos=[]
    for x in livres:
        if trechos and x-trechos[-1][1]<=.0051:trechos[-1][1]=x
        else:trechos.append([x,x])
    alvo=(nucleo[0]+nucleo[2])/2 if nucleo else ks[cheias[-1]][1];lo,hi=min(ks[i][1] for i in cheias),max(ks[i][1] for i in cheias)
    uteis=[t for t in trechos if min(t[1],hi)-max(t[0],lo)>=(.35*(hi-lo) if plano['modo']=='PERCORRE' else -.02) and t[0]-vw/2<=alvo<=t[1]+vw/2]
    if uteis:
        t=max(uteis,key=lambda t:min(t[1],hi)-max(t[0],lo))
        for i in cheias:ks[i][1]=round(min(max(ks[i][1],t[0]),t[1]),5)
        return {**plano,'camera':ks,'letreiro':'PERCURSO_SEM_CORTE'}
    ks=[list(k) for k in plano['camera']]
    # janela que anda: só tirar a faixa inteira de cima/baixo resolve em todos os instantes
    for z in (1.04,1.07,1.1,1.13,1.16):
        s=topo*z
        if s>2.06:break
        vh=min(1.,1920/(h*s))
        for y in (vh/2,.5,1-vh/2):
            novo=[[k[0],min(max(k[1],540/(w*s)),1-540/(w*s)),y,s] if i in cheias else k for i,k in enumerate(ks)]
            # posições intermediárias também contam
            meio=[[0,a[1]+(b[1]-a[1])*u,y,s] for a,b in zip([novo[i] for i in cheias],[novo[i] for i in cheias][1:]) for u in (0,.25,.5,.75,1)] or [novo[cheias[0]]]
            if not any(cortados(bs,janela(k)) for k in meio):
                return {**plano,'camera':[[round(v,5) for v in k] for k in novo],'letreiro':'FORA_DO_QUADRO'}
    return {**plano,'letreiro':'CORTE_INEVITAVEL'}
