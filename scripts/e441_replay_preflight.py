"""Private exact E440 review replay, no new inference or GPU."""
import os,sys,json
from pathlib import Path
from scripts import e440_source_preflight as S,e412_full_documentary as F

def main(path):
    original=S.read(path)
    os.environ.update(CORINGA_E406_SEM_NOVA_VOZ='1',CORINGA_E441_WAN_AUDIT='1',
                      CORINGA_E415_WAN_FREE='0')
    ready=F.prepare(review_existing=lambda stage:S.review(stage,archived=original))
    result=S.read(F.REPORT)
    result.update(voice_authorized=False,commercial_approval=False,final_art_approval=False)
    S.write(F.REPORT,result)
    print('E441_REPLAY',json.dumps({'ready':bool(ready),'status':result.get('status'),
        'capacity_s':result.get('capacity_s'),'missing_core':result.get('missing_core'),
        'opening':S.read(Path('stage_documental/e254/plano-adaptativo-e405.json')).get('opening_diagnostic_e441'),
        'wan':S.read(Path('stage_documental/e254/wan-audit-e441.json'))},ensure_ascii=False),flush=True)

if __name__=='__main__':main(sys.argv[1])
