"""Refine combined claim durations using original, SHA-bound measured word timestamps.
No new audio, transcription, estimates or invented seconds. Refuse ambiguous anchors.
"""
from __future__ import annotations
import json,math,os
from pathlib import Path
from src.v4.formatos import duracoes_medidas_e407 as DM

def refine(units, durations, words, *, normalize, diagnostic=None):
    result=dict(durations); changes=[]
    sequence=[(normalize(x['w']),x['start'],x['end']) for x in words if normalize(x['w'])]
    toks=[x[0] for x in sequence]
    if any(not all(type(t) in (int,float) and math.isfinite(t) for t in x[1:]) or x[1]<0 or x[2]<x[1] for x in sequence):
        raise ValueError('E409-MEASURED-WORDS')
    def matches(s):
        return [i for i in range(len(toks)-len(s)+1) if toks[i:i+len(s)]==s] if len(s)>=3 else []
    def prefix_with_one_edit(prefix):
        # Keep the first audible word anchored. Only one ASR error inside
        # the next five tokens is permitted; never invent a word timestamp.
        if len(prefix)<5:return []
        def edit1(a,b):
            if len(a)==len(b):return sum(x!=y for x,y in zip(a,b))<=1
            if len(a)>len(b):a,b=b,a
            return len(b)==len(a)+1 and any(b[:i]+b[i+1:]==a for i in range(len(b)))
        return sorted({i for i in range(len(toks)) for n in (len(prefix)-1,len(prefix),len(prefix)+1)
                       if i+n<=len(toks) and toks[i]==prefix[0] and edit1(prefix[1:],toks[i+1:i+n])})
    pairs=[]
    for (ka,a),(kb,b) in zip(list(units.items()),list(units.items())[1:]):
        if a['fact']!=b['fact']:continue
        ta,tb=a['text'],b['text'];ha,hb,hj=DM.chave(ta),DM.chave(tb),DM.chave(ta+' '+tb)
        if diagnostic is not None:
            diagnostic.append({'units':[ka,kb],'individual_s':[durations.get(ha),durations.get(hb)],'combined_s':durations.get(hj)})
        if ha in durations or hb in durations or hj not in durations:continue
        pairs.append((ka,kb,ta,tb,ha,hb,hj))
    from collections import Counter
    count=Counter(k for a,b,*_ in pairs for k in (a,b))
    for ka,kb,ta,tb,ha,hb,hj in pairs:
        if count[ka]!=1 or count[kb]!=1:continue
        length=durations[hj]
        if type(length) not in (int,float) or not math.isfinite(length) or length<=0:continue
        a=[normalize(x) for x in ta.split() if normalize(x)]
        b=[normalize(x) for x in tb.split() if normalize(x)]
        aa,bb,zz=matches(a[:4]),matches(b[:4]),matches(b[-3:])
        method='ORIGINAL_MEASURED_WORD_START'
        if not aa:
            aa=prefix_with_one_edit(a[:6]);method='ORIGINAL_MEASURED_WORD_START_ONE_ASR_EDIT'
        triples=[(i,j,k) for i in aa for j in bb for k in zz if i<j<=k
                 and j-i>=3 and k+3-j>=3 and k+3<=len(sequence)
                 and abs((sequence[k+2][2]-sequence[i][1])-length)<=1.2]
        if diagnostic is not None:
            next(row for row in diagnostic if row['units']==[ka,kb]).update(anchor_counts=[len(aa),len(bb),len(zz)],valid_triples=len(triples),method=method)
        if len(triples)!=1:continue
        i,j,k=triples[0]
        # Require the start of sentence B to be an actual measured word,
        # never a proportional allocation. Preserve the original total.
        first=round(sequence[j][1]-sequence[i][1],3)
        second=round(length-first,3)
        if min(first,second)<.5:continue
        result[ha]=first;result[hb]=second
        changes.append({'units':[ka,kb],'combined_s':length,'split_s':[first,second],
                        'boundary_word_index':j,'method':method})
    return result,changes

def apply(stage):
    from src import voz
    from src.v4.formatos import asset_first_e405 as AF
    from scripts.ensaio_pos_voz_e407 import sha
    stage=Path(stage);v=stage/'voz-preservada'
    wav=v/'narracao48k-raw.wav';p=v/'duracoes-medidas-e407.json'
    pal=voz.ler_medicao(v/'narracao-palavras-medidas.json',wav)
    if pal is None or not p.is_file():raise ValueError('E409-MEASURED-VOICE-MISSING')
    d=json.loads(p.read_text())
    if d.get('schema')!=DM.SCHEMA or d.get('medicao')!='PALAVRAS_MEDIDAS' or d.get('publicar') is not False or d.get('audio_sha256')!=sha(wav):
        raise ValueError('E409-MEASURED-VOICE-BINDING')
    c=json.loads((stage/'revisao.json').read_text())['case']
    m,changes=refine(AF.units(c),d['por_texto'],pal,normalize=voz._norm)
    if changes:
        p.write_text(json.dumps({**d,'por_texto':m,'refinement_e409':changes},ensure_ascii=False))
    print('E409 MEASURED SPLIT '+json.dumps({'changes':changes,'new_voice':False},ensure_ascii=True),flush=True)
    return changes
