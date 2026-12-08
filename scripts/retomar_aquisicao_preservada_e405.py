"""Seed the new, separately authorized whale run with verified old packages.
Never copy the old authorization or operation receipt."""
import os, tempfile, shutil
from pathlib import Path
from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,read,C,SOURCE_RUN,SOURCE_SHA,RELEASES
from scripts.portao_validacao_privada_e405 import launch_proof,PILOT_ID,LATEST_ID,SCIENTIFIC_ID,PROMISE_ID,WINDOW_ID
from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes
from src.v4.aquisicao_dirigida_e405 import PersistenciaAquisicao

def source_for_launch(launch):
    if launch==WINDOW_ID:return 47976298466,'254fc86315ed',473184806
    if launch==PROMISE_ID:return 47930527034,'0f61f1e1d3e4',472959262
    if launch==SCIENTIFIC_ID:return 47460819647,'97ad4112d731',469919528
    if launch==LATEST_ID:return 47424519815,'5c79aed3c693',469718786
    if launch==PILOT_ID:return SOURCE_RUN,SOURCE_SHA,RELEASES['jubartes']
    raise ValueError('E405-RETOMADA-ESCOPO')

def seed_scientific(client,dst,root):
    from src.v3 import pacote_biblioteca as PB
    from scripts.validar_arquivo_documental import validar
    rid=472934861
    tag='review-cientifico-reuso-e405-47926819041-1'
    rel=client.get(f'/repos/{C.REPO}/releases/{rid}')
    if rel.get('id')!=rid:raise ValueError('E405-CIENTIFICO-RELEASE')
    transport=TransporteHistorico(client,rel,tag)
    assets={'cm-eae9bbea4656.zip':(847517620,'c64e3debe877d6a1cf4899c313aeac667894a3c27efe185b8754fc2e2d77ed4f'),
            'manifesto-revisoes.jsonl':(847517621,'7bcb7615631b214433d52dda3b98572f653430746537ca5d43a33fedf12b167d')}
    for name,(ident,digest) in assets.items():
        row=transport.assets[name]
        if row['id']!=ident or row['digest']!='sha256:'+digest:raise ValueError('E405-CIENTIFICO-IDENTIDADE')
        transport.baixar(name,root/name)
    mid='cm-eae9bbea4656';z=root/(mid+'.zip')
    if validar([root/'manifesto-revisoes.jsonl',z])!=1:raise ValueError('E405-CIENTIFICO-INDICE')
    target=dst/'pacotes'/mid
    if target.exists():raise ValueError('E405-CIENTIFICO-PACOTE-JA-EXISTE')
    target.parent.mkdir(parents=True,exist_ok=True)
    PB.extrair_checkpoint(z,target,expected_sha256=assets[z.name][1])
    idx=read(target/'index.json')
    if len(idx['arquivos'])!=1 or idx['arquivos'][0]['sha256']!='eae9bbea46565956148ce219ca8e139381471163b553f229cc4a2f4552f5318c':raise ValueError('E405-CIENTIFICO-ORIGINAL')
    print('E405 PACOTE CIENTIFICO INSERIDO SEM APROVACAO SEMANTICA',mid,flush=True)

def main():
    launch=launch_proof(os.environ)
    if launch not in (PILOT_ID,LATEST_ID,SCIENTIFIC_ID,PROMISE_ID,WINDOW_ID) or os.environ.get('E405_CASE')!='jubartes':raise ValueError('E405-RETOMADA-ESCOPO')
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
        if launch in (PROMISE_ID,WINDOW_ID):
            # Restore only the acquisition journal, its packages and auxiliary
            # states, plus the brief for identity checking. Never replay old stages.
            selected={k:v for k,v in obj.mapa.items() if k=='stage_documental/e254/operacao.json' or k.startswith('stage_documental/e254/'+PersistenciaAquisicao.DIR+'/')}
            obj._carregar=lambda: selected
            obj.mapa=selected
        obj.restaurar(root)
        if obj.invalidos:raise ValueError('E405-RETOMADA-MANIFESTO')
        prior=read(old/'operacao.json')
        if any(prior.get(k)!=op.get(k) for k in ('case_id','spec','spec_sha256','publish')):raise ValueError('E405-RETOMADA-BRIEF')
        src=old/PersistenciaAquisicao.DIR;dst=stage/PersistenciaAquisicao.DIR
        journal=read(src/'progresso.json')
        if journal.get('schema')!=PersistenciaAquisicao.SCHEMA or journal.get('publicar') is not False or dst.exists():raise ValueError('E405-RETOMADA-DIARIO')
        shutil.copytree(src,dst)
        if launch in (PROMISE_ID,WINDOW_ID):
            # Preserve the most recent version of this package with its
            # completed reviews; use the verified seed only if absent.
            if not (dst/'pacotes/cm-eae9bbea4656/index.json').is_file():
                seed_scientific(client,dst,root)
            import json
            (stage/'lacunas-recuperacao-e405.json').write_text(json.dumps({'schema':'coringa.e405.recuperacao_lacunas.v1','publicar':False,'credito_cobertura':False,'tempo_faltante_s':29.6 if launch==WINDOW_ID else 33.4,'necessidades_prioritarias':['n4_1'],'itens':[{'acao':'REPLANEJAR_SEM_ORIGINAIS_EM_USO','necessidades':['n4_1']}]},ensure_ascii=False),encoding='utf-8')
        if launch==SCIENTIFIC_ID:
            seed_scientific(client,dst,root)
            import json
            (stage/'lacunas-recuperacao-e405.json').write_text(json.dumps({'schema':'coringa.e405.recuperacao_lacunas.v1','publicar':False,'credito_cobertura':False,'tempo_faltante_s':37.2,'necessidades_prioritarias':['n3_1','n4_1'],'itens':[]},ensure_ascii=False),encoding='utf-8')
        if launch==LATEST_ID:
            # Earlier real diagnostic; these are priorities, never evidence.
            import json
            (stage/'lacunas-recuperacao-e405.json').write_text(json.dumps({'schema':'coringa.e405.recuperacao_lacunas.v1','publicar':False,'credito_cobertura':False,'tempo_faltante_s':44.8,'necessidades_prioritarias':['n3_1','n4_1'],'itens':[]},ensure_ascii=False),encoding='utf-8')
        print('E405 RETOMADA PRESERVADA',len(journal['concluidas']),'revisoes',sum((p/'index.json').is_file() for p in (dst/'pacotes').glob('*')),'pacotes',flush=True)
if __name__=='__main__':main()
