"""Canonical private operation contract. Select reviewed specs, not arbitrary shell paths.
Only existing authorizations; never create/expand quota at workflow startup."""
import hashlib,json,os,re,sys
from pathlib import Path
from src.v4 import orcamento_visao as O
ROOT=Path(__file__).resolve().parents[1]
CASES={'gelo_paisagem':'benchmarks/e254/documentario.json','kilauea':'benchmarks/e403/documentarios.json','eolica':'benchmarks/e403/documentarios.json','ondas':'benchmarks/e403/documentarios.json'}
from scripts.portao_validacao_privada_e405 import struct_cases,SPEC as PRIVATE_SPEC,current as gate
PRIVATE_CASES=struct_cases()

def case_slug(case_id):
    if case_id not in (*CASES,*struct_cases()):raise ValueError('E405-CASO-NAO-REGISTRADO')
    from src.v4.reserva_aquisicao import ident
    return ident(case_id.replace('_','-'))

def select(case_id,*,mode='production'):
    if mode=='private_validation':
        if case_id not in struct_cases():raise ValueError('E405-CASO-NAO-REGISTRADO')
        path=PRIVATE_SPEC
    elif mode=='production' and case_id in CASES:path=CASES[case_id]
    else:raise ValueError('E405-CASO-NAO-REGISTRADO')
    data=(ROOT/path).read_bytes();spec=json.loads(data)
    cases=[c for c in spec['cases'] if c['id']==case_id]
    if spec.get('publish') is not False or len(cases)!=1:raise ValueError('E405-CASO-ESCOPO')
    case=cases[0];title=case['tema']
    if not isinstance(title,str) or not title.strip() or any(c in title for c in '\r\n'):raise ValueError('E405-TITULO')
    return {'case_id':case_id,'spec':path,'spec_sha256':hashlib.sha256(data).hexdigest(),'title':title,'publish':False}
def quotas(vision,tts,*,saldo=None,livre=False):
    if not isinstance(vision,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}',vision) or vision.startswith('tts-'):
        raise ValueError('E405-VISAO-AUTORIZACAO')
    if not isinstance(tts,str) or not re.fullmatch(r'tts-[a-z0-9-]{1,60}',tts):
        raise ValueError('E405-TTS-AUTORIZACAO')
    saldo=saldo or O.saldo
    v,t=saldo(vision),saldo(tts)
    if v['autorizacao']!=vision or t['autorizacao']!=tts:raise ValueError('E405-LIVRO-DIVERGENTE')
    cap=v['max_operacoes_por_chamada']
    if type(cap) is not int or cap<1:raise ValueError('E405-VISAO-TETO-TECNICO')
    if livre:
        if any(x.get('politica')!='CONTABILIZACAO_SEM_COTA' or x.get('reservas_nao_liquidadas')!=0 for x in (v,t)) or t['max_operacoes_por_chamada']!=1:raise ValueError('E405-POLITICA-LIVROS')
        return {'vision':vision,'tts':tts,'attempt_cap':cap,'politica':'CONTABILIZACAO_SEM_COTA'}
    if v['saldo_logico'] is None or v['saldo_logico']<1 or v['saldo_operacoes']<cap:raise O.SaldoEsgotado('E405-VISAO-SEM-SALDO')
    if (t['limite_logico'],t['limite_operacoes'],t['max_operacoes_por_chamada'])!=(2,2,1) or min(t['saldo_logico'],t['saldo_operacoes'])<1:
        raise O.SaldoEsgotado('E405-TTS-SEM-SALDO')
    return {'vision':vision,'tts':tts,'attempt_cap':cap}
