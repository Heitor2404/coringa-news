"""E400.5.1: allow reviewed search volumes without changing semantic hit target."""
from src.v4.formatos.ponte_espacial_e4002 import descendant
from src.v4.formatos.anotacoes_espaciais_e4004 import compile_annotations
def compile_regional(plan,passport,facts,registry):
    result=compile_annotations(plan,passport,facts,registry)
    for a in result:
        r=a.get('region')
        if r is None:continue
        nodes=passport['nodes'];n=r.get('radius_factor')
        if not (a['kind']=='callout' and r.get('evidence') and type(n) in (int,float) and 1<=n<=4 and descendant(nodes,a['part'],r.get('group')) and descendant(nodes,r.get('reference'),r.get('group')) and r['reference']!=a['part'] and plan['beats'][a['shot']]['part']==r['reference'] and plan['timeline']['shots'][a['shot']]['part']==r['group']):
            raise ValueError('REGION_UNVERIFIED')
    return result
