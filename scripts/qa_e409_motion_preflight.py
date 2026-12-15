"""Motion-only catalogue preflight for open editorial gaps.
No origin media bytes, no vision, no new narration, no coverage credit.
Unknown dimensions remain visible rather than silently excluding NASA/Archive.
"""
import json, re, sys
from pathlib import Path
from src.v4.aquisicao_documental import Transporte
from src.v4 import descoberta_universal_rotas_e407 as D

def rank_rows(leads, referents, dimensions):
    rows={}
    for x in leads:
        if x.get('kind') not in ('video','animation') or not x.get('page'):continue
        wh=dimensions.get(x['id'],(None,None))
        title=x.get('title') or ''
        description=x.get('description') or ''
        # Metadata can be misleading. A hit is a triage signal, never proof.
        found=sorted({term for term in referents if re.search(r'\b'+re.escape(term)+r'\w*',(title+' '+str(description)).casefold())})
        row={'title':title,'page':x['page'],'kind':x['kind'],'provider':x.get('provider'),
             'license_hint':x.get('license_hint'),'dimensions':list(wh),
             'geometry_hint':D.capacidade_vertical(x['kind'],*wh),'referent_hits':found,
             'coverage_credit':False}
        rows.setdefault(x['page'],row)
    order={'capaz':0,'parcial':1,'desconhecida':2,'incapaz':3}
    return sorted(rows.values(),key=lambda r:(not r['referent_hits'],order[r['geometry_hint']],r['page']))

def main():
    req=json.loads(Path('benchmarks/e409/motion_preflight_20261214.json').read_text())
    if req['publish'] is not False or req['coverage_credit'] is not False:raise ValueError('E409-MOTION-SCOPE')
    case=sys.argv[1]
    if case not in req['cases']:raise ValueError('E409-MOTION-CASE')
    t=Transporte(max_http=100,max_bytes=45_000_000,max_wait=12,max_elapsed=240)
    for group in req['cases'][case]:
        leads=[];errors=[]
        for query in group['queries']:
            for name,fn in [('commons',D.commons),('nasa',D.nasa),('archive',D.archive)]:
                kinds=('video','animation') if name=='commons' else ('video',)
                for kind in kinds:
                    try:leads.extend(fn(t,kind,query))
                    except Exception as exc:errors.append({'provider':name,'kind':kind,'error':type(exc).__name__})
        rows=rank_rows(leads,group['referents'],D.DIMENSOES)
        from collections import Counter
        print('E409 MOTION PREFLIGHT '+json.dumps({'case':case,'needs':group['needs'],'candidate_count':len(rows),
              'geometry_counts':dict(Counter(x['geometry_hint'] for x in rows)),
              'referent_hits':sum(bool(x['referent_hits']) for x in rows),'errors':errors,
              'candidates':rows[:20],'coverage_credit':False},ensure_ascii=True),flush=True)
    print('E409 MOTION TRANSPORT '+json.dumps(t.resumo(),default=str),flush=True)
if __name__=='__main__':main()
