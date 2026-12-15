"""Actual independent-domain search and page-media discovery, no TTS/vision."""
import json,sys
from pathlib import Path
from urllib.parse import urlsplit
from src.v4 import descoberta_universal_e407 as U, descoberta_web_aberta_e410 as W, descoberta_universal_rotas_e407 as DU
from src.v4.aquisicao_documental import Transporte
from src.v4.paginas_publicas_e410 import PublicPages

def main(case):
    reg=json.loads(Path('benchmarks/e409/open_web_gap_seeds_e410.json').read_text())
    out=Path('stage_documental/e410-web')/case;out.mkdir(parents=True,exist_ok=True)
    results=[]
    for task in reg['cases'][case]:
        t=Transporte(max_http=25,max_bytes=18_000_000,max_wait=0,max_elapsed=90)
        auto,stats=DU.descobrir(task['query'],t,out/(task['need']+'-cache.json'),provedores=W.providers())
        seeds=[U.lead(page,'web',title,provider='verified_web_seed') for page,title in task['seeds']]
        pages=PublicPages(max_http=24,max_bytes=10_000_000)
        visited=set();media=[];errors=[]
        # Always inspect checked references plus up to four independently
        # discovered domains; do not let one provider crowd out others.
        domains=set()
        candidates=seeds[:]
        for x in auto:
            host=urlsplit(x['page']).hostname
            if host in domains:continue
            domains.add(host);candidates.append(x)
            if len(domains)>=4:break
        for x in candidates:
            if x['page'] in visited:continue
            visited.add(x['page'])
            try:media+=pages.inspect(x['page'])
            except Exception as e:errors.append({'page':x['page'],'reason':str(e)[:120]})
        row={'need':task['need'],'query':task['query'],'automatic':U.summary(auto),'seeded':U.summary(seeds),'extracted':U.summary(media),
             'provider_report':stats,'page_errors':errors,'page_audit':pages.audit,'automatic_leads':auto,'seed_leads':seeds,'media_leads':U.dedupe(media),
             'publish':False,'coverage_credit':False,'acquisition_authorized':False}
        results.append(row)
        (out/'results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
        print('E410 PROVIDERS '+json.dumps({'need':task['need'],'providers':stats.get('provedores'),'errors':stats.get('erros'),'configured':stats.get('web_universal')},ensure_ascii=False),flush=True)
        print('E410 SEARCH '+json.dumps({k:row[k] for k in ('need','automatic','seeded','extracted','page_errors')},ensure_ascii=False),flush=True)
    print('E410 TOTAL '+json.dumps({'case':case,'automatic_leads':sum(r['automatic']['leads'] for r in results),'extracted':sum(r['extracted']['leads'] for r in results),'publish':False,'coverage_credit':False}),flush=True)
    if not any(r['automatic']['leads'] for r in results):raise SystemExit(1)
if __name__=='__main__':main(sys.argv[1])
