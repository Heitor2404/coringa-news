"""Recover exact historical metadata and send archived private review only."""
import hashlib,json,os,re,sys,tempfile
from pathlib import Path
from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,C
from scripts.retomar_lancamento_e406 import localizar_por_tag
from scripts.qa_replay_artistico_e406 import BASELINE_PROPS_SHA,BASELINE_RUN,SOURCE_RUN,SOURCE_COMMIT
SHORT_TAG='review-e407-art-short-jubartes-48392023333-1'
CANDIDATE_SHA='7c0853a37f64a63b73e5a54f1f491d6c33842fd42ccf3787d657398a94eb6d8d'
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(Path(p).read_text())
def open_tag(client,tag):
    return TransporteHistorico(client,localizar_por_tag(client,tag,paginas=10),tag)
def diagnose(client,root):
    from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes
    from scripts.qa_sequencia_artistica_e407 import restore_object
    from src.v4.formatos.ponte_cobertura_filme import enquadramento_da_janela_revisada
    base=open_tag(client,f'review-e406-integral-jubartes-{BASELINE_RUN}-1')
    props=root/'props.json';base.baixar('props.json',props)
    if sha(props)!=BASELINE_PROPS_SHA:raise ValueError('E407-PROPS-SHA')
    p=read(props)
    if p.get('private_review_only') is not True:raise ValueError('E407-PROPS-ESCOPO')
    shots=[s for s in p['shots'] if s['id'] in ('n8_2','n5_1') and s['type']=='video']
    if len(shots)!=2:raise ValueError('E407-PLANOS')
    tag=f'review-objetos-e405-rota-jubartes-{SOURCE_RUN}-{SOURCE_COMMIT}'
    t=open_tag(client,tag)
    o=ObjetosPersistentes(t,raiz=root,limites=[root/'stage_documental/e254'])
    if o.invalidos:raise ValueError('E407-MANIFESTO')
    entries=[v for k,v in o.mapa.items() if Path(k).name=='revisao.json' and k.startswith('stage_documental/e254/')]
    if len(entries)!=1:raise ValueError('E407-RELATORIO-EXATO')
    path=root/'revisao.json';restore_object(t,entries[0],path)
    report=read(path)
    if report.get('publish') is not False:raise ValueError('E407-RELATORIO-ESCOPO')
    rows=[]
    for shot in shots:
        digest=Path(shot['asset']).stem;start=shot.get('source_in_seconds');span=shot['end']-shot['start'];matches=[]
        for row in report.get('cobertura',[]):
            if row.get('necessidade_id')!=shot['id']:continue
            candidates=[row.get('selecionado')]
            candidates.extend(c for rd in row.get('rodadas',[]) for c in (rd.get('pesquisa') or {}).get('candidatos',[]))
            for c in candidates:
                if not isinstance(c,dict) or (c.get('aquisicao') or {}).get('sha256')!=digest:continue
                w=c.get('selecao_janela') or {};d=c.get('decisao') or {}
                if w.get('source_in_seconds')!=start:continue
                f=enquadramento_da_janela_revisada(w,d.get('revisao_id'),c['aquisicao'],start,span) if d.get('estado')=='PERTINENTE_PRIVADO' else None
                item={'review_bound':bool(w.get('revisao_id') and w.get('revisao_id')==d.get('revisao_id')),'duration':w.get('duracao_s'),'review_status':d.get('estado'),'framing_mode':(w.get('video_framing') or {}).get('modo'),'valid_geometry':bool(f),'points':len((f or {}).get('pontos',[]))}
                if item not in matches:matches.append(item)
        rows.append({'id':shot['id'],'duration':span,'source_start':start,'matches':matches})
    print('E407 FRAMING RECEIPTS '+json.dumps(rows),flush=True)

def deliver(client,root):
    from src.v3 import previa_telegram as T
    from src.v4 import entrega_estado_e405 as E
    t=open_tag(client,SHORT_TAG)
    report=root/'comparison.json';t.baixar('comparison.json',report);r=read(report)
    if (r.get('publish') is not False or r.get('production_approval') is not False or r.get('human_approval')!='PENDING'
        or r.get('baseline_run')!=BASELINE_RUN or r.get('range')!=[915,1427] or r.get('candidate',{}).get('sha256')!=CANDIDATE_SHA):
        raise ValueError('E407-COMPARACAO-ESCOPO')
    chat,_=T.chat_autorizado()
    for name,label in [('baseline.mp4','ANTES - versão reprovada'),('candidate.mp4','DEPOIS - melhoria estética não comprovada'),('baseline.jpg','ANTES - folha de contato'),('candidate.jpg','DEPOIS - folha de contato')]:
        p=root/name;asset=t.assets[name];digest=asset.get('digest','').removeprefix('sha256:')
        if not re.fullmatch('[a-f0-9]{64}',digest) or not 0<asset['size']<=49*1024*1024:raise ValueError('E407-ARQUIVO-ESCOPO')
        if name.endswith('.mp4') and r[name.split('.')[0]]['sha256']!=digest:raise ValueError('E407-FILME-SHA')
        key=E.chave(digest,E.destino_sha(chat));ledger=E.Livro(E.armazem(root,key),key,digest,E.destino_sha(chat))
        lv=ledger.registrar_intencao()
        if lv['estado'] in E.FINAIS_ENTREGUES:
            prior=lv.get('recibo') or {}
            if prior.get('video_sha256')!=digest or not prior.get('message_id'):raise ValueError('E407-RECIBO')
            print('E407 DELIVERY '+json.dumps({'file':name,'message_id':prior['message_id'],'reused_receipt':True}),flush=True)
            continue
        t.baixar(name,p)
        if sha(p)!=digest:raise ValueError('E407-ENVIO-SHA')
        pre={'video_sha256':digest,'sent_sha256':digest,'publicado':False,'file':name,'review_run':48392023333}
        tid=ledger.iniciar_envio(pre)
        try:
            video=name.endswith('.mp4')
            args={'chat_id':chat,'caption':'CORINGA EXPLICA · REVISÃO PRIVADA E407 · Jubartes, 17,1 s\n'+label+'\nComparativo histórico; NÃO POSTÁVEL. Run 48392023333.'}
            if video:args['supports_streaming']='true'
            result=T._api('sendVideo' if video else 'sendDocument',args,('video' if video else 'document',p),retry_ambiguous=False)
            if not isinstance(result,dict) or not result.get('message_id') or not result.get('video' if video else 'document'):raise ValueError('E407-SEM-RECIBO')
        except Exception:
            ledger.ambigua(tid,'TRANSPORTE_SEM_CONFIRMACAO')
            raise RuntimeError('E407-TELEGRAM-AMBIGUO; reconciliar antes de repetir') from None
        receipt={**pre,'enviado':True,'message_id':result['message_id']}
        ledger.confirmar(tid,result['message_id'],receipt)
        print('E407 DELIVERY '+json.dumps({'file':name,'message_id':result['message_id'],'reused_receipt':False}),flush=True)

def main():
    if sys.argv[1:] not in (['diagnose'],['deliver']) or os.environ.get('GITHUB_REF')!='refs/heads/chatgpt-direcao-artistica-20261209':raise ValueError('E407-ESCOPO')
    with tempfile.TemporaryDirectory() as tmp:
        client=LeituraExata();meta=client.get('/repos/'+C.REPO)
        if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('E407-COFRE')
        (diagnose if sys.argv[1]=='diagnose' else deliver)(client,Path(tmp))
if __name__=='__main__':main()
