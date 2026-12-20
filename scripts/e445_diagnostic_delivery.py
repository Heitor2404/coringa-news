"""Owner-only diagnostic preview delivery, using the existing private CAS ledger.
This never calls the integral-film delivery gate or sets publication permission.
Currently the E443 exact, already-audited Wan lab master is supported.
"""
from __future__ import annotations
import argparse, json, os, re, tempfile
from pathlib import Path

REF='refs/heads/chatgpt-e414-integracao-20261217'

def read(p):
    return json.loads(Path(p).read_text(encoding='utf8'))

def write(p, data):
    p=Path(p)
    p.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',dir=p.parent,delete=False) as f:
        json.dump(data,f,ensure_ascii=False,indent=2)
        tmp=Path(f.name)
    try:os.replace(tmp,p)
    finally:tmp.unlink(missing_ok=True)

def e443_package(root):
    from scripts.e443_wan_review import restore_reviewed_cache,KEY,MASTER
    from src.v4.formatos.art_rejection_e446 import require_not_rejected
    require_not_rejected(MASTER)
    root=Path(root)
    receipt=restore_reviewed_cache(root)
    folder=root/'cache'/KEY
    qa=read(folder/'qa.json')
    assert qa['video_sha256']==MASTER
    return folder/'master.mp4', {
        'publish':False,'scope':'DIAGNOSTIC_ONLY','commercial_approval':False,
        'video_sha256':MASTER,'frames':receipt['frames'],'duration_s':receipt['frames']/30,
        'width':1080,'height':1920,'audio':False,
        'title':'Wan · expansão de filmagem real (NOAA) · E443',
        'source_tag':'review-e443-wan-art-50327037916-1',
        'status':'PRIVATE_TECHNICAL_PASS_PENDING_ART'}

def map_package(root):
    from scripts.media_contract_e418 import digest
    from src.v4.formatos.camera_cartografica_e444 import validate_render
    root=Path(root)
    video=root/'mapa.mp4'
    q=read(root/'comprovante_atlas.json')
    status=read(root/'status.json')
    props=root/'props_atlas_formato.json'
    if (q.get('renderer')!='ATLAS/Formato/PalcoMapa/MapLibre'
        or q.get('status')!='PRONTO_PARA_REVISAO_HUMANA'
        or q.get('publicado') is not False or q.get('aprovacao_humana')!='PENDENTE'
        or q.get('quadro_alvo')!=[1080,1920] or q.get('quadros_decodificados')!=150
        or q.get('fps')!=30 or q.get('video_sha256')!=digest(video)
        or q.get('props_sha256')!=digest(props)
        or not q.get('mapeamento',{}).get('rasters_ativos') or not q.get('quadros_reais')
        or status.get('publish') is not False or status.get('coverage_credit') is not False
        or status.get('factual_approval') is not False
        or status.get('video_sha256')!=q.get('video_sha256')):
        raise ValueError('E445_MAP_PROOF')
    from src.v4.formatos.art_rejection_e446 import require_not_rejected
    require_not_rejected(q['video_sha256'])
    if q.get('relation_request_e446'):
        from src.v4.formatos.relation_camera_e446 import validate_render as validate_relation
        validate_relation(q['relation_request_e446'],q.get('relation_render_e446'),
            props_sha=q['props_sha256'],video_sha=q['video_sha256'],expected=150)
        mode='PLANAR_READABLE_RELATION'
        title='Cartografia E446 · relação geográfica Tonga–San Diego · nova composição'
        tag='review-e446-map-'
    else:
        mode=validate_render(q['camera_request_e444'],q.get('camera_render_e444'),
                             props_sha=q['props_sha256'],video_sha=q['video_sha256'],expected=150)
        title='Cartografia E445 · Tonga–San Diego · '+mode
        tag='review-e445-cinema-'
    if status.get('mode')!=mode:raise ValueError('E445_MAP_MODE')
    return video,{'publish':False,'scope':'DIAGNOSTIC_ONLY','commercial_approval':False,
                  'video_sha256':q['video_sha256'],'frames':150,'duration_s':5,
                  'width':1080,'height':1920,'audio':False,
                  'title':title,
                  'source_tag':tag+os.environ.get('GITHUB_RUN_ID','local')+'-1',
                  'status':'PRIVATE_TECHNICAL_PASS_PENDING_ART'}

