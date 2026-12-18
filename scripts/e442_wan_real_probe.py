"""One bounded real-source lab probe through the actual selected-shot router.
NOAA public reference, no fact, no script, no commercial approval.
No generation unless the existing free-GPU coordination and quota gates allow it.
"""
import json,os,sys,subprocess
from pathlib import Path
from scripts import e415_selected_wan as W,visual_recovery_jobs as J,e413_master_bridge as B
from src.v4.formatos import expansao_e413 as X
SHA='e341bba65deafbf5857f7913af45cef74de2effe0e431323884e88f88574443b'
URL='https://oceanexplorer.noaa.gov/wp-content/uploads/2012/09/072121-highseas-1920x1080-1.mp4'

def entry(source):
    if J.digest(source)!=SHA:raise ValueError('E442_SOURCE_HASH')
    a=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
        '-show_entries','stream=width,height,duration','-of','json',str(source)]))['streams'][0]
    w,h,d=int(a['width']),int(a['height']),float(a['duration'])
    if d<7 or min(w,h)<480:raise ValueError('E442_SOURCE_DIMENSIONS')
    # Preserve the entire original for this LAB benchmark, not a factual ROI.
    return {'kind':'video','cap':2.0,'min':1.4,'window':{'source_in_seconds':4.0},
        'need':{'id':'noaa-lab','necessidade':'registro','mostrar':'Preservar convés e horizonte',
                'papel_visual':'acao','fatos':[],'consultas_en':['research vessel deck in open ocean']},
        'candidate':{'titulo':'NOAA research vessel deck','local_source':str(source),
            'licenca':'NOAA Ocean Exploration, domínio público','aquisicao':{'width':w,'height':h,'duration_s':d,'sha256':SHA}},
        'framing':{'pontos':[{'at':0.,'area_essencial':[0,0,1,1]}]}}

def run(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    store=Path(os.environ['CORINGA_RECUPERACAO_STORE']);store.mkdir(parents=True,exist_ok=True)
    source=store/'noaa-deck.mp4'
    if not source.exists():
        tmp=source.with_suffix('.tmp')
        J.fetch({'source_url':URL},tmp)
        if J.digest(tmp)!=SHA:raise ValueError('E442_SOURCE_HASH')
        tmp.replace(source)
    e=entry(source);chosen={'noaa-lab':e}
    audit=W.audit_only(chosen)
    if len(audit['rows'])!=1:raise ValueError('E442_REAL_WAN_NOT_TRIGGERED')
    key=audit['rows'][0]['key']
    result={'publish':False,'coverage_credit':False,'commercial_approval':False,
            'lab_only':True,'source_sha256':SHA,'audit':audit,'status':'ROUTE_TRIGGERED'}
    J.write_json(root/'report.json',result)
    print('E442_REAL_ROUTE',json.dumps(result),flush=True)
    report=W.from_environment(chosen)
    result['route']=report
    index=X.Indice(store)
    master=index.buscar(SHA,4.0,2.0)
    if master:
        public=root/'public';(public/'film_editorial').mkdir(parents=True,exist_ok=True)
        import shutil
        dest=public/'film_editorial'/('source-'+SHA+'.mp4')
        shutil.copyfile(source,dest)
        shot={'id':'noaa-lab','type':'video','evidence':'representative','asset':'film_editorial/'+dest.name,
              'source_in_seconds':4.0,'start':0,'end':2.0,'expansao_e413':master}
        props={'preview':True,'private_review_only':True,'documentary_media_preview':True,'shots':[shot]}
        binding=B.attach_all(props,public)
        if len(binding)!=1:raise ValueError('E442_MASTER_BINDING')
        # Second routing pass must use the cache, not contact a provider.
        second=W.process(chosen,J.Store(store),index=index)
        if second['new_attempts'] or second['ready']!=1:raise ValueError('E442_CACHE_REUSE')
        result.update(status='REAL_MASTER_ATTACHED_PRIVATE',binding=binding,cache_reuse=second,master_sha256=master['sha256'])
        shutil.copyfile(master['path'],root/'master.mp4')
        shutil.copyfile(Path(master['path']).with_name('master.json'),root/'master.json')
    else:result['status']='REAL_ROUTE_TRIGGERED_MASTER_PENDING'
    J.write_json(root/'report.json',result);print('E442_REAL_WAN',json.dumps(result),flush=True)

if __name__=='__main__':run(sys.argv[1])
