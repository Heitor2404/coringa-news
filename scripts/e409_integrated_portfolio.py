"""Compare actual strict commercial capacity from existing reviewed checkpoint.

No acquisition, no vision, no TTS, no rendering. A verified atlas candidate
is tried only when the registered need and reviewed fact text remain identical.
"""
import copy,json,os,sys
from pathlib import Path
from src.v4.formatos import ponte_cobertura_filme as P, ponte_mapa_atlas as B
from src.v4.formatos.plano_adaptativo_e405 import choose

def read(p):return json.loads(Path(p).read_text())

def bind(report,packet):
    case=report['case'];original={n['id']:n for n in case['necessidades']}
    tri={n['id']:n for n in report['triagem']}
    out={};rejected=[]
    for ident,m in packet.get('atlas',{}).items():
        n=original.get(ident);t=tri.get(ident)
        if not n or not t or n['necessidade']!='territorio' or t['necessidade']!='territorio' or n['fatos']!=m['fatos'] or t['fatos']!=m['fatos'] or n['mostrar']!=m['mostrar'] or t['mostrar'].split('|')[0].strip()!=m['mostrar'].strip() or B.validar_comprovante(m):
            rejected.append(ident);continue
        out[ident]={**m,'mostrar':t['mostrar']}
    return out,rejected

def validate_checkpoint(report,root):
    if report.get('publish') is not False:raise ValueError('E409-PORTFOLIO-SCOPE')
    count=0;seen={}
    for row in report['cobertura']:
        for run in row.get('rodadas',[]):
            for c in run.get('pesquisa',{}).get('candidatos',[]):
                acq=c.get('aquisicao') or {}
                if not acq.get('sha256'):continue
                path=root/'originais'/Path(c.get('local_source','')).name
                if not path.is_file():raise ValueError('E409-PORTFOLIO-MISSING '+path.name)
                if path not in seen:seen[path]=B.sha256(path)
                if seen[path]!=acq['sha256']:raise ValueError('E409-PORTFOLIO-SHA '+path.name)
                c['local_source']=str(path);count+=1
    return {'reviewed_candidates':count,'unique_originals':len(seen)}

def run(report,atlas):
    def bridge(r,c,**kw):
        return P.preparar_cobertura(r,c,atlas=atlas,**kw)
    r,c,chosen,gate,ed=choose(copy.deepcopy(report),copy.deepcopy(report['case']),bridge)
    return {'capacity_s':gate.get('capacidade_s'),'feasible_capacity_s':ed.get('feasible_capacity_s'),
            'missing_core_units':ed.get('missing_core_units'),'selected_units':ed.get('selected_units'),
            'skipped_units':ed.get('skipped_units'),'speech_words':ed.get('speech_words'),
            'reason':gate.get('motivo'),'would_allow_tts':bool(gate.get('pronto_para_tts')),
            'atlas_chosen':[i for i,x in chosen.items() if x.get('kind')=='atlas_map']}

def main(case):
    if case not in ('hunga_tonga_2022','mar_de_aral'):raise ValueError('E409-PORTFOLIO-CASE')
    root=Path('stage_documental/dirigida-'+case)
    report=read(root/'revisao.json');verified=validate_checkpoint(report,root)
    if case=='hunga_tonga_2022':
        packet=Path('stage_atlas/e409-commercial-reuse/hunga_tonga_2022_entregas_verificadas.json')
    else:packet=Path('stage_atlas/e409-aral-rivers/entregas_verificadas.json')
    packets=read(packet) if packet.is_file() else {'atlas':{}}
    wide=Path('stage_atlas/e409-wide-reuse/entregas_verificadas.json')
    if case=='hunga_tonga_2022' and wide.is_file():
        for i,m in read(wide)['atlas'].items():
            if i in packets['atlas']:raise ValueError('E410-DUPLICATE-MAP')
            packets['atlas'][i]=m
    delivery,rejected=bind(report,packets)
    baseline=run(report,{})
    candidate=run(report,delivery) if delivery else baseline
    result={'case':case,'publish':False,'new_voice':False,'coverage_credit':False,'resource_cost_usd':0,
            'checkpoint':verified,'accepted_map_candidates':list(delivery),'rejected_map_candidates':rejected,
            'baseline_current_engine':baseline,'with_verified_maps':candidate,
            'scope':'strict offline planning; estimated speech; no rendered film or human approval'}
    B.jwrite(root/'e409-integrated-planning.json',result)
    print('E409 INTEGRATED PORTFOLIO '+json.dumps(result,ensure_ascii=False),flush=True)
if __name__=='__main__':main(sys.argv[1])
