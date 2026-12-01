"""Receipt-based acquisition accounting. No authorization, no automatic ranking.
Network attempts are counted by receipt ID; useful capacity by unique original.
A coverage snapshot is a point in time, not additive across repeated preflights.
"""
import math,re
from collections import defaultdict

def nonnegative_int(v):
    if type(v) is not int or v<0:raise ValueError('E404-HISTORY-COUNTER')
    return v

def digest(v):
    if not isinstance(v,str) or not re.fullmatch(r'[0-9a-f]{64}',v):raise ValueError('E404-HISTORY-SHA')
    return v

def summarize(receipts,coverage,limit_bytes):
    limit_bytes=nonnegative_int(limit_bytes)
    if not limit_bytes or coverage.get('publicar') is not False:raise ValueError('E404-HISTORY-SCOPE')
    unique={}
    for ident,r in receipts:
        if not re.fullmatch(r'[a-z0-9-]{1,100}',ident) or r.get('publish') is not False:
            raise ValueError('E404-HISTORY-RECEIPT')
        if ident in unique and unique[ident]!=r:raise ValueError('E404-HISTORY-CONFLICT')
        unique[ident]=r
    originals={};by_case=defaultdict(lambda:{'attempts':0,'failed':0,'network_bytes':0,'http':0})
    network_bytes=http=failed=0
    for ident,r in sorted(unique.items()):
        n=r['network'];b=nonnegative_int(n['bytes']);h=nonnegative_int(n['http'])
        network_bytes+=b;http+=h
        case=r['case']
        if not isinstance(case,str) or not case:raise ValueError('E404-HISTORY-CASE')
        a=by_case[case];a['attempts']+=1;a['network_bytes']+=b;a['http']+=h
        ok=r.get('decode') is True and r.get('errors')==[]
        if not ok:
            failed+=1;a['failed']+=1
            continue
        sha=digest(r['sha256']);size=nonnegative_int(r['bytes'])
        if not size or size>b:raise ValueError('E404-HISTORY-SIZE')
        if sha in originals and originals[sha]['bytes']!=size:raise ValueError('E404-HISTORY-ORIGINAL-CONFLICT')
        o=originals.setdefault(sha,{'bytes':size,'cases':[],'receipt_ids':[]})
        if case not in o['cases']:o['cases'].append(case)
        o['receipt_ids'].append(ident)
    eff=coverage['diagnostico_direcao']['acquisition_efficiency']
    if eff['basis']!='SELECTED_PRIVATE_CAPACITY_NOT_FINAL_RENDER':raise ValueError('E404-HISTORY-BASIS')
    useful={}
    for r in eff['originals']:
        sha=digest(r['sha256']);s=r['useful_seconds']
        if type(s) not in (int,float) or not math.isfinite(s) or s<=0 or sha in useful:
            raise ValueError('E404-HISTORY-CAPACITY')
        if sha not in originals or originals[sha]['bytes']!=r['bytes']:raise ValueError('E404-HISTORY-MISSING-RECEIPT')
        useful[sha]=s
    seconds=round(sum(useful.values()),6)
    for sha,o in originals.items():
        o['selected_private_seconds']=useful.get(sha,0)
        o['selection_status']='SELECTED_PRIVATE' if sha in useful else 'NOT_SELECTED_IN_SNAPSHOT'
    return {'schema':'coringa.acquisition.history.v1','publish':False,'basis':'AUTHENTICATED_RECEIPT_SET_AND_SINGLE_COVERAGE_SNAPSHOT',
            'receipt_ids':sorted(unique),'attempts':len(unique),'failed_attempts':failed,'network_bytes':network_bytes,'http':http,
            'unique_original_bytes':sum(o['bytes'] for o in originals.values()),'unique_originals':originals,
            'selected_private_seconds':seconds,'network_mb_per_selected_second':round(network_bytes/1e6/seconds,4) if seconds else None,
            'by_case':dict(by_case),'reference_limit_bytes':limit_bytes,'observed_remaining_bytes':max(0,limit_bytes-network_bytes),
            'observed_over_limit':network_bytes>limit_bytes,'scope_complete':False,'enforces_budget':False,'authorizes_acquisition':False,
            'ranking_status':'DIAGNOSTIC_ONLY_NO_CROSS_PROVIDER_COMPARISON'}
