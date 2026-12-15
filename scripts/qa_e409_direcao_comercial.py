"""Check the artistic handoff against the exact registered commercial briefs.
No plan modifies or grants coverage to any need. Offline only.
"""
import json
from pathlib import Path
ROOT=Path('benchmarks/e409')
def check(doc,briefs):
    if doc.get('schema')!='coringa.e409.direcao_visual_comercial.v1' or any(doc.get(k) is not False for k in ('publish','coverage_credit','art_approval')):
        raise ValueError('E409-ART-SCOPE')
    result={}
    for case,items in doc['cases'].items():
        brief=briefs[case];needs={n['id']:n for n in brief['necessidades']}
        if len(items)!=len(needs) or {x['need'] for x in items}!=set(needs):raise ValueError('E409-ART-NEEDS')
        for x in items:
            n=needs[x['need']]
            if x['approved'] is not False or x['kind']!=n['necessidade'] or not x['direction'].strip():raise ValueError('E409-ART-BINDING')
            if x['route']=='MODELO_ROTULADO' and n['necessidade']!='lacuna_explicativa':raise ValueError('E409-MODEL')
            if n['necessidade']=='territorio' and x['route']!='MAPA':raise ValueError('E409-MAP')
            if n.get('evidencia_visual')=='movimento' and x['route'] not in ('ABERTURA_FILMADA','OBSERVACAO','DADOS_OBSERVADOS'):raise ValueError('E409-MOTION')
        policy=brief['editorial_asset_first'];core=set(policy['core_units'])
        mapping={**policy['review_units'],**policy['complement_units']}
        result[case]={'needs':len(items),'core_units':len(core),'core_needs':sum(mapping.get(x['need']) in core for x in items),
                      'maps':sum(x['route']=='MAPA' for x in items),'motion':sum(x['route'] in ('ABERTURA_FILMADA','OBSERVACAO','DADOS_OBSERVADOS') for x in items),
                      'coverage_credit':False,'art_approval':False}
    return result
def main():
    d=json.loads((ROOT/'direcao_visual_comercial_20261214.json').read_text())
    b={k:json.loads((ROOT/(k+'_brief.json')).read_text())['caso'] for k in d['cases']}
    print('E409 ART HANDOFF '+json.dumps(check(d,b),ensure_ascii=True),flush=True)
if __name__=='__main__':main()
