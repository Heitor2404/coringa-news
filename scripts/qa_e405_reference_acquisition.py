"""Focused private technical proof of current reference acquisition, without IA or TTS."""
import hashlib,json,os,sys
from pathlib import Path
from PIL import Image,ImageDraw
from scripts import portao_validacao_privada_e405 as G,qa_pesquisa_documental_e246 as Q,qa_documentario_geografia_e219 as E
from scripts.reserva_cofre_e404 import Store,run_reserved
from scripts.relatorio_documental_e405 import write_standard
from src.v4 import acervo_v4 as A,reserva_aquisicao as R
from src.v4.aquisicao_documental import Transporte
from src.v4.formatos import diretor_visual_e202 as D,reuso_documental as RE,ponte_cobertura_filme as PF,filme_editorial as FE
from src.v3.biblioteca import restaurar_catalogo
from src.v3 import pacote_biblioteca as PB,previa_telegram as TG

def main():
    caseid=sys.argv[1];root=Path(sys.argv[2]);root.mkdir(parents=True,exist_ok=True)
    if os.getenv('GITHUB_REF')!='refs/heads/'+G.BRANCH:raise ValueError('E405-FOCAL-BRANCH')
    hold=json.loads((G.ROOT/'docs/arquitetura/PORTAO_CONSOLIDACAO_E405.json').read_text())
    private=hold['private_validation'];books=private['cases'][caseid]
    if not (hold['production_hold'] is True and hold['publication_allowed'] is False and hold['global_certification'] is False and private['authorized'] is True and private['paid_api_allowed'] is False and private['spec']==G.SPEC and private['politica_recursos']=='CONTABILIZACAO_SEM_COTA' and caseid in G.CASES):
        raise ValueError('E405-FOCAL-SCOPE')
    spec=json.loads((G.ROOT/G.SPEC).read_text());case=next(c for c in spec['cases'] if c['id']==caseid)
    if spec['publish'] is not False:raise ValueError('E405-FOCAL-PRIVATE')
    tri=D.triagem_documental(case['necessidades'],case['fatos'],progressivo=True)
    needs=[n for n in tri if n.get('referencias_commons') or n.get('referencias_video_commons')]
    selected=sys.argv[3:]
    if selected:
        if len(set(selected))!=len(selected) or set(selected)-{n['id'] for n in needs}:raise ValueError('E405-FOCAL-NEED-ID')
        needs=[n for n in needs if n['id'] in selected]
    if not needs:raise ValueError('E405-FOCAL-EMPTY')
    for n in needs:n.update(exigir_evidencia_direta=True,exigir_legibilidade=True,preferir_imersao_vertical=True)
    store=Store.connect(books['acquisition'],os.environ['GH_TOKEN'])
    state,_=store.read()
    if state.get('politica')!='CONTABILIZACAO_SEM_COTA' or R.totals(state)['blocked']:raise ValueError('E405-FOCAL-BOOK')
    attempt='e405-refs-'+caseid.replace('_','-')+'-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
    lib,_=restaurar_catalogo(db=root/'biblioteca.sqlite3',armazem=root/'biblioteca')
    rows=[];saved=set();cached={};boards=[]
    def work(t):
        for n in needs:
            entry={'id':n['id'],'mostrar':n['mostrar'],'candidates':[]};rows.append(entry)
            try:
                candidates=A.referencias_video_commons(n)+A.referencias_commons_documentadas(n)
            except Exception as exc:
                entry['metadata_error']=type(exc).__name__+':'+str(exc)[:180];continue
            for c in candidates:
                record={'title':c['titulo'],'page':c['pagina'],'type':c['tipo'],'status':'PENDING'};entry['candidates'].append(record)
                try:
                    key=(c['fonte'],c['source_id'])
                    if key in cached:meta,visual,p=cached[key]
                    else:
                        meta,visual,p=Q.sample(c,root/'originais',t,progressivo=True,min_video_px=FE.MIN_VIDEO_COMPOSITION_PX,necessidade=n)
                        cached[key]=(meta,visual,p)
                    if PF.licenca_documental(c,meta) is None:raise ValueError('PROCEDENCIA_PENDENTE')
                    h=meta['sha256']
                    item=lib.ingerir(p,{'titulo':c['titulo'],'desc':c.get('descricao',''),'url':meta['url_adquirida'],'pagina':c['pagina'],'fonte':c['fonte'],'wh':[meta['width'],meta['height']],'licenca_prova':'Revisao privada; direitos pendentes'})
                    saved.add(item['id'])
                    lib.gravar_analise(h,'documental:recibo:'+hashlib.sha256(c['pagina'].encode()).hexdigest(),{'publicar':False,'direitos_aprovados':False,'aquisicao':meta,'fonte':c['fonte'],'pagina':c['pagina'],'licenca_declarada':c['licenca'],'credito_declarado':c['credito'],'recibos':{}},origem='E405 focal')
                    scope=RE.escopo(n);digest=hashlib.sha256(json.dumps(scope,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
                    lib.gravar_analise(h,'documental:'+digest,{'publicar':False,'direitos_aprovados':False,'escopo_pesquisa':scope,'pista_aquisicao_pendente':{'sha256':h,'pagina':c['pagina'],'tipo':c['tipo'],'estado':'BYTES_VERIFIED_SEMANTICS_PENDING','publicar':False}},origem='E405 focal')
                    frames=[visual] if c['tipo']=='foto' else [E.frame(p,meta['duration_s']*f,width=640) for f in (.1,.35,.6,.85)]
                    board=Image.new('RGB',(1080,460*len(frames)+40),'black');draw=ImageDraw.Draw(board)
                    draw.text((10,10),n['id']+' | '+item['id']+' | SEMANTICS PENDING',fill='white')
                    for k,im in enumerate(frames):
                        im=im.copy();im.thumbnail((1050,430));board.paste(im,((1080-im.width)//2,40+460*k))
                    dest=root/(n['id']+'-'+item['id']+'.jpg');board.save(dest,quality=88);boards.append(dest)
                    record.update(status='BYTES_VERIFIED_SEMANTICS_PENDING',meta=meta,board=dest.name,id=item['id'])
                except Exception as exc:record.update(status='ACQUISITION_FAILED',reason=type(exc).__name__+':'+str(exc)[:250])
        return t.resumo()
    try:
        consumption=run_reserved(store,attempt,None,work,transport_factory=lambda max_bytes:Transporte(max_http=float('inf'),max_bytes=max_bytes,max_wait=30,max_elapsed=900))
    finally:
        import shutil
        lib.exportar_manifesto(root/'manifesto-revisoes.jsonl')
        for mid in sorted(saved):
            if lib.obter(mid)['tamanho']>PB.MAX_TOTAL:continue
            d=root/'checkpoints'/mid;PB.exportar(lib,[mid],d,incluir_analises_privadas=True);shutil.make_archive(str(d),'zip',root_dir=d)
        lib.fechar()
    chat,_=TG.chat_autorizado()
    receipts=[]
    for board in boards:
        reply=TG._api('sendPhoto',{'chat_id':chat,'caption':'E405 | '+caseid+' | '+board.stem+' | prova de aquisição, revisão editorial pendente'},('photo',board))
        if not isinstance(reply,dict) or not reply.get('message_id'):raise RuntimeError('E405-FOCAL-TELEGRAM')
        receipts.append({'board':board.name,'message_id':reply['message_id']})
    report={'case':caseid,'publish':False,'editorial_approval':False,'new_vision':0,'new_tts':0,'rows':rows,'consumption':consumption,'telegram':receipts}
    write_standard(root/'report.json',report)
    print('E405 FOCAL',caseid,'needs',len(needs),'verified',len(boards),'receipts',len(receipts),flush=True)
    if not boards:raise ValueError('E405-FOCAL-NO-VERIFIED-MEDIA')
if __name__=='__main__':main()
