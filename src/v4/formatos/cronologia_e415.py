"""E415 — o vídeo nunca volta no tempo dentro de um plano.

Muitos registros públicos (satélite, timelapse, GIF convertido) são LAÇOS: no fim pulam para o
começo. Se o plano atravessa esse ponto, o espectador vê o fato se desfazer. Detecta, só com os
pixels da própria fonte e sem modelo, o instante em que ela (a) reinicia ou (b) anda para trás
(vai e volta), e devolve até onde o plano pode ir. Cena parada não é reinício.
"""
import subprocess
FPS=8
_C={}

def _quadros(path,sha):
    import numpy as np
    if sha not in _C:
        raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-an','-vf',f'fps={FPS},scale=32:32:flags=area','-t','240','-f','rawvideo','-pix_fmt','rgb24','pipe:1'],timeout=180)
        n=len(raw)//3072;_C[sha]=np.frombuffer(raw,np.uint8)[:n*3072].reshape(n,3072).astype(np.float32)
    return _C[sha]

def reinicios(q):
    """Índices j em que começa trecho já visto: [(j, i, 'REINICIO'|'INVERSAO')]."""
    import numpy as np
    n=len(q);out=[]
    if n<3*FPS:return out
    passo=np.abs(q[1:]-q[:-1]).mean(1);ruido=max(.35,float(np.median(passo)));lim=max(.9,min(2.2,ruido*1.2));k=FPS//2
    sq=(q*q).sum(1)
    for j in range(2*FPS,n-k):
        if out and j-out[-1][0]<2*FPS:continue
        d2=np.maximum(0,sq[:j-2*FPS+1]+sq[j]-2*q[:j-2*FPS+1]@q[j])/3072
        for i in (int(x) for x in np.flatnonzero(d2<=(lim*2)**2)[:48]):
            if np.abs(q[i]-q[j]).mean()>lim:continue
            # entre a 1ª passagem e a volta a cena precisa ter mudado de verdade
            if np.abs(q[i:j]-q[j]).mean(1).max()<max(5.,lim*4):continue
            mov=np.abs(q[j+1:j+k+1]-q[j]).mean()
            ida=np.mean([np.abs(q[i+x]-q[j+x]).mean() for x in range(1,k+1)])
            volta=np.mean([np.abs(q[i-x]-q[j+x]).mean() for x in range(1,k+1)]) if i>=k else 1e9
            salto=passo[j-1]>max(3*ruido,2.5)
            # laço com fusão: volta à ABERTURA da fonte, e um segundo antes a cena era outra
            fusao=i<=FPS and np.abs(q[max(0,j-FPS)]-q[j]).mean()>max(5.,lim*4)
            fica=np.abs(q[j+1:j+k+1]-q[i]).mean()<=lim      # a abertura volta e fica parada
            if (ida<=lim and (salto or fusao)) or (fusao and fica):out.append((j,i,'REINICIO'));break
            if volta<=lim and mov>lim and volta<ida*.6:
                c=(i+j)//2;out.append((c,c,'INVERSAO'));break
    return out

def limite(path,sha,inicio,dur):
    """(segundos utilizáveis a partir de ``inicio``, motivo|None)."""
    try:q=_quadros(path,sha)
    except (OSError,subprocess.SubprocessError,ValueError):return dur,None
    if sha+'r' not in _C:_C[sha+'r']=reinicios(q)
    for j,_,m in sorted(_C[sha+'r']):
        t=j/FPS
        if inicio+.25<t<inicio+dur-1/30:return max(0.,t-1/FPS-inicio),m
    return dur,None

def limitar(entry):
    """Encurta o plano de vídeo antes do reinício; None quando não sobra o mínimo já exigido."""
    if entry.get('kind')!='video':return entry
    c=entry['candidate'];w=entry.get('window') or {};src=c.get('local_source');sha=(c.get('aquisicao') or {}).get('sha256')
    if not src or not sha or type(w.get('source_in_seconds')) not in (int,float):return entry
    cap,m=limite(src,sha,float(w['source_in_seconds']),float(entry['cap']))
    if not m:return entry
    piso=max(1.4,float(entry.get('min') or 0))
    if cap+1e-6<piso:
        # a mudança já foi OBSERVADA antes do reinício? Então basta ir até ela, não até o fim da janela.
        pk=next((j['pacote'] for j in c.get('janelas') or [] if abs(float((j.get('pacote') or {}).get('inicio_s',-9))-float(w['source_in_seconds']))<1e-6),None)
        ix=((pk or {}).get('revisao_assistida') or {}).get('resposta_observada',{}).get('indices_mudanca')
        if not (isinstance(ix,list) and len(ix)==2 and all(type(i) is int and 0<=i<=2 for i in ix) and ix[0]<ix[1]):return None
        visto=(0.,.5,.9)[ix[1]]*float(pk.get('duracao_s') or 0)+.1
        if not 1.4<=max(1.4,visto)<=cap:return None
        entry={**entry,'min':round(max(1.4,visto),3)}
    return {**entry,'cap':int(cap*30)/30,'cronologia':{'motivo':m,'cap_revisado_s':entry['cap'],'publicar':False}}
