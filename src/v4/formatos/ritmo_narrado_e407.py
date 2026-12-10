"""Shared measured speech rhythm. Preserve the audio and reviewed visual capacity.
Long quiet intervals are diagnostics, not permission to cut speech or stretch media.
"""
import math

def medir(fala, words, *, passo=.01, minimo=.5):
    if not math.isfinite(passo) or passo<=0 or not math.isfinite(minimo) or minimo<=0 or not len(fala) or not any(fala):
        raise ValueError('E407-RITMO-SEM-FALA')
    end=len(fala)*passo
    marks=[(float(w['s']),float(w['e'])) for w in words]
    if not marks or any(not 0<=a<b<=end+.05 for a,b in marks):
        raise ValueError('E407-RITMO-PALAVRAS')
    intervals=[]
    i=0
    while i<len(fala):
        if fala[i]:
            i+=1
            continue
        j=i+1
        while j<len(fala) and not fala[j]:j+=1
        a,b=i*passo,j*passo
        if b-a+1e-9>=minimo:
            # A quiet interval is eligible for a cut only between measured
            # words. A low-energy consonant within a word is NOT a safe cut.
            left=max((e for s,e in marks if e<=a+.04),default=None)
            right=min((s for s,e in marks if s>=b-.04),default=None)
            safe_a=max(a,left) if left is not None else a
            safe_b=min(b,right) if right is not None else b
            interior=i>0 and j<len(fala)
            safe=interior and left is not None and right is not None and safe_b-safe_a>=.15 and not any(s<safe_b and e>safe_a for s,e in marks)
            intervals.append({'start':round(a,4),'end':round(b,4),'duration':round(b-a,4),
                              'kind':'interior' if interior else ('opening' if i==0 else 'closing'),
                              'safe_cut':[round(safe_a,4),round(safe_b,4)] if safe else None})
        i=j
    quiet=sum(x['duration'] for x in intervals)
    return {'publish':False,'duration_s':round(end,4),'long_quiet_s':round(quiet,4),
            'long_quiet_fraction':round(quiet/end,4),'intervals':intervals,'audio_changed':False,
            'semantic_approval':False}

def preferir(alvo, tolerancia, report, fps=30):
    """Choose the middle of a verified quiet gap near the claim boundary.
    Keep the ORIGINAL tolerance band; never widen evidence/speech constraints.
    """
    options=[]
    for p in report.get('intervals',[]):
        q=p.get('safe_cut')
        if not q:continue
        a,b=q
        lo=max(math.ceil(a*fps),alvo-tolerancia)
        hi=min(math.floor(b*fps),alvo+tolerancia)
        if lo>hi:continue
        # Prefer a cut inside the silence immediately adjoining the claim,
        # not a different quiet interval several words away.
        if min(abs(alvo-a*fps),abs(alvo-b*fps))>tolerancia:continue
        t=min(hi,max(lo,round((a+b)*fps/2)))
        options.append((abs(alvo-b*fps),abs(alvo-t),t))
    return min(options)[2] if options else alvo
