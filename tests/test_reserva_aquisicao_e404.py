import copy,pytest
from src.v4.reserva_aquisicao import initial,totals,reserve,settle,transact,BudgetBlocked,BudgetConflict

def fresh():return initial('episode-test',1000,100,history_complete=True)

def test_incomplete_history_blocks_initialization():
    with pytest.raises(BudgetBlocked,match='HISTORY'):initial('episode-test',1000,100,history_complete=False)

def test_parallel_reservations_and_settlement():
    s=reserve(fresh(),'run-a',600)
    assert totals(s)=={'spent_bytes':100,'reserved_bytes':600,'available_bytes':300,'blocked':False}
    with pytest.raises(BudgetBlocked,match='LIMIT'):reserve(s,'run-b',301)
    s=reserve(s,'run-b',300)
    s=settle(s,'run-a',250,'FAILURE')
    assert totals(s)=={'spent_bytes':350,'reserved_bytes':300,'available_bytes':350,'blocked':False}
    assert settle(s,'run-a',250,'FAILURE')==s
    with pytest.raises(BudgetBlocked,match='SETTLEMENT'):settle(s,'run-a',0,'SUCCESS')

def test_pending_reservation_never_freed_by_retry():
    s=reserve(fresh(),'run-a',800)
    assert reserve(s,'run-a',800)==s
    with pytest.raises(BudgetBlocked,match='REPLAY'):reserve(s,'run-a',1)
    with pytest.raises(BudgetBlocked,match='LIMIT'):reserve(s,'run-b',101)
    with pytest.raises(BudgetBlocked,match='NOT-FOUND'):settle(s,'run-z',0,'CANCELLED')

def test_overrun_recorded_and_blocks_new_acquisition():
    s=settle(reserve(fresh(),'run-a',100),'run-a',101,'FAILURE')
    assert totals(s)['spent_bytes']==201 and totals(s)['blocked']
    with pytest.raises(BudgetBlocked):reserve(s,'run-b',1)

def test_cas_recomputes_after_competing_writer():
    s=fresh();version=0
    def read():return copy.deepcopy(s),version
    def cas(v,new):
        nonlocal s,version
        if version==0:
            s=reserve(s,'other',800);version+=1;raise BudgetConflict()
        if v!=version:raise BudgetConflict()
        s=copy.deepcopy(new);version+=1
    with pytest.raises(BudgetBlocked,match='LIMIT'):transact(read,cas,lambda st:reserve(st,'mine',101))
    assert 'mine' not in s['attempts'] and 'other' in s['attempts']

def test_ambiguous_error_not_retried():
    calls=[]
    def cas(v,s):calls.append(v);raise TimeoutError()
    with pytest.raises(TimeoutError):transact(lambda:(fresh(),'v1'),cas,lambda s:reserve(s,'a',1))
    assert calls==['v1']

def test_cas_exhaustion_and_success():
    def conflict(v,s):raise BudgetConflict()
    with pytest.raises(BudgetConflict,match='EXHAUSTED'):transact(lambda:(fresh(),0),conflict,lambda s:reserve(s,'a',1),retries=2)
    saved=[]
    out=transact(lambda:(fresh(),0),lambda v,s:saved.append(s),lambda s:reserve(s,'a',1))
    assert saved==[out]
