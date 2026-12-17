"""Private review delivery of a narrated FilmeEditorial, using the existing bot.
No publication; no alternative destination; no secret or Telegram response logged.
"""
from __future__ import annotations
import argparse,json,math,subprocess,hashlib
from pathlib import Path
from src.v3 import previa_telegram as T
from src.v4.formatos import politica_animacao as P

def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def validar(pasta,*,canonical=False):
    pasta=Path(pasta)
    video=pasta/'filme.mp4';props=pasta/'props.json'
    from scripts.quarentena_filme_e405 import bloqueia
    if video.is_file() and bloqueia(pasta,sha(video)):raise ValueError('E405-ENTREGA-QUARENTENA')
    qa=json.loads((pasta/'qa.json').read_text(encoding='utf8'))
    p=json.loads(props.read_text(encoding='utf8'))
    if (qa.get('publish') is not False or qa.get('visual_approval')!='PENDING'
        or qa.get('voice_approval')!='PENDING' or p.get('private_review_only') is not True
        or p.get('preview') is not True):
        raise ValueError('E223-ESCOPO-PRIVADO')
    P.validar_entrega_privada(props,video,qa)
    if qa.get('adherence_status')=='FAIL' or qa.get('audio_status')=='FAIL':raise ValueError('E405-ENTREGA-REPROVADA')
    if canonical and (not p.get('documentary_contract_version') or not qa.get('adherence_sha256') or qa.get('audio_status')!='MEASURED_PASS'):
        raise ValueError('E405-ENTREGA-CANONICA-SEM-PROVA')
    if p.get('documentary_contract_version') or qa.get('adherence_sha256'):
        from src.v4.formatos.aderencia_motor_e405 import VERSION
        report=pasta/'aderencia-cenas.json'
        if p.get('documentary_contract_version')!=VERSION or not report.is_file() or qa.get('adherence_sha256')!=sha(report):
            raise ValueError('E405-ENTREGA-ADERENCIA-HASH')
        a=json.loads(report.read_text(encoding='utf8'))
        if a.get('schema')!=VERSION or a.get('publish') is not False or a.get('status') not in ('FAIL','PENDING','MEASURED_PASS') or qa.get('adherence_status')!=a['status']:
            raise ValueError('E405-ENTREGA-ADERENCIA-STATUS')
        direction=a.get('direction') or {}
        if direction.get('schema')!='coringa.direction.integral.v1' or direction.get('full_documentary') is not True or direction.get('status')!='PENDING' or not direction.get('dynamic_candidates'):
            raise ValueError('E405-ENTREGA-DIRECAO-INTEGRAL')
        # A PENDING semantic review is acceptable for an owner preview only
        # after every scene has passed the measured Taiwan identity contract.
        scenes=a.get('scenes') or []
        ids=[s.get('id') for s in p.get('shots',[])]
        if not ids or len(ids)!=len(set(ids)) or len(scenes)!=len(ids) or {s.get('id') for s in scenes}!=set(ids):raise ValueError('E405-ENTREGA-TAIWAN-IDS')
        if a.get('errors') or any(s.get('kind')!=next(x['type'] for x in p['shots'] if x['id']==s['id']) or (s.get('rules') or {}).get('TAIWAN',{}).get('status')!='PASS' or any(r.get('status')=='FAIL' for r in (s.get('rules') or {}).values()) for s in scenes):
            raise ValueError('E405-ENTREGA-TAIWAN-REPROVADA')
    if qa.get('audio_status') is not None:
        a=pasta/'audio-final.json'
        if not a.is_file() or qa.get('audio_report_sha256')!=sha(a):raise ValueError('E405-AUDIO-HASH')
        audio=json.loads(a.read_text())
        if audio.get('video_sha256')!=sha(video) or audio.get('publish') is not False or qa['audio_status']!=('MEASURED_PASS' if audio.get('ok') is True else 'FAIL'):raise ValueError('E405-AUDIO-VINCULO')
    if qa.get('deterministic_status') is not None:
        det=pasta/'qa-deterministico.json'
        if qa['deterministic_status']!='PASS' or not det.is_file() or qa.get('deterministic_sha256')!=sha(det):raise ValueError('E405-DETERMINISTICO-REPROVADO')
        d=json.loads(det.read_text())
        if d.get('video_sha256')!=sha(video) or d.get('status')!='PASS' or d.get('publish') is not False:raise ValueError('E405-DETERMINISTICO-VINCULO')
    if canonical:
        from scripts.e415_delivery import gate
        decision=gate(pasta)
        if decision!='READY_PRIVATE_CANONICAL':raise ValueError('E428-'+decision)
        from scripts.qa_pixels_finais_e405 import validate as validate_pixels
        review=pasta/'qa-pixels-finais.json'
        if qa.get('pixel_review_status')!='PASS' or not review.is_file() or qa.get('pixel_review_sha256')!=sha(review):raise ValueError('E405-PIXEL-REVIEW-REQUIRED')
        validate_pixels(json.loads(review.read_text()),p,sha(video),sha(props))
    dur=float(qa['duration'])
    if not math.isfinite(dur) or dur<60 or abs(float(p['duracao'])-dur)>.1:
        raise ValueError('E223-DURACAO')
    verificar_video(video,dur)
    return video,dur

