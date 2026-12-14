"""Word-synchronous captions, keeping the original phrase and editorial anchors.

Measured timestamps only. No interpolation, speech generation or rewriting.
The existing w/hl contract remains intact for semantic consumers; display is
orthographic presentation only, s/e are absolute measured voice intervals.
"""
import math
from . import legenda_sync as LS

def anexar_tempos(grupos, palavras, duracao, contexto=None):
    if not grupos or not palavras or not math.isfinite(duracao) or duracao<=0:
        raise ValueError('E409-LEGENDA-SEM-MEDICAO')
    if sum(len(g['words']) for g in grupos)!=len(palavras):
        raise ValueError('E409-LEGENDA-CONTAGEM')
    display=LS.caixa_frase(palavras,*LS.nomes_do_plano(contexto)) if contexto else palavras
    out=[];i=0;previous=-1.
    for g in grupos:
        row=[]
        for w in g['words']:
            m=palavras[i];d=display[i];i+=1
            s,e=m.get('s'),m.get('e')
            if w['w']!=m['w'] or any(type(v) not in (int,float) or not math.isfinite(v) for v in (s,e)):
                raise ValueError('E409-LEGENDA-VINCULO')
            if not 0<=s<e<=duracao+.081 or s<previous or s<g['start']-.081 or e>g['end']+.2:
                raise ValueError('E409-LEGENDA-TEMPO')
            # Clip only to the existing phrase envelope and never create speech.
            a=max(s,g['start']);b=min(e,g['end'],duracao)
            if b<=a:raise ValueError('E409-LEGENDA-INTERVALO')
            row.append({**w,'display':d['w'],'s':a,'e':b})
            previous=s
        # At most one current spoken word even if measured intervals overlap.
        for a,b in zip(row,row[1:]):
            a['e']=min(a['e'],b['s'])
            if a['e']<=a['s']:raise ValueError('E409-LEGENDA-SOBREPOSICAO')
        out.append({**g,'words':row})
    return out
