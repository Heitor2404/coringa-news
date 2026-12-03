"""Read the real canonical E247 result. Never generate voice, render or publish."""
import json,os,sys
from pathlib import Path

def evaluate(report,editorial,discovery):
    if report.get('publish') is not False or editorial.get('publish') is not False or discovery.get('publicar') is not False:raise ValueError('E405-AQUISICAO-PRIVADO')
    rows=report['cobertura'];approved=[r for r in rows if r['estado']=='CANDIDATO_PRIVADO_REVISADO']
    assets={}
    for row in approved:
        for round_ in row['rodadas']:
            for c in round_['pesquisa']['candidatos']:
                if [c.get('fonte'),c.get('source_id') or c.get('url')]!=list(row['selecionado']):continue
                digest=(c.get('aquisicao') or {}).get('sha256')
                if not digest:raise ValueError('E405-AQUISICAO-RECIBO')
                assets[digest]=c.get('tipo')
    raw=float(editorial.get('verified_capacity_s',0))
    feasible=float(editorial.get('after_capacity',0))
    ready=editorial.get('applied') is True and not editorial.get('missing_core_units') and feasible>=60
    return {'status':'ACQUISITION_READY' if ready else 'ACQUISITION_NOT_READY','reason':editorial.get('reason'),'publish':False,'voice_called':False,'render_called':False,
            'production_release':False,'case_id':(report.get('case') or {}).get('id'),'inventory_assets':(report.get('asset_first') or {}).get('inventory_assets'),'inspected_assets':(report.get('asset_first') or {}).get('inspected_assets'),'pixel_observed_assets':(report.get('asset_first') or {}).get('pixel_observed_assets'),'metadata_rejected_assets':(report.get('asset_first') or {}).get('metadata_rejected_assets'),'reviewed_candidates':len(approved),'unique_reviewed_originals':len(assets),
            'unique_reviewed_videos':sum(v=='video' for v in assets.values()),'unique_reviewed_photos':sum(v=='foto' for v in assets.values()),
            'verified_capacity_s':raw,'feasible_capacity_s':feasible,'raw_deficit_s':max(0,60-raw),
            'missing_core_units':editorial.get('missing_core_units',[]),'alternatives':editorial.get('alternative_evaluations',[]),
            'provider_calls':discovery.get('provider_calls'),'provider_stats':discovery.get('provider_stats',{}),
            'vision_calls':report.get('visao_chamadas_logicas'),'baseline':{'run_id':46988099989,**{'estuario':{'provider_calls':64,'reviewed_candidates':2,'verified_capacity_s':7.6,'unique_reviewed_videos':1},'hidro_reversivel':{'provider_calls':72,'reviewed_candidates':1,'verified_capacity_s':3.8,'unique_reviewed_videos':0},'jubartes':{'provider_calls':77,'reviewed_candidates':3,'verified_capacity_s':11.4,'unique_reviewed_videos':0}}.get((report.get('case') or {}).get('id'),{})}}

def main():
    root=Path(sys.argv[1]);read=lambda n:json.loads((root/n).read_text())
    result=evaluate(read('revisao.json'),read('diagnostico-editorial-e405.json'),read('descoberta-compartilhada.json'))
    (root/'aquisicao-isolada.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:
            f.write('## '+result['status']+'\n\n'+str(result['verified_capacity_s'])+' s de capacidade revisada; '+str(result['feasible_capacity_s'])+' s de plano viavel. Nenhuma voz ou render.\n\n')
            f.write('| Fonte | Consultas | Pistas novas promissoras | Chamadas produtivas |\n|---|---:|---:|---:|\n')
            for name,v in result['provider_stats'].items():f.write('| '+name+' | '+str(v['calls'])+' | '+str(v['leads'])+' | '+str(v.get('productive_calls',0))+' |\n')
    print(result['status'],result['verified_capacity_s'],result['feasible_capacity_s'])
if __name__=='__main__':main()
