"""Measure the canonical editorial bridge after a real acquisition-only run.
A successfully measured shortfall is NOT a verified film or a coverage pass.
E407: any registered case; compares with the recorded baseline of the same
case (time, bytes, vision calls, approvals, grade of evidence, plan).
"""
import json
import os
import time
from collections import Counter
from pathlib import Path
from src.v4.formatos import asset_first_e405 as AF,ponte_cobertura_filme as PF

def graus(report):
    """Approved reviews by evidence grade and source (no promotion of leads)."""
    out=Counter();fontes=Counter()
    for row in report.get('cobertura') or []:
        for rd in row.get('rodadas') or []:
            for c in (rd.get('pesquisa') or {}).get('candidatos') or []:
                d=c.get('decisao') or {}
                if d.get('estado')=='PERTINENTE_PRIVADO' and d.get('necessidade_id')==row.get('necessidade_id'):
                    g=d.get('grau_evidencia') or 'direta';out[g]+=1;fontes[(c.get('fonte'),g)]+=1
    return dict(out),{f'{f}|{g}':v for (f,g),v in sorted(fontes.items())}

def _ler(p):
    try:return {k:v for k,v in json.loads(p.read_text()).items() if k!='leads'}
    except (OSError,ValueError):return None

def main():
    root=Path('stage_documental/e254')
    op=json.loads((root/'operacao.json').read_text())
    report=json.loads((root/'revisao.json').read_text())
    if op['authorization'].get('acquisition_only') is not True or report.get('publish') is not False:raise ValueError('ESCOPO_COBERTURA')
    case=op.get('case_id')
    t0=time.monotonic()
    plano=root/'plano-adaptativo-e405.json'
    if plano.is_file():
        # E407: the canonical pre-voice plan WITH maps and reusable animations
        # (same artefact the production metrics use) - comparable with the baseline.
        audit=json.loads(plano.read_text());integ=json.loads((root/'integral.json').read_text()) if (root/'integral.json').is_file() else {}
        gate={'capacidade_s':integ.get('capacidade_s') or audit.get('verified_capacity_s') or 0,'pronto_para_tts':integ.get('pronto_para_tts') is True,'lacunas':integ.get('lacunas')}
        fonte_plano='PREFLIGHT_CANONICO_COM_ENTREGAS'
    else:
        _,_,_,gate,audit=AF.choose(report,report['case'],lambda r,c:PF.preparar_cobertura(r,c),minimum=60,allow_alternative=False)
        fonte_plano='SOMENTE_REVISOES_SEM_ENTREGAS'
    capacity=gate.get('capacidade_s',0)
    passed=bool(audit.get('applied') and gate.get('pronto_para_tts') and capacity>=60)
    base=(json.loads(Path('benchmarks/e407/baseline_aquisicao.json').read_text())['casos'].get(case) or {})
    d=(report.get('diretor_aquisicao') or {}).get('contadores') or {}
    consumo=(report.get('cobertura_documentario') or {}).get('consumo') or {}
    g,gf=graus(report)
    atual={'inspecoes':d.get('inspecoes'),'aprovacoes':d.get('aprovacoes'),'rejeicoes':d.get('rejeicoes'),'buscas':consumo.get('buscas'),
           'bytes':consumo.get('bytes'),'chamadas_visao':consumo.get('visao'),'capacidade_viavel_s':audit.get('feasible_capacity_s'),
           'plano_aplicado':bool(audit.get('applied')),'unidades_selecionadas':len(audit.get('selected_units') or []),'palavras':audit.get('speech_words'),
           'motivo':audit.get('reason'),'aprovadas_por_grau':g,'aprovadas_por_fonte_grau':gf,'cobertura_min':float(os.getenv('E407_COBERTURA_MIN') or 0) or None}
    def ganho(k):
        a,b=atual.get(k),base.get(k)
        return round(a-b,3) if isinstance(a,(int,float)) and isinstance(b,(int,float)) and not isinstance(a,bool) else None
    comp={k:{'baseline':base.get(k),'e407':atual.get(k),'delta':ganho(k)} for k in ('cobertura_min','inspecoes','aprovacoes','rejeicoes','buscas','bytes','chamadas_visao','capacidade_viavel_s','unidades_selecionadas','palavras')}
    def razao(a,b):
        return round(a/b,4) if isinstance(a,(int,float)) and isinstance(b,(int,float)) and b else None
    taxas={'aprovacao_por_inspecao':{'baseline':razao(base.get('aprovacoes'),base.get('inspecoes')),'e407':razao(atual['aprovacoes'],atual['inspecoes'])},
           'mb_por_aprovacao':{'baseline':razao((base.get('bytes') or 0)/1e6,base.get('aprovacoes')),'e407':razao((atual['bytes'] or 0)/1e6,atual['aprovacoes'])},
           'visao_por_aprovacao':{'baseline':razao(base.get('chamadas_visao'),base.get('aprovacoes')),'e407':razao(atual['chamadas_visao'],atual['aprovacoes'])}}
    result={'schema':'coringa.e407.cobertura_isolada.v1','publish':False,'film_verified':False,'case':case,'coverage_pass':passed,
            'status':'COBERTURA_APROVADA' if passed else 'COBERTURA_INSUFICIENTE','capacity_s':capacity,'minimum_s':60,
            'missing_core_units':audit.get('missing_core_units'),'reason':audit.get('reason'),'selected_units':audit.get('selected_units'),
            'skipped_units':audit.get('skipped_units'),'comparacao':comp,'taxas':taxas,'director':d,'consumo':consumo,
            'planejamento_s':round(time.monotonic()-t0,2),'fonte_plano':fonte_plano,'faixa_duracao':audit.get('faixa_duracao'),
            'descoberta_universal':_ler(root/'descoberta-universal-e407.json'),
            'tempos':{'etapas_s':report.get('tempos_e407'),'fases_diretor_s':(report.get('diretor_aquisicao') or {}).get('fases_s'),
                      'persistencia':(report.get('diretor_aquisicao') or {}).get('persistencia'),'viavel_em_s':d.get('viavel_em_s')},'parada':(report.get('diretor_aquisicao') or {}).get('parada')}
    (root/'cobertura-isolada.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print('E407 COBERTURA ISOLADA',json.dumps(result,ensure_ascii=False),flush=True)

if __name__=='__main__':main()
