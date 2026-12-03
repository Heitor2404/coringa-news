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
    hold=json.loads((ROOT/'docs/arquitetura/PORTAO_CONSOLIDACAO_E405.json').read_text(encoding='utf8'))
    if hold.get('schema')!='coringa.consolidation.hold.v1' or hold.get('production_hold') is not True or hold.get('publication_allowed') is not False:errors.append('HOLD_CONTRACT')
    # The register is a separate source: every historical error is inventoried,
    # never automatically treated as current approval or a mandatory legacy render.
    from src.v3 import memoria
    errors.extend('MEMORY '+x for x in memoria.problemas_registro())
    records=memoria.erros()
    historical=[{'id':e['id'],'title':e['titulo'],'status':e['estado'],'severity':e['gravidade'],'tests':e.get('testes',[]),
                 'canonical_revalidated':False} for e in records]
    workflows=[]
    for p in sorted((ROOT/'.github/workflows').glob('*.y*ml')):
        try:
            w=yaml.safe_load(p.read_text(encoding='utf8'));on=w.get('on',w.get(True,{}))
            triggers=list(on) if isinstance(on,(dict,list)) else [on] if isinstance(on,str) else []
            body=p.read_text(encoding='utf8')
            path=str(p.relative_to(ROOT))
            classification='STATIC_SIGNAL_ONLY_REVIEW_REQUIRED'
            if path in hold['historical_episode_workflows']:
                classification='HISTORICAL_QUARANTINE'
                jobs=w.get('jobs',{})
                if triggers!=['workflow_dispatch'] or 'audit_hold' not in jobs or any(j.get('if')!='${{ false }}' for key,j in jobs.items() if key!='audit_hold'):errors.append('HISTORICAL_ROUTE_BYPASS '+path)
            elif path==hold['canonical_route']:
                classification='CANONICAL_PRODUCTION_ON_HOLD_PRIVATE_VALIDATION_EXCEPTION'
                if 'python3 -m scripts.portao_validacao_privada_e405' not in body or 'private_validation, production' not in body or 'CORINGA_ACQUISITION_SCOPE: ${{ matrix.acquisition_scope }}' not in body:errors.append('PRIVATE_VALIDATION_GATE_MISSING')
                if 'production_hold == false and .global_certification == true' not in body:errors.append('CANONICAL_HOLD_BYPASS')
                if 'test "$RENDER_VERIFIED" = true' not in body or '.audio_sent_status == "MEASURED_PASS"' not in body:errors.append('CANONICAL_FINAL_GATE_MISSING')
            elif path==hold['known_legacy_route']:
                classification='LEGACY_PRODUCTION_BRANCH_BLOCKED'
                if "github.ref != 'refs/heads/atlas-direcao-visual-20261118'" not in body:errors.append('LEGACY_BRANCH_BYPASS')
            elif path in ('.github/workflows/qa-e405-replay-integral.yml','.github/workflows/qa-replay-narrado-e304.yml'):
                classification='REJECTED_PHOTO_ONLY_REPLAY_QUARANTINE'
                steps=w.get('jobs',{}).get('replay',{}).get('steps',[])
                if triggers!=['workflow_dispatch'] or not steps or 'SLIDESHOW_PASSIVO_INTEGRAL' not in steps[0].get('run','') or 'exit 1' not in steps[0].get('run',''):errors.append('PHOTO_REPLAY_BYPASS '+path)
            elif path=='.github/workflows/qa-atlas-localizacao-e219.yml':
                classification='HISTORICAL_VISUAL_QUARANTINE_REGRESSION_ONLY'
                steps=w.get('jobs',{}).get('map',{}).get('steps',[])
                visual=[s for s in steps if s.get('name') in ('Render real de localizacao sem voz','Cifrar diagnostico e mapas privados') or str(s.get('uses','')).startswith('actions/upload-artifact@')]
                if len(visual)!=3 or any(s.get('if')!='${{ false }}' for s in visual) or not any(s.get('name')=='Regressao da ponte' and not s.get('if') for s in steps):errors.append('E219_HISTORICAL_VISUAL_BYPASS '+path)
            elif path in ('.github/workflows/qa-e405-cartografia-integrada.yml','.github/workflows/qa-e405-explicacao.yml','.github/workflows/qa-e405-motion.yml'):classification='PRIVATE_GEOMETRY_PROOF'
            workflows.append({'path':path,'triggers':triggers,
                'direct_render_signal':bool(re.search(r'remotion render|renderMedia|ffmpeg|render_.*\.py',body)),
                'telegram_signal':bool(re.search(r'TELEGRAM_BOT_TOKEN|documentario_telegram|sendVideo|previa_telegram',body)),
                'canonical_signal':bool(re.search(r'qa_documentario_integral_e254|aderencia_motor_e405|filme_editorial',body)),
                'classification':classification})
        except Exception as e:errors.append('YAML '+p.name+' '+type(e).__name__)
    return {'schema':'coringa.audit.inventory.e405.v1','rule_count':len(ids),'workflows':workflows,
            'errors':errors,'historical_errors':historical,'historical_error_count':len(historical),'publish':False,'audit_complete':False,'execution_verified':False}
def main():
    result=inspect()
    Path(sys.argv[1]).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print('E405:',result['rule_count'],'rules;',len(result['workflows']),'workflows; errors:',result['errors'])
    return 1 if result['errors'] else 0
if __name__=='__main__':raise SystemExit(main())
