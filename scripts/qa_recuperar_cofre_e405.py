"""Read-only recovery proof for interrupted private validation 47411428965.
No origin media, provider calls, settlement, release creation or production.
"""
import json, time
from pathlib import Path
from scripts import cofre_release_resiliente as C
from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes, TransporteCofre
from src.v4.aquisicao_dirigida_e405 import PersistenciaAquisicao

SOURCE_RUN=47411428965
SOURCE_SHA='458da2e38cde'
RELEASES={'jubartes':469641441,'hidro_reversivel':469641641,'estuario':469641868}

def read(path):
    return json.loads(path.read_text(encoding='utf8'))

def main():
    root=Path('qa_e405_cofre_recuperado').resolve()
    root.mkdir(parents=True,exist_ok=True)
    result={'publish':False,'production_release':False,'source_run':SOURCE_RUN,'cases':[]}
    def save():
        (root/'diagnostico.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    meta=json.loads(C.retry_read(['api','repos/'+C.REPO],C.invoke,time.sleep))
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('COFRE_PRIVADO_NAO_CONFIRMADO')
    for case,rid in RELEASES.items():
        slug=case.replace('_','-')
        tag=f'review-objetos-e405-rota-{case}-{SOURCE_RUN}-{SOURCE_SHA}'
        # Hydro tag uses underscore, as the canonical historical route did.
        row={'case':case,'release_id':rid,'tag':tag,'status':'PENDENTE'}
        result['cases'].append(row);save()
        try:
            limit=json.loads(C.retry_read(['api','rate_limit'],C.invoke,time.sleep))['resources']['core']
            row['rate_remaining_before']=limit['remaining'];row['rate_reset']=limit['reset']
            if limit['remaining']<400:
                row['status']='PARADA_SEGURA_LIMITE_GITHUB';save();break
            rel=json.loads(C.retry_read(['api',f'repos/{C.REPO}/releases/{rid}'],C.invoke,time.sleep))
            if rel.get('id')!=rid or rel.get('draft') is not True or rel.get('tag_name')!=tag:
                raise ValueError('COFRE_RECUPERACAO_ESCOPO')
            t=TransporteCofre(tag)
            t._cache=C.inventory(rel,C.invoke,time.sleep)
            row['assets']=len(t._cache['assets'])
            dest=root/case
            stage=dest/'stage_documental/e254'
            o=ObjetosPersistentes(t,raiz=dest,limites=[stage])
            o.restaurar(dest)
            row['arquivos_verificados']=len(o.mapa)
            row['manifestos_invalidos']=list(dict.fromkeys(o.invalidos))
            op=read(stage/'operacao.json')
            if op.get('case_id')!=case or op.get('publish') is not False:raise ValueError('COFRE_RECUPERACAO_OPERACAO')
            p=stage/PersistenciaAquisicao.DIR
            journal=read(p/'progresso.json') if (p/'progresso.json').is_file() else {}
            if journal and (journal.get('schema')!=PersistenciaAquisicao.SCHEMA or journal.get('publicar') is not False):
                raise ValueError('COFRE_RECUPERACAO_DIARIO')
            reviews=list(journal.get('concluidas',{}).values())
            row['revisoes_concluidas']=len(reviews)
            row['revisoes_aprovadas']=sum(x.get('estado')=='PERTINENTE_PRIVADO' for x in reviews)
            row['pacotes']=sum((d/'index.json').is_file() for d in (p/'pacotes').glob('*'))
            row['recibo_final_presente']=(stage/'reserva-aquisicao.json').is_file()
            row['medicao_final_presente']=(stage/'reserva-aquisicao-medicao.json').is_file()
            row['estado_descoberta_preservado']=(p/'estado-descoberta.json').is_file()
            row['status']='RECUPERADO' if not row['manifestos_invalidos'] else 'RECUPERADO_PARCIAL'
        except Exception as exc:
            row['status']='BLOQUEADO';row['erro']=type(exc).__name__+': '+str(exc)[:200]
        save()
        print(json.dumps(row,ensure_ascii=False),flush=True)
    if len(result['cases'])!=len(RELEASES) or any(x['status']!='RECUPERADO' for x in result['cases']):
        raise SystemExit(1)

if __name__=='__main__':main()
