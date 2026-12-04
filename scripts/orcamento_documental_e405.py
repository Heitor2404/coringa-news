"""Attach persistent media-transfer accounting to E247 without resetting history.
Discovery/provider metadata outside the shared transport is NOT certified here.
Existing scopes only: initialization and history reconciliation are separate.
"""
import json,os
from pathlib import Path
from scripts.reserva_cofre_e404 import Store,run_reserved
from src.v4 import reserva_aquisicao as R,politica_aquisicao as PA
from src.v4.aquisicao_documental import Transporte

CHUNK=65536
def executar(argv,work,*,env=None,connect=None,factory=None):
    env=os.environ if env is None else env
    factory=Transporte if factory is None else factory
    flags=set(argv[4:])
    integral='--integral' in flags
    offline=bool(flags & {'--replay-privado','--somente-acervo','--revisar-acervo'})
    if offline:
        return work(factory(max_http=0,max_bytes=0,max_wait=0,max_elapsed=900))
    if not integral:
        # Historical discovery QA; not a certified cumulative production route.
        return work(factory(max_http=14,max_bytes=PA.DISCOVERY_CAP,max_wait=30,max_elapsed=900))
    if '--progressiva' not in flags:raise R.BudgetBlocked('E405-INTEGRAL-PROGRESSIVA')
    scope=env.get('CORINGA_ACQUISITION_SCOPE')
    attempt=env.get('CORINGA_ACQUISITION_ATTEMPT')
    token=env.get('GH_TOKEN')
    if not all((scope,attempt,token)):raise R.BudgetBlocked('E405-ESCOPO-PERSISTENTE-OBRIGATORIO')
    R.ident(scope);R.ident(attempt)
    store=(connect or Store.connect)(scope,token)
    state,_=store.read()
    if state['scope']!=scope:raise R.BudgetBlocked('E405-ESCOPO-DIVERGENTE')
    totals=R.totals(state)
    livre=state.get('politica')=='CONTABILIZACAO_SEM_COTA'
    if livre!=(env.get('CORINGA_SEM_COTA_DOCUMENTAL')=='1'):raise R.BudgetBlocked('E405-POLITICA-AQUISICAO-DIVERGENTE')
    cap=None if livre else min(PA.DOCUMENTARY_CAP+CHUNK,totals['available_bytes'])
    if totals['blocked'] or (not livre and cap<=CHUNK):raise R.BudgetBlocked('E405-SALDO-INSUFICIENTE')
    out=Path(argv[2]);out.mkdir(parents=True,exist_ok=True)
    (out/'reserva-aquisicao.json').unlink(missing_ok=True)
    (out/'reserva-aquisicao-medicao.json').unlink(missing_ok=True)
    def transport(max_bytes):
        return factory(max_http=float('inf') if livre else 54,max_bytes=max_bytes,max_wait=30,max_elapsed=1200 if livre else 900)
    def bounded(t):
        # Account for at most one overflowing chunk before a refusal.
        if not livre:t.max_bytes=cap-CHUNK
        outcome='FAILURE'
        try:
            result=work(t);outcome='SUCCESS';return result
        finally:
            # Save the measured count BEFORE any remote settlement, so a vault
            # outage cannot make the actual transfer count unrecoverable.
            from src.v4.checkpoint_incremental_e405 import escrever_atomico
            escrever_atomico(out/'reserva-aquisicao-medicao.json',{'schema':'coringa.aquisicao.medicao.v1','publish':False,'scope':scope,'attempt':attempt,'actual_bytes':t.bytes,'http':getattr(t,'http',None),'outcome':outcome})
    try:
        return run_reserved(store,attempt,cap,bounded,transport_factory=transport)
    finally:
        state,revision=store.read()
        receipt={'publish':False,'scope':scope,'attempt':attempt,'entry':state['attempts'].get(attempt),
                 'totals':R.totals(state),'ledger_commit':revision,'coverage':'SHARED_MEDIA_TRANSPORT_ONLY',
                 'metadata_network_accounted':False}
        (out/'reserva-aquisicao.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