def abrir_livros_comerciais(case_id,books,token,*,armazem=None,store=None):
    """E407: a commercial pauta registered by the owner in the gate (data, not
    code) gets its three accounting-only books on first launch: zero USD,
    CONTABILIZACAO_SEM_COTA, never replacing nor widening an existing book."""
    from scripts.portao_validacao_privada_e405 import commercial_cases
    if case_id not in commercial_cases():return False
    import time
    from scripts.reserva_cofre_e404 import Store
    from src.v4 import reserva_aquisicao as R
    t=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
    for aut,lim,ops,cap in ((books['vision'],20,40,2),(books['tts'],2,2,1)):
        def fn(lv,aut=aut,lim=lim,ops=ops,cap=cap):
            if lv is None:
                lv={'autorizacao':aut,'limite_logico':lim,'limite_operacoes':ops,'max_operacoes_por_chamada':cap,'teto_usd':0,'criado_em':t,'eventos':[],'politica':'CONTABILIZACAO_SEM_COTA'}
                return lv,True
            if lv.get('politica')!='CONTABILIZACAO_SEM_COTA' or lv.get('teto_usd')!=0:raise ValueError('E407-LIVRO-COMERCIAL-POLITICA')
            return None,False
        (armazem(aut) if armazem else O.armazem_padrao(aut)).aplicar(fn)
    st=(store or Store.connect)(books['acquisition'],token)
    try:st.read()
    except RuntimeError as e:
        if '404' not in str(e):raise
        st.create({'attempts':{},'baseline_bytes':0,'history_complete':True,'limit_bytes':3000000000,'politica':'CONTABILIZACAO_SEM_COTA','publish':False,'schema':'coringa.acquisition.reservation.v1','scope':books['acquisition']})
    return True

def main():
    authorization=gate()
    if authorization.get('books') and os.getenv('CORINGA_ORCAMENTO_TOKEN'):
        abrir_livros_comerciais(os.environ['E405_CASE_REQUEST'],authorization['books'],os.environ['CORINGA_ORCAMENTO_TOKEN'])
    spec=select(os.environ['E405_CASE_REQUEST'],mode=authorization['mode'])
    if not os.getenv('CORINGA_ORCAMENTO_TOKEN'):raise ValueError('E405-LIVRO-SEM-TOKEN')
    livre=authorization.get('politica_recursos')=='CONTABILIZACAO_SEM_COTA'
    if livre:
        from src import caixa
        if caixa.faturamento('gemini')!='cota':raise ValueError('E405-PROVEDOR-NAO-GRATUITO')
    if livre:
        # R08: close orphan reservations left by a cancelled earlier run
        # (worst-case accounting, never deleted) so the book is not blocked forever.
        for book in (os.environ['CORINGA_AUTORIZACAO_VISAO'],os.environ['CORINGA_TTS_AUTORIZACAO']):
            r=O.reconciliar_orfas(book,execucao_atual=O.execucao_atual())
            if r.get('reservas_preservadas'):print('E405 reservas preservadas (execucao ativa ou estado nao comprovado):',len(r['reservas_preservadas']),flush=True)
    q=quotas(os.environ['CORINGA_AUTORIZACAO_VISAO'],os.environ['CORINGA_TTS_AUTORIZACAO'],livre=livre)
    if authorization['mode']=='private_validation':
        from scripts.reserva_cofre_e404 import Store
        from src.v4 import reserva_aquisicao as R
        state,_=Store.connect(authorization['books']['acquisition'],os.environ['CORINGA_ORCAMENTO_TOKEN']).read()
        totals=R.totals(state)
        if livre!=(state.get('politica')=='CONTABILIZACAO_SEM_COTA'):raise R.BudgetBlocked('E405-POLITICA-AQUISICAO')
        if totals['blocked'] or (not livre and totals['available_bytes']<=65536):raise R.BudgetBlocked('E405-VALIDACAO-AQUISICAO-SEM-SALDO')
    env={'E405_CASE':spec['case_id'],'E405_CASE_SLUG':case_slug(spec['case_id']),'E405_SPEC':spec['spec'],'E405_TITLE':spec['title'],'CORINGA_VISAO_MAX_TENTATIVAS':str(q['attempt_cap']),'CORINGA_E405_CANONICAL':'1','CORINGA_SEM_COTA_DOCUMENTAL':'1' if livre else '0','CAIXA_TETO_USD':'0'}
    with open(os.environ['GITHUB_ENV'],'a',encoding='utf8') as f:
        for k,v in env.items():f.write(k+'='+v+'\n')
    Path('stage_documental/e254').mkdir(parents=True,exist_ok=True)
    Path('stage_documental/e254/operacao.json').write_text(json.dumps({**spec,**q,'authorization':authorization},ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':main()
