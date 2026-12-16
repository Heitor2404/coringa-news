"""E413 — TRAVESSIA: foto horizontal revisada percorrida inteira, sem recorte cego nem geração.

Problema medido em revisões reais (corais, Aral): fotos com prova aprovada e ROI larga eram
mostradas inteiras (28–37% da tela) e descartadas pelo piso de 45%. O recorte exige que a ROI
caiba na janela; a superfície divisível (E409) só vale para paisagem. Aqui a janela quadrada do
palco E410 começa numa ponta da ROI e termina na outra: a UNIÃO dos quadros mostra 100% da
evidência revisada, na altura inteira.

Não vale para comparação/mecanismo (os lados precisam ser vistos juntos), mapa, gráfico ou
texto. Candidato privado, pendente de revisão artística humana.
"""
import math,re
from .superficie_divisivel_e409 import _norm,MAX_AMPLIACAO

PALCO=1080
VEL_MEDIA_MAX=350.            # px/s na tela; acima disso a leitura se perde
ENTRADA_S,REPOUSO_S=.25,.65   # iguais ao compositor (surfacePan)
MIN_S=2.4
MARGEM=.12
VETO=('comparar','comparacao','contraste','antes','depois','mapa','grafico','diagrama','tabela','esquema','placa','letreiro','texto','documento','infografico','ciclo')

def classificar(need):
    if not isinstance(need,dict) or need.get('necessidade')!='registro' or need.get('papel_visual') in ('comparacao','mecanismo'):return False
    return not set(re.findall('[a-z]+',_norm(str(need.get('mostrar') or '').split('|')[0])))&set(VETO)

def propor(roi,dimensoes):
    """{'from','to','min_s',...} ou None. Exige ROI vinculada e ampliação <= 1,25x."""
    b=(roi or {}).get('bbox');w,h=dimensoes
    if not isinstance(b,list) or len(b)!=4 or any(type(v) not in (int,float) or not math.isfinite(v) for v in b):return None
    x,y,r,q=b
    if not (0<=x<r<=1 and 0<=y<q<=1) or min(w,h)<600 or w/h<=1.15:return None
    s=max(PALCO/w,PALCO/h)
    if s>MAX_AMPLIACAO+1e-9:return None
    vw=PALCO/(w*s)                      # altura sempre inteira em fonte horizontal
    a,e=max(0.,x-MARGEM*(r-x)),min(1.,r+MARGEM*(r-x))
    if e-a<=vw:return None              # cabe parada: caminho existente
    ini,fim=a,e-vw;px=(fim-ini)*w*s
    minimo=max(MIN_S,px/VEL_MEDIA_MAX+REPOUSO_S)
    return {'height':PALCO,'position':[ini/(1-vw),.5],'travessia':[fim/(1-vw),.5],'percurso_px':round(px,1),
            'min_s':math.ceil(minimo*30-1e-6)/30,'status':'PRIVATE_CANDIDATE_REVIEW_PENDING','essential_screen':[0,0,PALCO,PALCO],'modo':'travessia_e413'}

_MOSAICO={}
def mosaico(path,sha):
    """Díptico/painel (duas datas, duas cenas): divisória vertical uniforme de alto a baixo.
    Percorrer um mosaico inverte ou confunde a ordem dos fatos; exige leitura lado a lado."""
    if sha in _MOSAICO:return _MOSAICO[sha]
    import numpy as np
    from PIL import Image
    with Image.open(path) as im:
        W,H=im.size;a=np.asarray(im.convert('L').resize((min(W,2400),300),Image.Resampling.BOX),dtype=np.float32)
    n=a.shape[1];i0,i1=int(n*.15),int(n*.85);desvio=a.std(0);viz=np.abs(a-np.roll(a,6,1)).mean(0)
    faixa=(desvio[i0:i1]<6)&(viz[i0:i1]>18)
    _MOSAICO[sha]=bool(faixa.any());return _MOSAICO[sha]

def da_entrada(entry):
    """Travessia admissível para uma opção já aprovada pelos portões canônicos."""
    if entry.get('kind')!='photo' or not classificar(entry.get('need')):return None
    a=entry['candidate']['aquisicao'];d=entry['candidate'].get('decisao') or {}
    if d.get('representacao_documentada') is True:return None
    roi=d.get('evidencia_direta_normalizada') or d.get('enquadramento_contextual_normalizado') or {}
    if not d.get('revisao_id') or roi.get('escala_origem') not in ('xy_0_1','xy_0_1000'):return None
    q=propor(roi,(a['width'],a['height']))
    if not q or q['min_s']>entry['cap']+1e-9:return None
    src=entry['candidate'].get('local_source')
    try:return None if src and mosaico(src,a['sha256']) else q
    except OSError:return None
