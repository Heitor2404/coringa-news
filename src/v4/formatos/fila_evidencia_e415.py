"""E415 — fila de recuperação de lacunas, pronta para a PRÓXIMA cota de revisão.

Para cada frase sem prova, procura primeiro no acervo já baixado da própria pauta (zero download):
casa metadados da fonte com as consultas da necessidade, descarta o que já foi revisado para ela,
escolhe janelas com mudança real e sem reinício de laço, e ordena pelo que destrava mais filme.
Saída compatível com ``revisao_dirigida_pauta_e409`` (rota ``candidatos``). Não chama modelo, não
dá crédito de cobertura e não aprova nada.
"""
import re,unicodedata
VAZIAS=set('the and for with from that this view image photo video satellite nasa file aerial real mostrar registro'.split())
def _t(*xs):
    s=unicodedata.normalize('NFKD',' '.join(str(x or '') for x in xs)).encode('ascii','ignore').decode().lower()
    return {w for w in re.findall(r'[a-z]{4,}',s)}-VAZIAS

def acervo(report):
    """{sha: candidato} único da pauta, com as necessidades em que cada original já foi revisado."""
    out={}
    for r in report['cobertura']:
        for q in r.get('rodadas') or []:
            for c in q['pesquisa']['candidatos']:
                sha=(c.get('aquisicao') or {}).get('sha256')
                if not sha or not c.get('local_source'):continue
                x=out.setdefault(sha,{'c':c,'revisado':set()})
                if c.get('decisao') or c.get('revisao'):x['revisado'].add(r['necessidade_id'])
    return out

def janelas(c,dur=3.8,maximo=3):
    """Inícios com mais mudança visível, sem atravessar corte nem reinício."""
    import numpy as np
    from . import cronologia_e415 as K
    d=float(c['aquisicao'].get('duration_s') or 0);sha=c['aquisicao']['sha256']
    if d<1.6:return []
    try:q=K._quadros(c['local_source'],sha)
    except Exception:return []
    span=min(dur,d-.1);n=int(span*K.FPS);p=np.abs(q[1:]-q[:-1]).mean(1) if len(q)>1 else np.zeros(1);op=[]
    for i in range(0,max(1,len(q)-n),max(1,K.FPS//2)):
        t=i/K.FPS
        if K.limite(c['local_source'],sha,t,span)[1]:continue
        j=min(len(q)-1,i+n-1);muda=float(np.abs(q[j]-q[i]).mean());cortes=int((p[i:j]>25).sum());op.append((muda-12*cortes,t))
    esc=[]
    for v,t in sorted(op,reverse=True):
        if all(abs(t-u)>=dur*.8 for u in esc):esc.append(round(t,2))
        if len(esc)==maximo:break
    return sorted(esc)

def montar(report,editorial,*,limite=6):
    """[{unidade, necessidade, nucleo, palavras, candidatos}] em ordem de valor."""
    from . import asset_first_e405 as AF
    case=report['case'];u=AF.units(case);p=case['editorial_asset_first'];tri={n['id']:n for n in report['triagem']};ac=acervo(report)
    com=set(editorial.get('reviewed_units') or []);fila=[]
    for i,k in (p.get('review_units') or {}).items():
        n=tri.get(i)
        if k in com or k not in u or n is None:continue
        # só termos da própria necessidade; o tema da pauta inteira casaria tudo com tudo
        assunto=_t(*(p.get('subject_queries') or []));alvo=_t(*((n.get('pesquisa') or {}).get('consultas_en') or []),*(n.get('consultas_en') or []),n.get('sujeito'));esp=alvo-assunto;cs=[]
        mov=n.get('evidencia_visual')=='movimento'
        for sha,x in ac.items():
            c=x['c']
            if i in x['revisado'] or (mov and c.get('tipo')!='video'):continue
            txt=_t(c.get('titulo'),c.get('descricao'),c.get('categories'));s=2*len(esp&txt)+len(alvo&txt)
            if s<3:continue
            js=janelas(c) if c.get('tipo')=='video' else None
            if c.get('tipo')=='video' and not js:continue
            cs.append((s+(1 if mov else 0),{'candidato':{a:b for a,b in c.items() if a not in('aquisicao','local_source','revisao','decisao','janelas','selecao_janela','exploracao_temporal','visao_lote')},'inicios':js,'sha256':sha,'afinidade':s}))
        cs.sort(key=lambda z:-z[0])
        fila.append({'unidade':k,'necessidade':i,'nucleo':k in set(p['core_units']),'palavras':len(u[k]['text'].split()),'acervo':[c for _,c in cs[:2]],'acao':'REVISAR_ACERVO' if cs else 'BUSCAR_FONTE_OU_MAPA'})
    vistos=set();out=[]
    for f in sorted(fila,key=lambda f:(not f['nucleo'],f['acao']!='REVISAR_ACERVO',-f['palavras'])):
        if f['unidade'] in vistos:continue
        vistos.add(f['unidade']);out.append(f)
    return {'schema':'coringa.e415.fila.v1','publicar':False,'credito_cobertura':False,'chamadas_previstas':sum(len(f['acervo'][:1]) for f in out[:limite]),'fila':out[:limite]}

def plano_dirigido(fila,base,caso,chamadas):
    """Fila -> plano de revisão dirigida já limitado ao número de chamadas AUTORIZADO.
    Recusa zero: sem autorização não existe plano executável."""
    import copy
    if type(chamadas) is not int or chamadas<1:raise ValueError('E415-FILA-SEM-AUTORIZACAO')
    p=copy.deepcopy(base);c=p['casos'][caso];nec={}
    for f in fila['fila']:
        if len(nec)>=chamadas:break
        if f['acervo']:nec[f['necessidade']]={'candidatos':[{'inicios':a['inicios'],'candidato':a['candidato']} for a in f['acervo'][:1]]}
    p['limites']={**p['limites'],'chamadas_visao':chamadas};p['casos']={caso:{**{k:v for k,v in c.items() if k!='descoberta'},'necessidades':nec}}
    p['nota']='Plano gerado pela fila E415 a partir do acervo já baixado; executar só dentro da autorização registrada.';return p
