"""Actual private persistence, fake media bytes, no origin HTTP or paid API."""
import json,os
from pathlib import Path
from src.v4 import reserva_aquisicao as R
from scripts.reserva_cofre_e404 import Store,run_reserved

def main():
    scope='qa-e404-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
    store=Store.connect(scope,os.environ['GH_TOKEN'])
    store.create(R.initial(scope,1000,100,history_complete=True))
    stale,v=store.read()
    R.transact(store.read,store.cas,lambda s:R.reserve(s,'other-job',600))
    try:store.cas(v,R.reserve(stale,'stale-job',400))
    except R.BudgetConflict:pass
    else:raise AssertionError('STALE_WRITE_ACCEPTED')
    called=[]
    def factory(max_bytes):
        class Fake:
            bytes=0
        t=Fake();t.max_bytes=max_bytes;called.append(t);return t
    try:run_reserved(store,'denied-job',301,lambda t:None,transport_factory=factory)
    except R.BudgetBlocked:pass
    else:raise AssertionError('BUDGET_NOT_ENFORCED')
    assert not called
    def fail(t):t.bytes=125;raise ValueError('SYNTHETIC_PARTIAL_TRANSFER')
    try:run_reserved(store,'failed-job',200,fail,transport_factory=factory)
    except ValueError as e:
        assert str(e)=='SYNTHETIC_PARTIAL_TRANSFER'
    else:raise AssertionError('FAILURE_NOT_PROPAGATED')
    def ok(t):t.bytes=50;return 'fixture'
    assert run_reserved(store,'good-job',100,ok,transport_factory=factory)=='fixture'
    try:run_reserved(store,'good-job',100,ok,transport_factory=factory)
    except R.BudgetBlocked:pass
    else:raise AssertionError('DUPLICATE_OWNER')
    assert len(called)==2
    state,version=store.read();t=R.totals(state)
    assert t=={'spent_bytes':275,'reserved_bytes':600,'available_bytes':125,'blocked':False},t
    root=Path('qa_e404_persistent');root.mkdir(exist_ok=True)
    (root/'reservation.json').write_text(json.dumps({'publish':False,'scope':scope,'state':state,'totals':t,'branch_commit':version,'stale_write_rejected':True,'duplicate_owner_rejected':True,'blocked_before_transport':True,'origin_network_calls':0,'synthetic_media_bytes':True,'production_enabled':False},indent=2))
    print('E404 PERSISTENT RESERVATION VERIFIED',t,flush=True)
if __name__=='__main__':main()
