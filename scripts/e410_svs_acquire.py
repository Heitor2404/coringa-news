"""Real acquisition of an exact source discovered on open web, budgeted.
No new vision request: preserve authorized remaining calls for the canonical review.
"""
import json,os,sys
from pathlib import Path
from src.v4.aquisicao_documental import Transporte
from scripts.reserva_cofre_e404 import Store,run_reserved
from scripts import qa_pesquisa_documental_e246 as Q
from src.v4.formatos import ponte_cobertura_filme as P
from src.v4 import fontes_svs_e410 as S
from src.v4.formatos import amostragem_documental as AD
from scripts.qa_documentario_geografia_e219 import frame

def main():
    case='mar_de_aral';root=Path('stage_documental/e410-svs-aral');root.mkdir(parents=True,exist_ok=True)
    n=next(x for x in json.loads(Path('benchmarks/e409/mar_de_aral_brief.json').read_text())['caso']['necessidades'] if x['id']=='n5_1')
    page='https://svs.gsfc.nasa.gov/30165/'
    c={'fonte':'nasa_svs','tipo':'video','pagina':page,'source_id':page,'url':page,'filename':'aral_sea_animation_woc_2304p.mp4',
       'titulo':'Shrinking Aral Sea MODIS 2000–2013','descricao':'Observed satellite image sequence; no direct measurement of evaporation.',
       'direitos':'REVISAR_PAGINA_INDIVIDUAL','natureza_preliminar':'REGISTRO','consulta_origem':'Aral Sea shrinking MODIS satellite animation'}
    store=Store.connect('e405-validacao-mar-de-aral',os.environ['GH_TOKEN'])
    def work(t):
        # The existing book is uncapped accounting. Reserve ownership with
        # None, then apply a finite transport cap locally, as E409 does.
        # No book change or new authorization; all actual bytes are settled.
        t.max_bytes=min(t.max_bytes,35_000_000)
        a,img,p=Q.sample(c,root/'originais',t,progressivo=True,max_variantes=1,necessidade=n)
        c.update(aquisicao=a,local_source=str(p))
        if not P.licenca_documental(c,a):raise ValueError('E410-SVS-CANONICAL-RECEIPT')
        scan=AD.varrer(p,a['duration_s'],largura_origem=a['width'],altura_origem=a['height'])
        c['exploracao_temporal']={'varredura_local':{k:v for k,v in scan.items() if k!='pares'}}
        c['exploracao_temporal']['varredura_local']['tempos_cortes']=[v['t'] for v in scan.get('pares',[]) if v.get('corte') or v.get('corte_inferido')]
        for i,t0 in enumerate([0.,a['duration_s']*.25,a['duration_s']*.5,a['duration_s']*.75,max(0,a['duration_s']-.2)]):
            frame(p,t0,width=960).save(root/f'sample-{i}.png')
        result={'case':case,'need':n['id'],'candidate':c,'publish':False,'coverage_credit':False,'status':'BYTES_AND_RECEIPT_VERIFIED_SEMANTICS_PENDING'}
        (root/'candidate.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
        print('E410 SVS ACQUIRED '+json.dumps({'need':n['id'],'bytes':a['bytes'],'width':a['width'],'height':a['height'],'duration_s':a['duration_s'],'sha256':a['sha256'],'coverage_credit':False}),flush=True)
        return t.resumo()
    state,_=store.read()
    if state.get('politica')!='CONTABILIZACAO_SEM_COTA':raise ValueError('E410-UNEXPECTED-BOOK-POLICY')
    result=run_reserved(store,'e410-svs-aral-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT'],None,work,transport_factory=lambda max_bytes:Transporte(max_bytes=max_bytes,max_http=6,max_wait=5,max_elapsed=180))
    (root/'consumo.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':main()
