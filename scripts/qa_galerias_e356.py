import json
from pathlib import Path
from src.v4 import galerias_oficiais_e356 as G
from src.v4.aquisicao_documental import Transporte
def main():
    t=Transporte(max_http=14,max_bytes=20_000_000,max_wait=25)
    rows=[]
    for provider,kind,q in [('noaa','video','octopus'),('nist','foto','antenna'),('nist','video','wildfire')]:
        try:r=G.discover(q,provider,kind,transport=t)
        except Exception as e:r={'status':'ERROR','reason':str(e)[:160]}
        rows.append(dict(provider=provider,kind=kind,query=q,**r))
    # Directed controls independently test the known published item pages.
    for provider,kind,page in [('noaa','video','https://oceanexplorer.noaa.gov/multimedia/okeanos-explorations-seascape-alaska-ex2306-gallery-media-dive08-changingcolors/'),
       ('nist','foto','https://www.nist.gov/image/18ctl003ctlantenna-beam-exp2-jelena-senicinstagramjpg')]:
        try:r=G.receipt(page,provider,kind,transport=t)
        except Exception as e:r={'status':'ERROR','reason':str(e)[:160]}
        rows.append(dict(proof='DIRECTED_CONTROL',**{'provider':provider,'kind':kind,'page':page,**r}))
    out=Path('stage_documental/e356');out.mkdir(parents=True,exist_ok=True)
    (out/'gallery-audit.json').write_text(json.dumps({'publish':False,'semantic_approval':False,'metadata_only':True,'transport':t.resumo(),'rows':rows},indent=2,ensure_ascii=False))
    print('E356_GALLERY_AUDIT',[(r['provider'],r['kind'],r['status']) for r in rows])
    # Real catalogue metadata validation, separate from acquisition or vision.
    from src.v4 import fontes_catalogos_e405 as C
    spec=json.loads(Path('benchmarks/e405/validacao_integral_nova.json').read_text())
    reports=[]
    for case in spec['cases']:
        transport=Transporte(max_http=float('inf'),max_bytes=float('inf'),max_wait=20,max_elapsed=100)
        queries=list(dict.fromkeys(q for n in case['necessidades'] for q in n.get('consultas_en',[])))
        report=C.discover(queries,transport)
        reports.append({'case':case['id'],'queries':len(queries),'catalogue':report,'transport':transport.resumo(),'acquisition_leads':len(list(C.acquisition_leads(report)))})
    checks=[]
    transport=Transporte(max_http=float('inf'),max_bytes=float('inf'),max_wait=20,max_elapsed=80)
    for page in ('https://videos.fisheries.noaa.gov/detail/video/3911325489001/b-roll:-humpback-whales-and-behavior',
                 'https://npgallery.nps.gov/AssetDetail/26be359b-c937-4c58-8848-d67f10b071f5'):
        try:
            r=C.marine_receipt(page,transport) if 'fisheries' in page else C.nps_receipt(page,transport)
            checks.append({'page':page,'result':r})
        except Exception as e:checks.append({'page':page,'error':type(e).__name__+':'+str(e)[:200]})
    (out/'specialist-audit-e405.json').write_text(json.dumps({'publish':False,'metadata_only':True,'coverage_credit':False,'cases':reports,'receipts':checks,'receipt_transport':transport.resumo()},indent=2,ensure_ascii=False))
    print('E405 SPECIALIST AUDIT',[(r['case'],len(r['catalogue']['leads']),r['transport']['http'],r['acquisition_leads']) for r in reports],[(r['page'],r.get('error') or r['result'].get('status','INDIVIDUAL_RECEIPT')) for r in checks],flush=True)
if __name__=='__main__':main()
