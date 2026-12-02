"""Evidence-based cut alternatives within an authorized documentary.
Only explicitly optional visual cuts may disappear. Speech, facts, hook and
mandatory mechanisms remain unchanged. The canonical bridge is still decisive.
"""
from copy import deepcopy


def factual_context_options(case,chosen):
    """Propose removable context only when the complete declared fact has a
    stronger reviewed visual in the same chapter. Never drop action, causal
    explanation, geography, comparison, or a directly required scene.
    """
    if case.get('editorial_fact_first') is not True:return []
    facts={f['id']:f for f in case.get('fatos',[])}
    needs={n['id']:n for n in case['necessidades']}
    out=[]
    for idx,ch in enumerate(case['chapters']):
        ids=ch['needs'];fids=list(dict.fromkeys(f for i in ids for f in needs[i]['fatos']))
        if not fids or any(f not in facts or facts[f].get('fonte')!=ch.get('source') or not facts[f].get('descricao') for f in fids):continue
        # Require that this chapter is written from the exact fact text. A
        # free-form script can contain additional claims not mapped by IDs.
        if ch.get('speech')!=' '.join(facts[f]['descricao'] for f in fids):continue
        for i in ids:
            n=needs[i]
            if i in chosen or (idx==0 and i==ids[0]) or n.get('necessidade')!='registro' or n.get('papel_visual')!='contexto' or n.get('evidencia_visual')!='contexto' or n.get('exigir_evidencia_direta') is True:continue
            anchors=[j for j in ids if j in chosen and chosen[j].get('kind') in ('video','animation_clip') and needs[j].get('papel_visual') in ('acao','mecanismo','consequencia','comparacao') and set(n['fatos'])<=set(needs[j]['fatos'])]
            # Different named subjects/places may carry specific information.
            # Only generic contextual cuts of the very same referent qualify.
            if any(str(needs[j].get('sujeito','')).strip().casefold()==str(n.get('sujeito','')).strip().casefold() for j in anchors):
                out.append(i)
    return out

def choose(report,case,prepare,*,minimum=60):
    if report.get('asset_first') is not None:
        from .asset_first_e405 import choose as evidence_first
        return evidence_first(report,case,prepare,minimum=minimum)
    original,gate=prepare(report,case)
    audit={'publish':False,'script_changed':False,'applied':False,'dropped':[],
           'before_capacity':gate.get('capacidade_s',0),'before_ready':gate.get('pronto_para_tts',False)}
    if gate.get('pronto_para_tts'):return report,case,original,gate,audit
    optional=case.get('editorial_optional_needs') or []
    if not isinstance(optional,list) or any(not isinstance(i,str) for i in optional) or len(set(optional))!=len(optional):
        raise ValueError('E405-OPTIONAL-NEEDS')
    needs={n['id']:n for n in case['necessidades']}
    if not set(optional)<=set(needs):raise ValueError('E405-OPTIONAL-UNKNOWN')
    inferred=factual_context_options(case,original)
    audit['context_options']=inferred
    optional=list(dict.fromkeys([*optional,*inferred]))
    # No mandatory action, mechanism, geography or hook can be omitted by
    # the visual fallback, even if somebody mistakenly marks it optional.
    missing={i for i in optional if i not in original and needs[i].get('papel_visual') in ('contexto','detalhe','estrutura') and needs[i].get('necessidade')=='registro' and needs[i].get('evidencia_visual')!='movimento'}
    if not missing:return report,case,original,gate,audit
    candidate=deepcopy(case);candidate['necessidades']=[n for n in candidate['necessidades'] if n['id'] not in missing]
    for idx,ch in enumerate(candidate['chapters']):
        prev=case['chapters'][idx]['needs']
        # Keep the opening shot and require coverage of every original fact
        # within its own chapter. Never infer that a different fact suffices.
        if idx==0:missing.discard(prev[0])
        kept=[i for i in prev if i not in missing]
        all_facts={f for i in prev for f in needs[i]['fatos']}
        reviewed_facts={f for i in kept if i in original for f in needs[i]['fatos']}
        if not kept or reviewed_facts!=all_facts:return report,case,original,gate,audit
        ch['needs']=kept
    candidate['necessidades']=[n for n in case['necessidades'] if n['id'] not in missing]
    reduced={**report,'case':candidate,'triagem':[n for n in report['triagem'] if n['id'] not in missing],
             'cobertura':[r for r in report['cobertura'] if r['necessidade_id'] not in missing]}
    revised,new_gate=prepare(reduced,candidate)
    if (not new_gate.get('pronto_para_tts') or new_gate.get('capacidade_s',0)<minimum
        or not set(original)<=set(revised)):
        return report,case,original,gate,audit
    audit.update(applied=True,dropped=sorted(missing),after_capacity=new_gate['capacidade_s'])
    return reduced,candidate,revised,new_gate,audit
