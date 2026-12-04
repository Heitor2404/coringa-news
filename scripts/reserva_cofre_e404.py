"""Persistent CAS on the existing private review branch. No force, no public state."""
import base64,hashlib,json,re
from src.v4 import reserva_aquisicao as R
from scripts.espelhar_revisao_cofre import BRANCH,checked_api

class Store:
    def __init__(self,scope,call):
        self.scope=R.ident(scope);self.call=call
        self.path='orcamentos/'+scope+'.json'
    @classmethod
    def connect(cls,scope,token):
        return cls(scope,checked_api(token))
    def head(self):
        h=self.call('GET','/git/ref/heads/'+BRANCH)['object']['sha']
        if not re.fullmatch('[a-f0-9]{40}',h):raise ValueError('E404-STORE-HEAD')
        return h
    def read_at(self,h):
        d=self.call('GET','/contents/'+self.path+'?ref='+h)
        if d['encoding']!='base64' or not 0<d['size']<=750000:raise ValueError('E404-STORE-FILE')
        raw=base64.b64decode(d['content'])
        if len(raw)!=d['size'] or hashlib.sha1(('blob '+str(len(raw))).encode()+b'\0'+raw).hexdigest()!=d['sha']:
            raise ValueError('E404-STORE-HASH')
        s=json.loads(raw)
        if s['scope']!=self.scope:raise ValueError('E404-STORE-SCOPE')
        R.totals(s)
        return s
    def read(self):
        h=self.head();return self.read_at(h),h
    def _write(self,h,s):
        R.totals(s)
        if s['scope']!=self.scope:raise ValueError('E404-STORE-SCOPE')
        raw=json.dumps(s,sort_keys=True,separators=(',',':')).encode()
        if len(raw)>750000:raise ValueError('E404-STORE-SIZE')
        if self.head()!=h:raise R.BudgetConflict('E404-STORE-STALE')
        parent=self.call('GET','/git/commits/'+h)
        blob=self.call('POST','/git/blobs',{'content':base64.b64encode(raw).decode(),'encoding':'base64'})
        tree=self.call('POST','/git/trees',{'base_tree':parent['tree']['sha'],'tree':[{'path':self.path,'mode':'100644','type':'blob','sha':blob['sha']}]})
        commit=self.call('POST','/git/commits',{'message':'Private acquisition budget '+self.scope,'tree':tree['sha'],'parents':[h]})
        try:
            self.call('PATCH','/git/refs/heads/'+BRANCH,{'sha':commit['sha'],'force':False})
        except RuntimeError as e:
            # Only definitive non-fast-forward conflicts retry. An ambiguous HTTP
            # timeout or other failure stays closed, not assumed committed.
            if str(e).startswith('COFRE_HTTP_422 PATCH ') and self.head()!=h:raise R.BudgetConflict('E404-STORE-STALE') from e
            raise
    def create(self,s):
        # Explicit initialization, never silently replace an existing budget.
        for _ in range(4):
            h=self.head()
            try:self.read_at(h)
            except RuntimeError as e:
                if not str(e).startswith('COFRE_HTTP_404 GET /contents/'+self.path):raise
            else:raise R.BudgetBlocked('E404-STORE-EXISTS')
            try:self._write(h,s);return
            except R.BudgetConflict:continue
        raise R.BudgetConflict('E404-STORE-CREATE')
    def cas(self,h,s):
        old=self.read_at(h)
        if any(old[k]!=s[k] for k in ('schema','scope','publish','history_complete','limit_bytes','baseline_bytes')):
            raise ValueError('E404-STORE-IMMUTABLE')
        if old.get('politica')!=s.get('politica'):raise ValueError('E404-STORE-POLICY')
        # Public interface is deliberately only legal transitions. No deletion
        # or rewriting prior settled attempts.
        for i,a in old['attempts'].items():
            n=s['attempts'].get(i)
            if not n or n['reserved_bytes']!=a['reserved_bytes'] or (a['status'] in ('SETTLED','CLOSED_UNMEASURED') and n!=a):
                raise ValueError('E404-STORE-HISTORY')
        self._write(h,s)

def run_reserved(store,attempt_id,cap,work,*,transport_factory=None):
    """Reserve before constructing a transport. One invocation owns one ID.
    If settlement fails, keep reservation held; never release unknown bytes."""
    from src.v4.aquisicao_documental import Transporte
    def begin(s):
        if attempt_id in s['attempts']:raise R.BudgetBlocked('E404-STORE-DUPLICATE-OWNER')
        return R.reserve(s,attempt_id,cap)
    R.transact(store.read,store.cas,begin)
    ceiling=float('inf') if cap is None else cap
    t=(transport_factory or Transporte)(max_bytes=ceiling)
    if t.max_bytes!=ceiling or t.bytes!=0:raise ValueError('E404-STORE-TRANSPORT')
    outcome='FAILURE'
    try:
        result=work(t);outcome='SUCCESS';return result
    finally:
        # Interrupted process can leave held reservation. It is intentionally
        # not released by another attempt or inferred from elapsed time.
        R.transact(store.read,store.cas,lambda s:R.settle(s,attempt_id,t.bytes,outcome))
