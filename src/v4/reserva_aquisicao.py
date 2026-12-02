"""E404: explicit cumulative budget contract, independent of a provider or theme.
Pure transitions and optimistic compare-and-swap adapter; not enabled in transport.
A reservation is not automatically reclaimed on a crash: only measured settlement
or a separately verified reconciliation may release it.
"""
import copy,re

class BudgetConflict(RuntimeError):pass
class BudgetBlocked(ValueError):pass

def counter(v):
    if type(v) is not int or v<0:raise ValueError('E404-RESERVE-COUNTER')
    return v

def ident(v):
    if not isinstance(v,str) or not re.fullmatch(r'[a-z0-9-]{1,100}',v):raise ValueError('E404-RESERVE-ID')
    return v

def initial(scope,limit_bytes,spent_bytes=0,*,history_complete):
    ident(scope);counter(limit_bytes);counter(spent_bytes)
    if not limit_bytes or history_complete is not True:raise BudgetBlocked('E404-RESERVE-HISTORY-INCOMPLETE')
    return {'schema':'coringa.acquisition.reservation.v1','publish':False,'scope':scope,'limit_bytes':limit_bytes,
            'baseline_bytes':spent_bytes,'attempts':{},'history_complete':True}

def totals(state):
    if state.get('schema')!='coringa.acquisition.reservation.v1' or state.get('publish') is not False or state.get('history_complete') is not True:
        raise BudgetBlocked('E404-RESERVE-STATE')
    ident(state['scope']);limit=counter(state['limit_bytes']);spent=counter(state['baseline_bytes']);reserved=0
    if not limit:raise ValueError('E404-RESERVE-LIMIT')
    livre=state.get('politica')=='CONTABILIZACAO_SEM_COTA'
    overrun=False;unknown=0
    for i,a in state['attempts'].items():
        ident(i);cap=a['reserved_bytes']
        if cap is None:
            if not livre:raise ValueError('E404-RESERVE-UNLIMITED')
        elif not counter(cap):raise ValueError('E404-RESERVE-ZERO')
        if a['status']=='RESERVED':
            if 'actual_bytes' in a:raise ValueError('E404-RESERVE-PENDING')
            if cap is None:unknown+=1
            else:reserved+=cap
        elif a['status']=='SETTLED':
            actual=counter(a['actual_bytes']);spent+=actual;overrun|=cap is not None and actual>cap
            if a['outcome'] not in ('SUCCESS','FAILURE','CANCELLED','RECONCILED'):raise ValueError('E404-RESERVE-OUTCOME')
        else:raise ValueError('E404-RESERVE-STATUS')
    if livre:return {'spent_bytes':spent,'reserved_bytes':reserved,'available_bytes':None,'blocked':overrun or unknown>0 or reserved>0,'open_unmetered_attempts':unknown,'politica':'CONTABILIZACAO_SEM_COTA'}
    return {'spent_bytes':spent,'reserved_bytes':reserved,'available_bytes':max(0,limit-spent-reserved),'blocked':overrun or spent+reserved>limit}

def reserve(state,attempt_id,amount):
    i=ident(attempt_id);t=totals(state)
    livre=state.get('politica')=='CONTABILIZACAO_SEM_COTA'
    if livre:
        if amount is not None:raise ValueError('E404-RESERVE-POLICY')
    elif not counter(amount):raise ValueError('E404-RESERVE-ZERO')
    if i in state['attempts']:
        a=state['attempts'][i]
        if a['status']=='RESERVED' and a['reserved_bytes']==amount:return copy.deepcopy(state)
        raise BudgetBlocked('E404-RESERVE-REPLAY')
    if t['blocked'] or (not livre and amount>t['available_bytes']):raise BudgetBlocked('E404-RESERVE-LIMIT')
    out=copy.deepcopy(state);out['attempts'][i]={'status':'RESERVED','reserved_bytes':amount}
    return out

def settle(state,attempt_id,actual,outcome):
    i=ident(attempt_id);counter(actual);totals(state)
    if outcome not in ('SUCCESS','FAILURE','CANCELLED','RECONCILED'):raise ValueError('E404-RESERVE-OUTCOME')
    a=state['attempts'].get(i)
    if not a:raise BudgetBlocked('E404-RESERVE-NOT-FOUND')
    if a['status']=='SETTLED':
        if a['actual_bytes']==actual and a['outcome']==outcome:return copy.deepcopy(state)
        raise BudgetBlocked('E404-RESERVE-SETTLEMENT-CONFLICT')
    out=copy.deepcopy(state);out['attempts'][i].update(status='SETTLED',actual_bytes=actual,outcome=outcome)
    # Never discard actual cost to make the limit look satisfied. An overrun
    # blocks further reservations, including when unrelated spare capacity exists.
    totals(out)
    return out

def transact(read,compare_and_swap,transition,*,retries=4):
    """read -> (state, opaque version); CAS must atomically reject stale version.
    Adapter raises BudgetConflict only on a definitive version mismatch.
    Network-ambiguous writes must not be blindly retried as successful.
    """
    if type(retries) is not int or not 1<=retries<=10:raise ValueError('E404-RESERVE-RETRIES')
    for _ in range(retries):
        state,version=read();totals(state);new=transition(state)
        try:
            compare_and_swap(version,new)
            return new
        except BudgetConflict:continue
    raise BudgetConflict('E404-RESERVE-CAS-EXHAUSTED')
