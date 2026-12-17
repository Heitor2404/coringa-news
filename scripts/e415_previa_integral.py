"""E415 — prévia MUDA do documentário inteiro a partir de um estágio canônico já restaurado.
Mesmo planejador, mesma tela e mesmo compositor do filme; sem voz, sem visão, sem publicação.
  python -m scripts.e415_previa_integral stage_documental/e254 saida"""
import json,sys,time
from pathlib import Path
def main(stage,out):
    from scripts import e412_integration as I
    from src.v4.formatos import narrativa_evidencia_e406 as NE
    from src.v4 import verificacao_factual_e405 as VF
    stage,out=Path(stage),Path(out);(out/'review').mkdir(parents=True,exist_ok=True);t=time.time()
    r=NE.aplicar_derivados(json.loads((stage/'revisao.json').read_text()),NE.ler_derivados(stage))
    r,_,_=VF.restringir_relatorio(r,json.loads((stage/'verificacao-factual.json').read_text()))
    ent=json.loads((stage/'entregas_verificadas.json').read_text());(out/'review/revisao.json').write_text(json.dumps(r,ensure_ascii=False))
    e=I.compile_render(out/'review',out,atlas=ent.get('atlas'),complementos=ent.get('complementos_revisados'),limite_parcial=2700)
    e.update(tempo_s=round(time.time()-t,1),voz=False,cost_usd=0);(out/'consolidado.json').write_text(json.dumps(e,ensure_ascii=False,default=str));print('E415 PREVIA',json.dumps(e,ensure_ascii=False,default=str)[:1500],flush=True)
if __name__=='__main__':main(*sys.argv[1:3])
