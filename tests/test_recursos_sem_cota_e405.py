import json,copy
import pytest
from src.v4 import orcamento_visao as O,reserva_aquisicao as R
from scripts.reserva_cofre_e404 import run_reserved
from scripts.operacao_integral_e405 import quotas
from src.v4.formatos import revisao_documental as D

def test_vision_and_tts_preserve_history_without_total_caps(tmp_path):
    a=O.ArmazemLocal(tmp_path/'vision.json')
    O.abrir('vision',limite_logico=1,limite_operacoes=2,armazem=a)
    first=O.reservar('vision','geral',armazem=a)
    O.liquidar('vision',first['id'],operacoes=2,armazem=a)
    old=json.loads(a.caminho.read_text())
    a.aplicar(lambda lv:({**lv,'politica':'CONTABILIZACAO_SEM_COTA'},None))
    for i in range(5):
        ticket=O.reservar('vision','geral',limite_finalidade=1,armazem=a)
        with pytest.raises(O.SaldoEsgotado):O.reservar('vision','geral',armazem=a)
        O.liquidar('vision',ticket['id'],operacoes=1,armazem=a)
    new=json.loads(a.caminho.read_text())
    assert new['eventos'][0]==old['eventos'][0] and new['limite_logico']==1
    assert O.saldo('vision',armazem=a)['saldo_logico'] is None
    assert O.saldo('vision',armazem=a)['logicas_consumidas']==6

def test_transfer_accounting_beyond_old_ceiling():
    s=R.initial('scope',100,0,history_complete=True)
    s=R.settle(R.reserve(s,'old',100),'old',80,'SUCCESS')
    s['politica']='CONTABILIZACAO_SEM_COTA'
    old=copy.deepcopy(s['attempts']['old'])
    s=R.reserve(s,'new',None)
    assert R.totals(s)['blocked']
    with pytest.raises(R.BudgetBlocked):R.reserve(s,'other',None)
    s=R.settle(s,'new',1000,'FAILURE')
    assert s['attempts']['old']==old and R.totals(s)['spent_bytes']==1080
    assert R.totals(s)['available_bytes'] is None and not R.totals(s)['blocked']

def test_quota_preflight_requires_marked_reconciled_books():
    v={'autorizacao':'vision','politica':'CONTABILIZACAO_SEM_COTA','reservas_nao_liquidadas':0,'max_operacoes_por_chamada':2}
    t={**v,'autorizacao':'tts-voice','max_operacoes_por_chamada':1}
    assert quotas('vision','tts-voice',saldo=lambda x:v if x=='vision' else t,livre=True)['attempt_cap']==2
    with pytest.raises(ValueError):quotas('vision','tts-voice',saldo=lambda x:{**(v if x=='vision' else t),'reservas_nao_liquidadas':1},livre=True)

def test_discovery_stops_on_empty_batches_not_fixed_documentary_quota():
    n={'id':'n','necessidade':'registro','pesquisa':{'consultas_en':['river']}}
    calls=[]
    def search(n,limit,attempted):
        calls.append(limit)
        return {'id':'n','buscas':[{'fonte':'fixture','consulta':str(len(calls))}],'candidatos':[]}
    r=D.cobertura_progressiva(n,search,lambda *a:pytest.fail('no candidate'),pode_buscar=lambda:True,pode_inspecionar=lambda:True,max_buscas=float('inf'),max_tentativas=float('inf'),parar_sem_progresso=True)
    assert len(calls)==3 and r['diagnostico']['parada']=='REPLANEJAR_SEM_NOVOS_CANDIDATOS'


def test_canonical_workflow_has_no_hidden_total_call_caps():
    from pathlib import Path
    wf=Path('.github/workflows/qa-documentario-integral-e254.yml').read_text()
    assert 'CAIXA_MAX_CHAMADAS:' not in wf
    assert "CAIXA_TETO_USD: '0'" in wf

