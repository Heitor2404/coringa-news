"""E416: real-source full-duration silent visual proof from the exact private hydro plan.
No new narration, source acquisition, AI review, publication or GPU. Not an episode.
"""
import json,subprocess,sys,time,os,hashlib
from pathlib import Path
from fractions import Fraction
from scripts import e412_full_documentary as E
from scripts.e414_delta_transport import PLAN_SHA,TEXT_SHA,PLAN_TAG
from scripts.e411_private_reel import video_stream

def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(Path(p).read_text())
def write(p,d):Path(p).write_text(json.dumps(d,ensure_ascii=False,indent=2))
def verify_video(path,seconds):
    v,q=video_stream(path,count=True)
    if ((v['width'],v['height'],Fraction(v['avg_frame_rate']),int(v['nb_read_frames']))!=(1080,1920,Fraction(30),round(seconds*30))
        or any(s['codec_type']=='audio' for s in q['streams']) or abs(float(q['format']['duration'])-seconds)>.1):
        raise ValueError('E416_VIDEO_CONTRACT')

def run(root):
    from scripts import qa_documentario_integral_e254 as Q
    from src.v4.formatos import ponte_cobertura_filme as P,filme_editorial as F
    from scripts import e414_inspetor_tela as I,qa_deterministico_e405 as D
    from scripts.e411_silent_reflow import sample_reel
    from PIL import Image,ImageDraw
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    status={'publish':False,'voice':False,'coverage_credit':False,'cost_usd':0,'human_approval':'PENDING','semantic_review':'PENDING','status':'RESTORING'}
    def save(**kw):
        status.update(kw);write(root/'status.json',status)
        print('E416_REAL_VISUAL',json.dumps(status,ensure_ascii=False),flush=True)
    save()
    ctx=E.prepare(return_context=True)
    if not ctx:
        save(status='BLOCKED_CANONICAL_PREFLIGHT',reason=read(E.REPORT).get('reason'));return
    req=read(E.PLAN)
    if req.get('plan_sha256')!=PLAN_SHA or req.get('text_sha256')!=TEXT_SHA:
        save(status='BLOCKED_EXACT_PLAN_DIVERGENCE',plan_sha256=req.get('plan_sha256'),text_sha256=req.get('text_sha256'));return
    case,chosen=ctx['case'],ctx['chosen']
    ends=Q.prever_tempos(case,chosen,minimo_s=60)
    plan=P.plano(case,chosen,ends)
    if plan.get('publicar') is not False or plan['duracao']<60:raise ValueError('E416_PLAN_SCOPE')
    write(root/'plano.json',plan)
    def no_download(*a,**k):raise ValueError('E416_NEW_ACQUISITION_FORBIDDEN')
    F.preparar(plan,root,Q.PUBLIC,downloader=no_download)
    props=read(root/'props.json')
    if any(props.get(k) is not True for k in ('preview','private_review_only','documentary_media_preview')) or props.get('scene_narration_asset'):raise ValueError('E416_PROPS_SCOPE')
    props['documentary_hide_closed_captions']=True
    write(root/'props.json',props)
    save(status='RENDERING_SILENT_VISUAL_ONLY',plan_sha256=PLAN_SHA,text_sha256=TEXT_SHA,shots=len(props['shots']),duration_s=props['duracao'],capacity_s=ctx['gate']['capacidade_s'])
    video=root/'filme.mp4'
    subprocess.run(['npx','--no-install','remotion','render','remotion/src/index.ts','FilmeEditorial',str(video.resolve()),'--props='+str((root/'props.json').resolve()),'--codec=h264','--crf=21','--concurrency=2','--public-dir=remotion/public','--log=error'],cwd='motor4',check=True,timeout=2700)
    verify_video(video,props['duracao'])
    bind={'video_sha256':sha(video),'props_sha256':sha(root/'props.json')}
    screen=I.inspecionar(props,video);screen.update(bind);write(root/'qa-tela-e414.json',screen)
    det=D.analisar(D.decodificar(video),props);det.update(bind);write(root/'qa-deterministico.json',det)
    samples=[min(round(props['duracao']*30)-1,round((s['start']+s['end'])*15)) for s in props['shots']]
    ims=sample_reel(video,samples,root/'frames')
    sheet=Image.new('RGB',(270*5,510*((len(samples)+4)//5)),(18,18,22));d=ImageDraw.Draw(sheet)
    for i,(s,k) in enumerate(zip(props['shots'],samples)):
        x=i%5*270;y=i//5*510;d.text((x+5,y+5),s['id'],fill='white');sheet.paste(ims[k],(x,y+25))
    sheet.save(root/'contact.jpg',quality=90)
    passed=screen['aprovada'] and det['status']=='PASS'
    save(**bind,status='SILENT_PRIVATE_REVIEW_READY' if passed else 'SILENT_VISUAL_DIAGNOSTIC_REJECTED',
         width=1080,height=1920,fps=30,screen_status='PASS' if screen['aprovada'] else 'FAIL',
         screen_sha256=sha(root/'qa-tela-e414.json'),deterministic_status=det['status'],deterministic_sha256=sha(root/'qa-deterministico.json'),
         screen_errors=[{'id':r['id'],'errors':r['erros']} for r in screen['cenas'] if r['erros']],
         deterministic_errors=det['errors'],vazio_medido=screen['vazio_medido'],wall_s=round(time.monotonic()-start,2))

def delivery_gate(root):
    from src.v4.formatos.politica_animacao import validar_entrega_privada
    root=Path(root);q=read(root/'status.json');p=read(root/'props.json')
    if (q.get('status')!='SILENT_PRIVATE_REVIEW_READY' or q.get('publish') is not False or q.get('voice') is not False
        or q.get('human_approval')!='PENDING' or q.get('semantic_review')!='PENDING' or q.get('coverage_credit') is not False
        or q.get('plan_sha256')!=PLAN_SHA or q.get('text_sha256')!=TEXT_SHA or q.get('duration_s',0)<60
        or p.get('private_review_only') is not True or p.get('preview') is not True):raise ValueError('E416_DELIVERY_SCOPE')
    validar_entrega_privada(root/'props.json',root/'filme.mp4',q)
    for filename,field,check in [('qa-tela-e414.json','screen_sha256',lambda r:r.get('aprovada') is True and r.get('publicar') is False),('qa-deterministico.json','deterministic_sha256',lambda r:r.get('status')=='PASS' and r.get('publish') is False)]:
        path=root/filename;r=read(path)
        if sha(path)!=q.get(field) or not check(r) or any(r.get(k)!=q.get(k) for k in ('video_sha256','props_sha256')):raise ValueError('E416_DELIVERY_QA_BINDING')
    verify_video(root/'filme.mp4',q['duration_s'])
    return q

def deliver(root):
    from src.v3 import previa_telegram as T
    from src.v4 import entrega_estado_e405 as EE
    root=Path(root)
    q=delivery_gate(root)
    chat,_=T.chat_autorizado()
    h=q['video_sha256'];dest=EE.destino_sha(chat);key=EE.chave(h,dest)
    book=EE.Livro(EE.armazem(root,key),key,h,dest)
    lv=book.registrar_intencao()
    if lv['estado'] in EE.FINAIS_ENTREGUES:
        receipt=lv['recibo']
        if receipt.get('video_sha256')!=h or not receipt.get('message_id'):raise ValueError('E416_DELIVERY_RECEIPT')
        write(root/'delivery.json',receipt);return
    tid=None
    try:
        sent=T._caber(root/'filme.mp4');verify_video(sent,q['duration_s'])
        pre={'publish':False,'publicado':False,'voice':False,'video_sha256':h,'props_sha256':q['props_sha256'],'sent_sha256':sha(sent),'status':'PRIVATE_SILENT_VISUAL_REVIEW','duration_s':q['duration_s']}
        tid=book.iniciar_envio(pre)
        result=T._api('sendVideo',{'chat_id':chat,'caption':f"CORINGA EXPLICA · PRÉVIA PRIVADA E416\nHidrelétrica reversível · {q['duration_s']:.1f} s\nSEM NARRAÇÃO · avaliação visual, não documentário final\nRevisão semântica e humana pendentes · NÃO PUBLICADO",'supports_streaming':'true'},('video',sent),retry_ambiguous=False)
        if not isinstance(result,dict) or not result.get('message_id') or not result.get('video') or result.get('animation'):raise RuntimeError('NO_RECEIPT')
        receipt={**pre,'enviado':True,'message_id':result['message_id']}
        book.confirmar(tid,receipt['message_id'],receipt);write(root/'delivery.json',receipt)
        print('E416_TELEGRAM_CONFIRMED',receipt['message_id'],flush=True)
    except Exception as exc:
        if tid:book.ambigua(tid,type(exc).__name__)
        else:book.falha_antes_do_envio(type(exc).__name__)
        raise RuntimeError('E416_PRIVATE_DELIVERY_NOT_CONFIRMED') from None

if __name__=='__main__':
    (deliver if sys.argv[1]=='deliver' else run)(sys.argv[2])
