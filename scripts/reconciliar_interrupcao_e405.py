"""Explicit accounting of lost measurement, only for verified terminal old jobs.
No estimates, no deletion, no change to free-provider or publication gates."""
import os,requests
from scripts.portao_validacao_privada_e405 import launch_proof,PILOT_ID
from scripts.reserva_cofre_e404 import Store
from src.v4 import reserva_aquisicao as R

RUN=47411428965
SHA='458da2e38cdef8915bd279a62a58ec1aac30fc1a'
JOBS={'jubartes':145317283908,'hidro_reversivel':145317284036,'estuario':145317284094}
REPO='Heitor2404/coringa-news'
def main():
    if launch_proof(os.environ)!=PILOT_ID:raise ValueError('E405-RECONCILIACAO-ESCOPO')
    sess=requests.Session()
    sess.headers.update({'Authorization':'Bearer '+os.environ['SOURCE_GH_TOKEN'],'Accept':'application/vnd.github+json'})
    def get(path):
        response=sess.get('https://api.github.com/repos/'+REPO+path,timeout=30,allow_redirects=False)
        if response.status_code!=200:raise ValueError('E405-RECONCILIACAO-ACTIONS-'+str(response.status_code))
        return response.json()
    run=get('/actions/runs/'+str(RUN))
    if run.get('id')!=RUN or run.get('head_sha')!=SHA or run.get('run_attempt')!=1 or run.get('status')!='completed' or run.get('conclusion')!='failure' or run.get('name')!='E254 - documentario integral privado':raise ValueError('E405-RECONCILIACAO-RUN')
    proof={}
    for case,jid in JOBS.items():
        job=get('/actions/jobs/'+str(jid))
        if job.get('id')!=jid or job.get('run_id')!=RUN or job.get('status')!='completed' or job.get('conclusion')!='failure' or not job.get('name','').startswith('documentary ('+case+', private_validation,'):raise ValueError('E405-RECONCILIACAO-JOB')
        proof[case]={'run_id':RUN,'run_attempt':1,'job_id':jid,'conclusion':'failure','reason':'TERMINAL_SEM_MEDICAO_RECUPERAVEL'}
    for case,evidence in proof.items():
        slug=case.replace('_','-');scope='e405-validacao-'+slug;attempt=f'e254-{slug}-{RUN}-1'
        store=Store.connect(scope,os.environ['GH_TOKEN'])
        state,version=store.read()
        new=R.encerrar_sem_medicao(state,attempt,evidence)
        if new!=state:R.transact(store.read,store.cas,lambda st:R.encerrar_sem_medicao(st,attempt,evidence))
        checked,_=store.read()
        if checked['attempts'][attempt]!=new['attempts'][attempt] or R.totals(checked)['blocked']:raise ValueError('E405-RECONCILIACAO-VERIFICACAO')
        print('E405 CONTABILIDADE REGULARIZADA',case,'consumo antigo explicitamente desconhecido',flush=True)
if __name__=='__main__':main()
