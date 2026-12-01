"""Read-only inventory. Path presence and YAML structure are not proof of execution."""
import json,re,sys
from pathlib import Path
import yaml
ROOT=Path(__file__).resolve().parents[1]
MATRIX=ROOT/'docs/arquitetura/MATRIZ_ADERENCIA_E405.json'
def inspect():
    m=json.loads(MATRIX.read_text(encoding='utf8'))
    history=(ROOT/'docs/CONTINUIDADE_PROXIMO_CHAT.md').read_text(encoding='utf8')
    sections=set(map(int,re.findall(r'^## (\d+)\.',history,re.M)))
    errors=[];ids=set()
    for r in m['rules']:
        if r['id'] in ids:errors.append('DUPLICATE '+r['id'])
        ids.add(r['id'])
        if not set(r['history'])<=sections:errors.append('HISTORY '+r['id'])
        for p in r['implementation']+r['tests']:
            if not (ROOT/p).is_file():errors.append('MISSING '+p)
        if r['global_approval'] or r['canonical_execution_proven']:errors.append('UNSUPPORTED_APPROVAL '+r['id'])
    if m['rule_count']!=len(ids) or m['audit_complete'] or m['publish']:errors.append('MATRIX_SCOPE')
    workflows=[]
    for p in sorted((ROOT/'.github/workflows').glob('*.y*ml')):
        try:
            w=yaml.safe_load(p.read_text(encoding='utf8'));on=w.get('on',w.get(True,{}))
            triggers=list(on) if isinstance(on,(dict,list)) else [on] if isinstance(on,str) else []
            body=p.read_text(encoding='utf8')
            workflows.append({'path':str(p.relative_to(ROOT)),'triggers':triggers,
                'direct_render_signal':bool(re.search(r'remotion render|renderMedia|ffmpeg|render_.*\.py',body)),
                'telegram_signal':bool(re.search(r'TELEGRAM_BOT_TOKEN|documentario_telegram|sendVideo|previa_telegram',body)),
                'canonical_signal':bool(re.search(r'qa_documentario_integral_e254|aderencia_motor_e405|filme_editorial',body)),
                'classification':'STATIC_SIGNAL_ONLY_REVIEW_REQUIRED'})
        except Exception as e:errors.append('YAML '+p.name+' '+type(e).__name__)
    return {'schema':'coringa.audit.inventory.e405.v1','rule_count':len(ids),'workflows':workflows,
            'errors':errors,'publish':False,'audit_complete':False,'execution_verified':False}
def main():
    result=inspect()
    Path(sys.argv[1]).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print('E405:',result['rule_count'],'rules;',len(result['workflows']),'workflows; errors:',result['errors'])
    return 1 if result['errors'] else 0
if __name__=='__main__':raise SystemExit(main())
