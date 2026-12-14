"""Send only a verified short diagnostic candidate to the owner's private bot.
Separate from integral delivery: never bypass the full-documentary gate.
No rendering, publication or duplicate sends after ambiguous transport.
"""
import json,os,re,sys
from pathlib import Path
from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,C
from scripts.retomar_lancamento_e406 import localizar_por_tag
from scripts.documentario_telegram import verificar_video,sha
from src.v3 import previa_telegram as T
from src.v4 import entrega_estado_e405 as EE

REF='refs/heads/chatgpt-e409-direcao-artistica-20261214'
ROOT=Path('stage_documental/e409-telegram')
def main():
    if os.environ.get('GITHUB_REF')!=REF or len(sys.argv)!=2:raise ValueError('E409-DELIVERY-SCOPE')
    tag=sys.argv[1]
    if not re.fullmatch(r'review-e409-art-preview-[0-9]+-[0-9]+',tag):raise ValueError('E409-DELIVERY-TAG')
    if not os.environ.get('CORINGA_ORCAMENTO_TOKEN'):raise ValueError('E409-DELIVERY-LEDGER')
    client=LeituraExata()
    meta=client.get('/repos/'+C.REPO)
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('COFRE_PRIVADO_NAO_CONFIRMADO')
    rel=localizar_por_tag(client,tag,paginas=10)
    t=TransporteHistorico(client,rel,tag)
    ROOT.mkdir(parents=True,exist_ok=True)
    summary=json.loads(t.baixar('preview-summary.json',ROOT/'preview-summary.json').read_text())
    if (summary.get('schema')!='coringa.e409.art_preview.receipt.v1' or summary.get('publish') is not False
        or summary.get('authorizes_production') is not False or summary.get('status')!='RENDERED_DIAGNOSTIC_ONLY'
        or summary.get('scope')!='QUARANTINED_OLD_CUT_DIAGNOSTIC' or summary.get('source_run')!=48637421190
        or summary.get('style')!='E409_CINEMA_PRIVATE' or summary.get('word_sync')!='BOUND_TO_PRESERVED_VOICE'
        or summary.get('editorial_approval') is not False or summary.get('audio_stream') is not True
        or not 15<=summary.get('duration_s',0)<=20):raise ValueError('E409-DELIVERY-RECEIPT')
    video=t.baixar('candidate.mp4',ROOT/'candidate.mp4')
    digest=sha(video)
    if summary.get('video_sha256')!=digest or video.stat().st_size>T.LIMITE_MB*1048576:raise ValueError('E409-DELIVERY-HASH-SIZE')
    verificar_video(video,summary['duration_s'])
    try:chat,_=T.chat_autorizado()
    except Exception:raise RuntimeError('E409-TELEGRAM-DESTINO-NAO-CONFIRMADO') from None
    dest=EE.destino_sha(chat);key=EE.chave(digest,dest)
    livro=EE.Livro(EE.armazem(ROOT,key),key,digest,dest)
    lv=livro.registrar_intencao()
    if lv['estado'] in EE.FINAIS_ENTREGUES:
        print('E409 TELEGRAM CONFIRMADO ANTERIORMENTE',flush=True);return
    pre={'publicado':False,'publish':False,'video_sha256':digest,'sent_sha256':digest,
         'duration_s':summary['duration_s'],'scope':'DIAGNOSTIC_ONLY','source_tag':tag}
    tid=livro.iniciar_envio(pre)
    try:
        result=T._api('sendVideo',{'chat_id':chat,'supports_streaming':'true','caption':
            'CORINGA EXPLICA · PRÉVIA ARTÍSTICA PRIVADA\\nTibete · novo estilo cinematográfico\\n'
            f"{summary['duration_s']:.1f}s · voz preservada\\n"
            'DIAGNÓSTICO · NÃO APROVADO PARA PUBLICAÇÃO'},('video',video),retry_ambiguous=False)
        if not isinstance(result,dict) or not result.get('message_id') or not result.get('video') or result.get('animation'):
            raise ValueError('E409-TELEGRAM-RECIBO')
    except Exception as exc:
        try:livro.ambigua(tid,type(exc).__name__)
        except Exception:pass
        raise RuntimeError('E409-TELEGRAM-SEM-CONFIRMACAO') from None
    receipt={**pre,'enviado':True,'message_id':result['message_id']}
    livro.confirmar(tid,result['message_id'],receipt)
    print('E409 TELEGRAM CONFIRMADO',flush=True)
if __name__=='__main__':main()