def verificar_video(video,dur):
    q=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(video)],timeout=45))
    streams=q['streams']
    v=next((x for x in streams if x['codec_type']=='video'),{})
    if ((v.get('width'),v.get('height')) not in ((540,960),(1080,1920))
        or not any(x['codec_type']=='audio' for x in streams)
        or abs(float(q['format']['duration'])-dur)>.2):
        raise ValueError('E223-MP4-DIVERGENTE')

def entregar(pasta,titulo,*,canonical=False,livro=None):
    pasta=Path(pasta)
    video,dur=validar(pasta,canonical=canonical)
    qa=json.loads((pasta/'qa.json').read_text(encoding='utf8'))
    status=qa.get('adherence_status')
    receipt=pasta/'delivery.json'
    if receipt.is_file():
        prior=json.loads(receipt.read_text(encoding='utf8'))
        if prior.get('video_sha256')==sha(video) and prior.get('props_sha256')==qa['props_sha256'] and prior.get('adherence_sha256')==qa.get('adherence_sha256') and prior.get('message_id') and prior.get('enviado') is True:return prior
        raise ValueError('E405-RECIBO-DIVERGENTE')
    intent=pasta/'delivery-intent.json'
    if intent.exists():raise ValueError('E405-ENTREGA-INDETERMINADA: reconciliar com Telegram antes de reenviar')
    # P21: delivery identity = video bytes + destination; state persisted in the
    # vault BEFORE the external call; only the exclusive owner may send.
    from src.v4 import entrega_estado_e405 as EE
    try:chat,info=T.chat_autorizado()
    except Exception:raise RuntimeError('E223-TELEGRAM: entrega privada não confirmada; consultar bot e configuração') from None
    if livro is None:
        key=EE.chave(sha(video),EE.destino_sha(chat))
        livro=EE.Livro(EE.armazem(pasta,key),key,sha(video),EE.destino_sha(chat))
    elif livro.destino!=EE.destino_sha(chat) or livro.video_sha!=sha(video):raise ValueError('E405-ENTREGA-DESTINO-OU-ARQUIVO-DIVERGENTE')
    lv=livro.registrar_intencao()
    if lv['estado'] in EE.FINAIS_ENTREGUES:
        r=lv.get('recibo') or {}
        if r.get('video_sha256')!=sha(video) or not r.get('message_id') or r.get('enviado') is not True:raise ValueError('E405-RECIBO-PERSISTENTE-DIVERGENTE')
        tmp=receipt.with_suffix('.tmp');tmp.write_text(json.dumps(r,ensure_ascii=False),encoding='utf8');tmp.replace(receipt)
        return r
    label='REPROVADA NO FISCAL E405' if status=='FAIL' or qa.get('audio_status')=='FAIL' else 'AGUARDANDO REVISÃO HUMANA'
    tid=None
    # All failures from the bot are sanitized: requests exceptions may contain its token.
    try:
        envio=T._caber(video)
        verificar_video(envio,dur)
        sent_audio=None
        if qa.get('audio_status') is not None:
            from scripts.audio_integral_e405 import final
            sent_audio=final(envio,pasta/'audio-telegram.json')
            if not sent_audio['ok']:raise ValueError('E405-AUDIO-ENVIO-REPROVADO')
        pre={'publicado':False,'duracao':dur,'recomprimido':envio!=video,'telegram_type':'video',
             'audio_sent_status':('MEASURED_PASS' if sent_audio['ok'] else 'FAIL') if sent_audio is not None else 'NOT_MEASURED','video_sha256':sha(video),'props_sha256':qa['props_sha256'],
             'sent_sha256':sha(envio),'adherence_status':status,'adherence_sha256':qa.get('adherence_sha256')}
        # Exclusive durable local intent prevents concurrent/retry duplicate sends.
        with intent.open('x',encoding='utf8') as pending:
            json.dump({'publish':False,'status':'SEND_UNCONFIRMED','video_sha256':sha(video),'props_sha256':qa['props_sha256'],'sent_sha256':sha(envio)},pending)
            pending.flush()
            import os
            os.fsync(pending.fileno())
        tid=livro.iniciar_envio(pre)
        result=T._api('sendVideo',{'chat_id':chat,'caption':
            ('CORINGA EXPLICA · PRÉVIA PRIVADA\n'+titulo+
             f'\n{dur:.1f}s · narrado\n{label} · NÃO PUBLICADO')[:1000],
            'supports_streaming':'true'},('video',envio),retry_ambiguous=False)
        if not isinstance(result,dict) or not result.get('message_id') or not result.get('video') or result.get('animation'):
            raise RuntimeError('Telegram sem recibo')
    except EE.EntregaBloqueada:
        raise
    except Exception as exc:
        try:
            if tid:livro.ambigua(tid,type(exc).__name__)
            else:livro.falha_antes_do_envio(type(exc).__name__)
        except Exception:pass
        raise RuntimeError('E223-TELEGRAM: entrega privada não confirmada; consultar bot e configuração') from None
    r={**pre,'enviado':True,'message_id':result['message_id']}
    livro.confirmar(tid,r['message_id'],r)
    tmp=receipt.with_suffix('.tmp');tmp.write_text(json.dumps(r,ensure_ascii=False),encoding='utf8');tmp.replace(receipt)
    return r

def main():
    a=argparse.ArgumentParser()
    a.add_argument('pasta',type=Path);a.add_argument('--titulo',required=True)
    a.add_argument('--canonical',action='store_true')
    args=a.parse_args()
    print(json.dumps(entregar(args.pasta,args.titulo,canonical=args.canonical),ensure_ascii=False))
if __name__=='__main__':main()
