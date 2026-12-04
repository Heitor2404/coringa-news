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
    overrun=False;unknown=0;closed_unknown=0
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
        elif a['status']=='CLOSED_UNMEASURED':
            if not livre or cap is not None or 'actual_bytes' in a:raise ValueError('E404-RESERVE-UNMEASURED')
            _validar_encerramento(i,state['scope'],a.get('evidence'))
            closed_unknown+=1
        else:raise ValueError('E404-RESERVE-STATUS')
    if livre:return {'spent_bytes':spent,'reserved_bytes':reserved,'available_bytes':None,'blocked':overrun or unknown>0 or reserved>0,'open_unmetered_attempts':unknown,'closed_unmeasured_attempts':closed_unknown,'spent_bytes_complete':closed_unknown==0,'politica':'CONTABILIZACAO_SEM_COTA'}
    return {'spent_bytes':spent,'reserved_bytes':reserved,'available_bytes':max(0,limit-spent-reserved),'blocked':overrun or spent+reserved>limit}

def _validar_encerramento(attempt,scope,evidence):
    if not isinstance(evidence,dict) or set(evidence)!={'run_id','run_attempt','job_id','conclusion','reason'}:raise ValueError('E404-ENCERRAMENTO-EVIDENCIA')
    if any(type(evidence[k]) is not int or evidence[k]<=0 for k in ('run_id','run_attempt','job_id')) or evidence['conclusion'] not in ('failure','cancelled','timed_out') or evidence['reason']!='TERMINAL_SEM_MEDICAO_RECUPERAVEL':raise ValueError('E404-ENCERRAMENTO-EVIDENCIA')
    slug=scope.removeprefix('e405-validacao-')
    if scope=='e405-validacao-'+slug and slug and attempt==f"e254-{slug}-{evidence['run_id']}-{evidence['run_attempt']}":return
    raise ValueError('E404-ENCERRAMENTO-ESCOPO')

def encerrar_sem_medicao(state,attempt,evidence):
    """Only uncapped accounting; authenticated terminal job evidence required
    by the caller. Keep unknown bytes explicitly unknown, never zero or estimated."""
    totals(state);_validar_encerramento(attempt,state['scope'],evidence)
    a=state['attempts'].get(attempt)
    if state.get('politica')!='CONTABILIZACAO_SEM_COTA' or not a or a.get('reserved_bytes') is not None:raise BudgetBlocked('E404-ENCERRAMENTO-POLITICA')
    expected={'reserved_bytes':None,'status':'CLOSED_UNMEASURED','evidence':copy.deepcopy(evidence)}
    if a==expected:return copy.deepcopy(state)
    if a.get('status')!='RESERVED':raise BudgetBlocked('E404-ENCERRAMENTO-ESTADO')
    out=copy.deepcopy(state);out['attempts'][attempt]=expected;totals(out);return out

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
    if a['status']!='RESERVED':raise BudgetBlocked('E404-RESERVE-SETTLEMENT-CONFLICT')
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