def verify(video,row,*,digest=None,probe=None):
    if digest is None:
        from scripts.media_contract_e418 import digest
    if probe is None:
        from scripts.media_contract_e418 import verify as probe
    if (row.get('publish') is not False or row.get('commercial_approval') is not False
        or row.get('scope')!='DIAGNOSTIC_ONLY' or row.get('status')!='PRIVATE_TECHNICAL_PASS_PENDING_ART'
        or not isinstance(row.get('frames'),int) or not 1<=row['frames']<=1800
        or row.get('width')!=1080 or row.get('height')!=1920
        or row.get('audio') is not False
        or not re.fullmatch(r'[a-f0-9]{64}',str(row.get('video_sha256')))
        or digest(video)!=row['video_sha256']
        or not isinstance(row.get('duration_s'),(int,float))
        or abs(row['duration_s']-row['frames']/30)>1e-6):
        raise ValueError('E445_DIAGNOSTIC_RECEIPT')
    from src.v4.formatos.art_rejection_e446 import require_not_rejected
    require_not_rejected(row['video_sha256'])
    probe(video,row['frames'],strict_sar=False,audio='forbid')

def deliver(video,row,out,*,verify_package=verify,telegram=None,ledger=None):
    from src.v4 import entrega_estado_e405 as EE
    if telegram is None:
        from src.v3 import previa_telegram as telegram
    video=Path(video);out=Path(out)
    verify_package(video,row)
    if not video.is_file() or video.stat().st_size>telegram.LIMITE_MB*1048576:
        raise ValueError('E445_DIAGNOSTIC_SIZE')
    try:chat,_=telegram.chat_autorizado()
    except Exception:raise RuntimeError('E445_PRIVATE_DESTINATION_UNCONFIRMED') from None
    dest=EE.destino_sha(chat);digest=row['video_sha256'];key=EE.chave(digest,dest)
    if ledger is None:
        if not os.environ.get('CORINGA_ORCAMENTO_TOKEN'):
            raise RuntimeError('E445_DURABLE_LEDGER_REQUIRED')
        ledger=EE.Livro(EE.armazem(out,key),key,digest,dest)
    elif ledger.video_sha!=digest or ledger.destino!=dest:
        raise ValueError('E445_LEDGER_SCOPE')
    existing=ledger.registrar_intencao()
    if existing['estado'] in EE.FINAIS_ENTREGUES:
        receipt=existing.get('recibo') or {}
        if receipt.get('video_sha256')!=digest or receipt.get('enviado') is not True or not receipt.get('message_id'):
            raise ValueError('E445_DIAGNOSTIC_EXISTING_RECEIPT')
        write(out/'delivery.json', receipt)
        return receipt
    pre={'publish':False,'publicado':False,'scope':'DIAGNOSTIC_ONLY','video_sha256':digest,
         'sent_sha256':digest,'source_tag':row['source_tag'],'duration_s':row['duration_s']}
    tid=ledger.iniciar_envio(pre)
    try:
        result=telegram._api('sendVideo',{'chat_id':chat,'supports_streaming':'true',
            'caption':('CORINGA EXPLICA · PRÉVIA PRIVADA\n'+row['title']+
                       f"\n{row['duration_s']:.2f}s · sem voz · avaliação artística pendente\n"
                       'DIAGNÓSTICO · NÃO PUBLICADO')[:1000]},('video',video),retry_ambiguous=False)
        if not isinstance(result,dict) or not result.get('message_id') or not result.get('video') or result.get('animation'):
            raise ValueError('E445_NO_TELEGRAM_RECEIPT')
    except Exception as exc:
        try:ledger.ambigua(tid,type(exc).__name__)
        except Exception:pass
        raise RuntimeError('E445_TELEGRAM_DELIVERY_UNCONFIRMED') from None
    receipt={**pre,'enviado':True,'message_id':result['message_id']}
    ledger.confirmar(tid,result['message_id'],receipt)
    write(out/'delivery.json',receipt)
    return receipt

def main():
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--map-root',type=Path)
    a=p.parse_args()
    if os.environ.get('GITHUB_REF')!=REF:
        raise ValueError('E445_DELIVERY_BRANCH')
    video,row=map_package(a.map_root) if a.map_root else e443_package(a.root/'existing')
    r=deliver(video,row,a.root)
    print('E445_PRIVATE_DIAGNOSTIC_RECEIPT',json.dumps(r,ensure_ascii=False),flush=True)

if __name__=='__main__':
    main()
