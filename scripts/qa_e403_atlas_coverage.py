"""Prepare actual sourced ATLAS deliveries for an existing documentary case.
Use native renderer, never fabricate geography or treat a location map as footage."""
import json,sys
from pathlib import Path
from scripts import qa_atlas_multiscale as G,qa_documentario_geografia_e219 as E
from src.v4.formatos import ponte_cobertura_filme as P,ponte_mapa_atlas as B,diretor_visual_e202 as D

def main():
    spec=json.loads(Path(sys.argv[1]).read_text())
    assert spec['publish'] is False
    case=next(c for c in json.loads(Path('benchmarks/e403/documentarios.json').read_text())['cases'] if c['id']==spec['case_id'])
    tri=D.triagem_documental(case['necessidades'],case['fatos'],progressivo=True)
    root=Path('qa_e403_atlas');root.mkdir(exist_ok=True)
    deliveries={}
    for item in spec['cases']:
        n=next(n for n in tri if n['id']==item['need_id'])
        assert n['necessidade']=='territorio' and n['fatos']==item['fatos'] and n['mostrar']==item['mostrar']
        assert n['id'] not in deliveries
        E.MAP=root/item['id'];E.MAP.mkdir(exist_ok=True)
        acquired=G.adquirir_bases(item)
        span=item['duration_s']
        ch,p,cam=G.resolver(item,acquired,span)
        E.write(E.MAP/'planejamento.json',{'publish':False,'scope':item['scope'],'source':item['fonte_localizacao'],'camera':cam,'rasters':acquired['metas']})
        clip,proof=E.mapclip(ch,span,plano_resolvido=p,documentary_layout=True)
        delivery={'necessidade_id':n['id'],'fatos':n['fatos'],'mostrar':n['mostrar'],'origem':'CURADORIA_GEOGRAFICA_VERIFICADA',
                  'local_source':str(clip),'atlas_proof':str(proof),'expected_sha256':B.sha256(clip)}
        assert not B.validar_comprovante(delivery)
        deliveries[n['id']]=delivery
    E.write(root/'entregas_verificadas.json',{'atlas':deliveries})
    report={'publish':False,'case':case,'triagem':tri,'cobertura':[{'necessidade_id':n['id'],'estado':'DELEGAR_ATLAS' if n['necessidade']=='territorio' else 'LACUNA_PENDENTE'} for n in tri]}
    chosen,gate=P.preparar_cobertura(report,case,atlas=deliveries)
    E.write(root/'coverage.json',gate)
    assert set(chosen)==set(deliveries) and not gate['pronto_para_tts']
    print('E403 ATLAS COVERAGE',gate['capacidade_s'],flush=True)
if __name__=='__main__':main()
