"""Seed the new, separately authorized whale run with verified old packages.
Never copy the old authorization or operation receipt."""
import os, tempfile, shutil
from pathlib import Path
from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,read,C,SOURCE_RUN,SOURCE_SHA,RELEASES
from scripts.portao_validacao_privada_e405 import launch_proof,PILOT_ID,LATEST_ID
from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes
from src.v4.aquisicao_dirigida_e405 import PersistenciaAquisicao

def source_for_launch(launch):
    if launch==LATEST_ID:return 47424519815,'5c79aed3c693',469718786
    if launch==PILOT_ID:return SOURCE_RUN,SOURCE_SHA,RELEASES['jubartes']
    raise ValueError('E405-RETOMADA-ESCOPO')

def main():
    launch=launch_proof(os.environ)
    if launch not in (PILOT_ID,LATEST_ID) or os.environ.get('E405_CASE')!='jubartes':raise ValueError('E405-RETOMADA-ESCOPO')
    stage=Path('stage_documental/e254').resolve();op=read(stage/'operacao.json')
    if op.get('case_id')!='jubartes' or op.get('publish') is not False:raise ValueError('E405-RETOMADA-OPERACAO')
    client=LeituraExata()
    meta=client.get('/repos/'+C.REPO)
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('COFRE_PRIVADO_NAO_CONFIRMADO')
    source_run,source_sha,rid=source_for_launch(launch)
    tag=f'review-objetos-e405-rota-jubartes-{source_run}-{source_sha}'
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
        if launch==LATEST_ID:
            # Earlier real diagnostic; these are priorities, never evidence.
            import json
            (stage/'lacunas-recuperacao-e405.json').write_text(json.dumps({'schema':'coringa.e405.recuperacao_lacunas.v1','publicar':False,'credito_cobertura':False,'tempo_faltante_s':44.8,'necessidades_prioritarias':['n3_1','n4_1'],'itens':[]},ensure_ascii=False),encoding='utf-8')
        print('E405 RETOMADA PRESERVADA',len(journal['concluidas']),'revisoes',sum((p/'index.json').is_file() for p in (dst/'pacotes').glob('*')),'pacotes',flush=True)
if __name__=='__main__':main()
