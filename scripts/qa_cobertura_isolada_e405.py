"""Measure the canonical editorial bridge after a real acquisition-only run.
A successfully measured shortfall is NOT a verified film or a coverage pass.
"""
import json
from pathlib import Path
from src.v4.formatos import asset_first_e405 as AF,ponte_cobertura_filme as PF

def main():
    root=Path('stage_documental/e254')
    op=json.loads((root/'operacao.json').read_text())
    report=json.loads((root/'revisao.json').read_text())
    if op.get('case_id')!='jubartes' or op['authorization'].get('acquisition_only') is not True or report.get('publish') is not False:raise ValueError('ESCOPO_COBERTURA')
    _,_,_,gate,audit=AF.choose(report,report['case'],lambda r,c:PF.preparar_cobertura(r,c),minimum=60,allow_alternative=False)
    capacity=gate.get('capacidade_s',0)
    passed=bool(audit.get('applied') and gate.get('pronto_para_tts') and capacity>=60)
    result={'publish':False,'film_verified':False,'coverage_pass':passed,'status':'COBERTURA_APROVADA' if passed else 'COBERTURA_INSUFICIENTE','capacity_s':capacity,'minimum_s':60,'previous_capacity_s':30.4,'gain_s':round(capacity-30.4,3),'missing_core_units':audit.get('missing_core_units'),'reason':audit.get('reason'),'lacunas':gate.get('lacunas'),'consumo':(report.get('cobertura_documentario') or {}).get('consumo'),'director':(report.get('diretor_aquisicao') or {}).get('contadores')}
    (root/'cobertura-isolada.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print('E405 COBERTURA ISOLADA',json.dumps(result,ensure_ascii=False),flush=True)

if __name__=='__main__':main()
