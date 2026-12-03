import copy,json,hashlib
import pytest
from scripts.orcamento_documental_e405 import executar,CHUNK
from src.v4 import reserva_aquisicao as R
from src.v4.formatos.stage_bytes_e405 import preservar
class FakeStore:
    def __init__(self):self.s=R.initial('scope',1_000_000,100_000,history_complete=True);self.v=0
    def read(self):return copy.deepcopy(self.s),self.v
    def cas(self,v,s):
        assert v==self.v;self.s=copy.deepcopy(s);self.v+=1
class Transport:
    def __init__(self,**kw):self.__dict__.update(kw);self.bytes=0
def args(tmp,*flags):return ['e247','spec',str(tmp),'case',*flags]
def env(attempt='run-a'):return {'CORINGA_ACQUISITION_SCOPE':'scope','CORINGA_ACQUISITION_ATTEMPT':attempt,'GH_TOKEN':'fake'}
def test_missing_scope_blocks_before_transport(tmp_path):
    with pytest.raises(R.BudgetBlocked,match='ESCOPO'):
        executar(args(tmp_path,'--integral','--progressiva'),lambda t:pytest.fail('work'),env={},factory=lambda **k:pytest.fail('transport'))
def test_cumulative_and_failure_accounting(tmp_path):
    st=FakeStore()
    def fail(t):
        assert t.max_bytes==900_000-CHUNK
        t.bytes=123_000;raise RuntimeError('sample failed')
    with pytest.raises(RuntimeError):
        executar(args(tmp_path,'--integral','--progressiva'),fail,env=env(),connect=lambda *a:st,factory=Transport)
    assert R.totals(st.s)['spent_bytes']==223_000
    r=json.loads((tmp_path/'reserva-aquisicao.json').read_text())
    assert r['entry']['outcome']=='FAILURE' and r['metadata_network_accounted'] is False
    def next_work(t):assert t.max_bytes==777_000-CHUNK;t.bytes=1
    executar(args(tmp_path,'--integral','--progressiva'),next_work,env=env('run-b'),connect=lambda *a:st,factory=Transport)
    assert R.totals(st.s)['spent_bytes']==223001
    with pytest.raises(R.BudgetBlocked):
        executar(args(tmp_path,'--integral','--progressiva'),lambda t:pytest.fail('duplicate'),env=env(),connect=lambda *a:st,factory=Transport)
def test_replay_transport_zero(tmp_path):
    def work(t):assert t.max_http==0 and t.max_bytes==0
    executar(args(tmp_path,'--integral','--progressiva','--replay-privado'),work,env={},factory=Transport)
def test_stage_verifies_cache_and_source(tmp_path):
    s=tmp_path/'source';d=tmp_path/'dest';s.write_bytes(b'abc');h=hashlib.sha256(b'abc').hexdigest()
    preservar(d,h,source=s);assert d.read_bytes()==b'abc'
    d.write_bytes(b'bad')
    with pytest.raises(ValueError,match='CACHE-HASH'):preservar(d,h,source=s)
    d.unlink();s.write_bytes(b'changed')
    with pytest.raises(ValueError,match='STAGE-HASH'):preservar(d,h,source=s)
    assert not d.exists() and not list(tmp_path.glob('.stage-*'))
