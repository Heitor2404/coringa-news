import json,hashlib
from pathlib import Path
from scripts.passaporte_espacial_e398 import inspect_glb
from src.v4.formatos.ponte_espacial_e400 import select_and_compile
ROOT=Path('qa_spatial_e400')
def main():
    fixture=json.loads(Path('benchmarks/e400/wind-narrative.json').read_text())
    path=Path('motor4/public/e397f');meta=json.loads((path/'wind.asset.json').read_text())
    p=inspect_glb((path/'wind.glb').read_bytes(),meta['sha256'])
    asset={'id':'wind','sha256':meta['sha256'],'commercial_clearance':'pending'}
    profile=next(x for x in json.loads(Path('benchmarks/e397m/plans.json').read_text())['plans'] if x['id']=='wind')
    assert meta['provider_metadata']['license']=='CC0-1.0'
    # Registry is a reviewed illustrative candidate, never automatically licensed.
    assert 'rotor' in meta['provider_metadata']['parts']
    byname={n['name']:n for n in p['nodes'] if n['unique_name']}
    binding=fixture['registry']['wind_rotor']
    rotor=byname[binding['part']]
    assert all(byname[n]['parent']==rotor['index'] for n in binding['axis_evidence']['children'])
    chosen=select_and_compile(fixture['request'],fixture['facts'],[{'passport':p,'asset':asset,'art':profile,'roles':fixture['registry']}])
    assert chosen['route']=='spatial_candidate',chosen
    assert chosen['plan']['timeline']['duration']==10
    assert len(chosen['plan']['timeline']['tracks'])==1
    assert 'motion' not in chosen['plan']
    ROOT.mkdir(exist_ok=True)
    (ROOT/'plan.json').write_text(json.dumps(chosen,indent=2,ensure_ascii=False))
    (ROOT/'props.json').write_text(json.dumps({'plan':chosen['plan'],'variant':'depth','perf':'optimized'},ensure_ascii=False))
    (ROOT/'passport.json').write_text(json.dumps(p,indent=2))
    (ROOT/'facts.json').write_text(json.dumps(fixture['facts'],indent=2,ensure_ascii=False))
if __name__=='__main__':main()
