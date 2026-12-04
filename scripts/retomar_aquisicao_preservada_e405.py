"""Seed the new, separately authorized whale run with verified old packages.
Never copy the old authorization or operation receipt."""
import os, tempfile, shutil
from pathlib import Path
from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,read,C,SOURCE_RUN,SOURCE_SHA,RELEASES
from scripts.portao_validacao_privada_e405 import launch_proof,PILOT_ID
from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes
from src.v4.aquisicao_dirigida_e405 import PersistenciaAquisicao

def main():
    if launch_proof(os.environ)!=PILOT_ID or os.environ.get('E405_CASE')!='jubartes':raise ValueError('E405-RETOMADA-ESCOPO')
    stage=Path('stage_documental/e254').resolve();op=read(stage/'operacao.json')
    if op.get('case_id')!='jubartes' or op.get('publish') is not False:raise ValueError('E405-RETOMADA-OPERACAO')
    client=LeituraExata()
    meta=client.get('/repos/'+C.REPO)
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('COFRE_PRIVADO_NAO_CONFIRMADO')
    rid=RELEASES['jubartes'];tag=f'review-objetos-e405-rota-jubartes-{SOURCE_RUN}-{SOURCE_SHA}'
    rel=client.get(f'/repos/{C.REPO}/releases/{rid}')
    if rel.get('id')!=rid:raise ValueError('E405-RETOMADA-RELEASE')
    transport=TransporteHistorico(client,rel,tag)
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);old=root/'stage_documental/e254'
        obj=ObjetosPersistentes(transport,raiz=root,limites=[old])
        obj.restaurar(root)
        if obj.invalidos:raise ValueError('E405-RETOMADA-MANIFESTO')
        prior=read(old/'operacao.json')
        if any(prior.get(k)!=op.get(k) for k in ('case_id','spec','spec_sha256','publish')):raise ValueError('E405-RETOMADA-BRIEF')
        src=old/PersistenciaAquisicao.DIR;dst=stage/PersistenciaAquisicao.DIR
        journal=read(src/'progresso.json')
        if journal.get('schema')!=PersistenciaAquisicao.SCHEMA or journal.get('publicar') is not False or dst.exists():raise ValueError('E405-RETOMADA-DIARIO')
        shutil.copytree(src,dst)
        print('E405 RETOMADA PRESERVADA',len(journal['concluidas']),'revisoes',sum((p/'index.json').is_file() for p in (dst/'pacotes').glob('*')),'pacotes',flush=True)
if __name__=='__main__':main()
