"""One integrated private E409 laboratory, never an integral publication.
Reuse the same authenticated snapshot; replan once; inspect only the new cut.
A blocked map or scene remains an explicit blocker, not a passed result.
"""
import json,os,shutil,subprocess,sys,zipfile
from pathlib import Path
from scripts import ensaio_pos_voz_e407 as E
from scripts import prova_visual_preservada_e408 as V
from scripts import qa_e409_instalacao_real as M
from src.v4.formatos import ponte_mapa_atlas as B
ROOT=E.ROOT
OUT=ROOT/'stage_documental/e409-integrated-lab'
REF='refs/heads/chatgpt-e409-integracao-20261214'
def main():
    if os.getenv('GITHUB_REF')!=REF:raise ValueError('E409-LAB-REF')
    OUT.mkdir(parents=True,exist_ok=True)
    V.OUT=OUT
    env=V.offline_env()
    env.pop('CORINGA_E409_LAB_CONDICIONAL',None)
    summary={'publish':False,'authorizes_film':False,'source_run':M.RUN,'human_approval':'PENDING','status':'BLOCKED'}
    try:
        imut=ROOT/'stage_documental'/f'restaurado-{M.RUN}'
        manifest=V.read(imut/'.manifesto-ensaio.json')
        if (manifest.get('run_id'),manifest.get('commit'),manifest.get('case'))!=(M.RUN,M.COMMIT,M.CASE):raise ValueError('E409-LAB-SOURCE')
        if any(not (imut/k).is_file() or E.sha(imut/k)!=h for k,h in manifest['arquivos'].items()):raise ValueError('E409-LAB-HASH')
        stage=E.preparar_trabalho(imut)
        # A new map enters the working copy only through its exact proof.
        # Otherwise retain the old map solely for diagnostics and report it.
        map_summary=M.OUT/'map-summary.json'
        summary['map']=V.read(map_summary) if map_summary.is_file() else {'status':'NOT_EVALUATED'}
        if summary['map'].get('status')=='RENDERED_DIAGNOSTIC_ONLY':
            delivery=V.read(M.OUT/'delivery.json')
            dest=Path('stage_atlas/e409-local-map')/delivery['necessidade_id']
            dest.mkdir(parents=True,exist_ok=True)
            for name in ('mapa.mp4','comprovante_atlas.json','planejamento.json'):
                shutil.copyfile(M.OUT/name,dest/name)
            delivery.update(local_source=str(dest/'mapa.mp4'),atlas_proof=str(dest/'comprovante_atlas.json'))
            if B.validar_comprovante(delivery):raise ValueError('E409-LAB-MAP-PROOF')
            target=stage/'entregas_verificadas.json'
            ent=V.read(target);old=(ent.get('atlas') or {}).get(delivery['necessidade_id'])
            if not old or any(old.get(k)!=delivery.get(k) for k in ('necessidade_id','fatos','mostrar')):raise ValueError('E409-LAB-MAP-OBLIGATION')
            ent['atlas'][delivery['necessidade_id']]=delivery
            V.write(target,ent)
            summary['map_integrated']=True
        else:summary['map_integrated']=False
        for _,name,_ in E.ETAPAS:
            if name!='integral.json':(stage/name).unlink(missing_ok=True)
        dm=stage/'voz-preservada'/'duracoes-medidas-e407.json'
        if dm.is_file():env['CORINGA_E407_DURACOES_MEDIDAS']=str(dm)
        r=subprocess.run([sys.executable,'-m','scripts.qa_documentario_integral_e254',str(stage),'--ensaio-pos-voz'],cwd=ROOT,env=env,capture_output=True,text=True,timeout=1500)
        (OUT/'planner-diagnostic.txt').write_text((r.stdout+'\n'+r.stderr)[-30000:])
        g=V.read(stage/'integral.json') if (stage/'integral.json').is_file() else {}
        V.capture(stage,'replan')
        summary['replan']={'exit':r.returncode,'reason':g.get('motivo'),'capacity_s':g.get('capacidade_s'),'conditional':g.get('condicional'),'measurement':g.get('medicao'),'props_generated':(stage/'props.json').is_file()}
        if r.returncode==0 and (stage/'props.json').is_file() and g.get('ensaio_pos_voz') is True and g.get('condicional') is False and g.get('medicao')=='PALAVRAS_MEDIDAS':
            summary['new_cut']=V.stills(stage,'replan',env)
            summary['status']='LAB_GEOMETRY_PASS' if summary['new_cut']['status']=='GEOMETRY_PASS' and summary['map_integrated'] else 'LAB_BLOCKED'
        else:summary['new_cut']={'status':'NOT_ELIGIBLE'}
        # Exact reasons and assets stay private. No conditional passage.
    except Exception as exc:
        summary['error']=type(exc).__name__+':'+str(exc)[:160]
        raise
    finally:
        V.write(OUT/'lab-summary.json',summary)
        with zipfile.ZipFile(OUT/'e409-integrated-review.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
            for folder in (OUT,M.OUT):
                for p in folder.rglob('*'):
                    if p.is_file() and p.suffix!='.zip':z.write(p,str(folder.name)+'/'+str(p.relative_to(folder)))
        print('E409 integrated lab:',summary['status'],'map:',summary.get('map',{}).get('status'),'replan:',summary.get('replan'),flush=True)
if __name__=='__main__':main()
