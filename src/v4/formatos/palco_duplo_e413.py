"""E413 — PALCO DUPLO: vídeo horizontal técnico (satélite, globo, timelapse) sem cortar nem gerar.

Em cima, o quadro INTEIRO da fonte; embaixo, o detalhe da região revisada, no mesmo instante.
Nenhum pixel é inventado: para imagem de satélite, mapa animado ou visualização científica a
expansão generativa criaria geografia falsa e é proibida (``expansao_e413.vista_tecnica``).
Candidato privado, pendente de revisão artística humana.
"""
import math

PALCO=1080;FRESTA=6;MIN_DETALHE=380;MAX_AMPLIACAO=1.25

def _regiao(framing,decisao):
    caixas=[]
    for p in (framing or {}).get('pontos') or []:
        caixas+=[e['bbox'] for e in p.get('elementos') or [] if e.get('bbox')] or ([p['area_essencial']] if p.get('area_essencial') else [])
    if not caixas:
        r=(decisao or {}).get('evidencia_direta_normalizada') or (decisao or {}).get('enquadramento_contextual_normalizado') or {}
        if r.get('escala_origem') in ('xy_0_1','xy_0_1000') and r.get('bbox'):caixas=[r['bbox']]
    ok=[b for b in caixas if len(b)==4 and all(type(v) in (int,float) and math.isfinite(v) for v in b) and 0<=b[0]<b[2]<=1 and 0<=b[1]<b[3]<=1]
    if not ok or len(ok)!=len(caixas):return None
    return [min(b[0] for b in ok),min(b[1] for b in ok),max(b[2] for b in ok),max(b[3] for b in ok)]

def geometria(centro,dimensoes):
    w,h=dimensoes
    if min(w,h)<600 or w<1500 or w<=h:return None
    topo=round(PALCO*h/w);det=PALCO-topo-FRESTA
    if det<MIN_DETALHE:return None
    esc=MAX_AMPLIACAO
    vw,vh=PALCO/(w*esc),det/(h*esc)
    if vw>.8 or vh>1:return None            # detalhe precisa mostrar mais que o quadro inteiro
    x=min(max(centro[0]-vw/2,0.),1-vw);y=min(max(centro[1]-vh/2,0.),1-vh)
    return {'janela':[round(x,6),round(y,6),round(x+vw,6),round(y+vh,6)],'topo_px':topo,'detalhe_px':det,'area':(topo+det)/1920}

def da_entrada(entry):
    n=entry.get('need') or {}
    if entry.get('kind')!='video' or n.get('necessidade')!='registro':return None
    a=entry['candidate']['aquisicao'];d=entry['candidate'].get('decisao') or {}
    if not d.get('revisao_id'):return None
    b=_regiao(entry.get('framing'),d)
    if b is None:return None
    g=geometria([(b[0]+b[2])/2,(b[1]+b[3])/2],(a['width'],a['height']))
    return {**g,'sha256':a['sha256'],'revisao_id':d['revisao_id'],'regiao':b,'status':'PRIVATE_CANDIDATE_REVIEW_PENDING'} if g else None

def conferir(duplo,sha,dimensoes):
    g=geometria([(duplo['regiao'][0]+duplo['regiao'][2])/2,(duplo['regiao'][1]+duplo['regiao'][3])/2],dimensoes)
    if duplo.get('sha256')!=sha or not duplo.get('revisao_id') or not g or g['janela']!=duplo['janela']:raise ValueError('E413-PALCO-DUPLO')
    return {'sha256':sha,'janela':g['janela'],'topo_px':g['topo_px'],'detalhe_px':g['detalhe_px']}
