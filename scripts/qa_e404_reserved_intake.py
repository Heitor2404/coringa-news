"""Private real-origin pilot. Shared persistent budget across two isolated jobs.
A fresh QA scope is not migration of incomplete historical production accounting.
"""
import json,os,sys
from pathlib import Path
from scripts.reserva_cofre_e404 import Store,run_reserved
from src.v4 import reserva_aquisicao as R,politica_aquisicao as PA
from src.v4.aquisicao_documental import Transporte

def main():
    scope='qa-e404-origin-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
    store=Store.connect(scope,os.environ['GH_TOKEN'])
    if '--init' in sys.argv:
        store.create(R.initial(scope,PA.DOCUMENTARY_CAP,0,history_complete=True));return
    if '--summary' in sys.argv:
        s,v=store.read();root=Path('qa_e404_origin');root.mkdir(exist_ok=True)
        t=R.totals(s)
        (root/'reservation.json').write_text(json.dumps({'publish':False,'scope':scope,'state':s,'totals':t,'branch_commit':v,'production_enabled':False,'scope_only_new_origin_attempts':True},indent=2))
        assert len(s['attempts'])==2 and all(a['status']=='SETTLED' for a in s['attempts'].values()) and not t['blocked'],t
        return
    # Media dependencies are needed only by acquisition jobs, not ledger operations.
    from scripts import qa_e403_wind_coverage as W
    case=os.environ['MEDIA_CASE']
    assert case in ('usgs_kilauea_timelapse','usgs_kilauea_2018_front')
    base=PA.VIDEO_CAP+6_000_000
    # Transport counts a final overflowing chunk before rejection. Reserve one
    # complete chunk beyond the transport's configured limit.
    cap=base+65536
    attempt=case.replace('_','-')
    def factory(max_bytes):
        return Transporte(max_bytes=max_bytes,max_http=4,max_wait=0,max_elapsed=480)
    def work(t):
        t.max_bytes=base
        W.main(transport=t)
        a=json.loads((W.ROOT/'acquisition.json').read_text())
        if a.get('decode') is not True or a['errors']:raise ValueError('E404-INTAKE-NOT-DECODED')
        assert a['network']['bytes']==t.bytes
    try:
        run_reserved(store,attempt,cap,work,transport_factory=factory)
    finally:
        s,v=store.read()
        W.ROOT.mkdir(exist_ok=True)
        (W.ROOT/'reservation.json').write_text(json.dumps({'publish':False,'scope':scope,'attempt':attempt,'entry':s['attempts'].get(attempt),'totals':R.totals(s),'branch_commit':v,'production_enabled':False},indent=2))
if __name__=='__main__':main()