def test_unlimited_transfer_wrapper_preserves_receipt(tmp_path):
    from scripts.orcamento_documental_e405 import executar
    class Store:
        def __init__(self):
            self.s=R.initial('scope',100,0,history_complete=True)
            self.s['politica']='CONTABILIZACAO_SEM_COTA'
            self.v=0
        def read(self):return copy.deepcopy(self.s),self.v
        def cas(self,v,s):
            assert v==self.v
            self.s=copy.deepcopy(s);self.v+=1
    class Transport:
        def __init__(self,**kw):self.__dict__.update(kw);self.bytes=0
    st=Store()
    env={'CORINGA_ACQUISITION_SCOPE':'scope','CORINGA_ACQUISITION_ATTEMPT':'run-a','GH_TOKEN':'fake','CORINGA_SEM_COTA_DOCUMENTAL':'1'}
    def work(t):
        assert t.max_bytes==float('inf') and t.max_http==float('inf')
        t.bytes=500
    executar(['e247','spec',str(tmp_path),'case','--integral','--progressiva'],work,env=env,connect=lambda *a:st,factory=Transport)
    rec=json.loads((tmp_path/'reserva-aquisicao.json').read_text())
    assert rec['entry']['reserved_bytes'] is None and rec['totals']['spent_bytes']==500
    assert rec['totals']['available_bytes'] is None


def test_recovery_waves_are_fair_and_stop_completed_or_stalled():
    needs=[{'id':i} for i in ('a','b','c')]
    rows={i:{'estado':'LACUNA_PENDENTE'} for i in ('a','b','c')}
    states={i:{} for i in rows}
    order=[]
    for n in D.ondas_pendentes(needs,rows,states,lambda:True):
        i=n['id'];order.append(i)
        if i=='a':
            states[i].setdefault('buscas_vistas',set()).add(len(order))
            if order.count(i)==2:rows[i]={'estado':'CANDIDATO_PRIVADO_REVISADO'}
        elif i=='c':rows[i]={'estado':'LACUNA_PENDENTE','diagnostico':{'parada':'REPLANEJAR_SEM_NOVOS_CANDIDATOS'}}
    assert order==['a','b','c','a']

def test_no_progress_accumulates_across_turns():
    n={'id':'n','necessidade':'registro','pesquisa':{'consultas_en':['river']}}
    st={};calls=[]
    def search(n,limit,attempted):
        calls.append(limit)
        return {'id':'n','buscas':[{'fonte':'fixture','consulta':str(len(calls))}],'candidatos':[]}
    for turn in range(1,5):
        r=D.cobertura_progressiva(n,search,lambda *a:pytest.fail('no candidate'),pode_buscar=lambda:True,pode_inspecionar=lambda:True,max_buscas=turn,max_tentativas=1,parar_sem_progresso=True,estado=st)
    assert len(calls)==3 and r['diagnostico']['parada']=='REPLANEJAR_SEM_NOVOS_CANDIDATOS'

def test_local_integral_review_uses_accounting_without_legacy_cap():
    from scripts.qa_revisao_documental_e247 import modo_contabilizacao_integral
    env={'CORINGA_E405_CANONICAL':'1','CORINGA_SEM_COTA_DOCUMENTAL':'1'}
    assert modo_contabilizacao_integral(True,False,env)
    assert not modo_contabilizacao_integral(True,True,env)
    assert not modo_contabilizacao_integral(False,False,env)
    assert not modo_contabilizacao_integral(True,False,{})


def test_encerramento_sem_medicao_nao_inventa_consumo_e_preserva_historico():
    s=R.initial('e405-validacao-jubartes',100,0,history_complete=True)
    s['politica']='CONTABILIZACAO_SEM_COTA'
    attempt='e254-jubartes-47411428965-1'
    s=R.reserve(s,attempt,None)
    evidence={'run_id':47411428965,'run_attempt':1,'job_id':145317283908,'conclusion':'failure','reason':'TERMINAL_SEM_MEDICAO_RECUPERAVEL'}
    assert R.totals(s)['blocked']
    for patch in ({'conclusion':'in_progress'},{'run_id':123},{'reason':'unknown'}):
        with pytest.raises(ValueError):R.encerrar_sem_medicao(s,attempt,{**evidence,**patch})
    v=R.encerrar_sem_medicao(s,attempt,evidence)
    assert 'actual_bytes' not in v['attempts'][attempt]
    assert not R.totals(v)['blocked'] and not R.totals(v)['spent_bytes_complete']
    assert R.totals(v)['closed_unmeasured_attempts']==1
    assert R.encerrar_sem_medicao(v,attempt,evidence)==v
    with pytest.raises(R.BudgetBlocked):R.settle(v,attempt,0,'FAILURE')
    assert R.reserve(v,'new',None)['attempts'][attempt]==v['attempts'][attempt]
    legacy=R.reserve(R.initial('e405-validacao-jubartes',100,0,history_complete=True),attempt,50)
    with pytest.raises(R.BudgetBlocked):R.encerrar_sem_medicao(legacy,attempt,evidence)
