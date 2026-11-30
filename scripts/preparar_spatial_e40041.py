import json,os,copy
from pathlib import Path
from scripts.passaporte_espacial_e398 import inspect_glb
from src.v4.formatos.ponte_espacial_e4002 import direct
from src.v4.formatos.anotacoes_espaciais_e4004 import compile_annotations
ROOT=Path('qa_spatial_e40041')
def main():
    fixtures=json.loads(Path('benchmarks/e40041/cases.json').read_text())['cases']
    profiles={x['id']:x for x in json.loads(Path('benchmarks/e397m/plans.json').read_text())['plans']}
    path=Path('motor4/public/e397f');candidates=[]
    # Both actual assets are inspected; do not choose based on requested fixture filename.
    for kind in ('ship','wind'):
        meta=json.loads((path/(kind+'.asset.json')).read_text())
        assert meta['provider_metadata']['license']=='CC0-1.0'
        p=inspect_glb((path/(kind+'.glb')).read_bytes(),meta['sha256'])
        candidates.append({'passport':p,'asset':{'id':kind,'sha256':meta['sha256'],'commercial_clearance':'pending'},'art':profiles[kind],'roles':fixtures[kind]['registry']})
    case=os.environ['MAP_CASE'];f=fixtures[case]
    # Wrong candidate deliberately placed first, both are real cached GLBs.
    candidates.sort(key=lambda c:c['asset']['id']==case)
    result=direct(f['request'],f['facts'],candidates)
    assert result['route']=='spatial_candidate' and result['plan']['id']==case and result['rejected'][0]['reason']=='ROLE_UNSUPPORTED',result
    assert result['plan']['beats'][1]['part']!=result['plan']['timeline']['shots'][1]['part']
    bad=copy.deepcopy(f['request']);bad['actors'][next(iter(bad['actors']))]='unsupported_role'
    fallback=direct(bad,f['facts'],candidates);assert fallback['route']=='replan_real_media_or_2d'
    selected=next(c for c in candidates if c['asset']['id']==result['plan']['id'])
    reg=json.loads(Path('benchmarks/e40041/cases.json').read_text())['annotations'][case]
    result['plan']['annotations']=compile_annotations(result['plan'],selected['passport'],f['facts'],reg)
    ROOT.mkdir(exist_ok=True)
    for name,value in [('plan',result),('props',{'plan':result['plan'],'variant':'depth','perf':'optimized'}),('candidate-inventories',[c['passport'] for c in candidates]),('fallback',fallback),('facts',f['facts'])]:
        (ROOT/(name+'.json')).write_text(json.dumps(value,indent=2,ensure_ascii=False))
if __name__=='__main__':main()
