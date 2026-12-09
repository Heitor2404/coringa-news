"""Real-source visual triage, deliberately separate from production.
Only the two public-source references identified in E407, no shared AI book.
Contact sheets are review evidence, NOT proof of artistic suitability.
"""
import hashlib,json,os,subprocess,time
from pathlib import Path
from urllib.parse import urlsplit
import requests
from PIL import Image,ImageDraw
from scripts.animacoes_externas_e406 import source_info
from scripts.qa_pixels_finais_e405 import sha
import io,math

SOURCES=[
    {'id':'turbina-tyson','page':'https://commons.wikimedia.org/wiki/File:Animatic_of_a_tyson_turbine_rotating_in_a_flow.webm','url':'https://upload.wikimedia.org/wikipedia/commons/9/9a/Animatic_of_a_tyson_turbine_rotating_in_a_flow.webm','author':'Extemporalist','license':'CC0 1.0','name':'Animatic_of_a_tyson_turbine_rotating_in_a_flow.webm','expect_seconds':12},
    {'id':'hidreletrica-convencional','page':'https://commons.wikimedia.org/wiki/File:Hydroelectric_dam_animation.ogv','url':'https://upload.wikimedia.org/wikipedia/commons/3/3b/Hydroelectric_dam_animation.ogv','author':'Tennessee Valley Authority','license':'Public domain (US; declared by Commons)','name':'Hydroelectric_dam_animation.ogv','expect_seconds':63},
]
def fetch(source,dest):
    headers={'User-Agent':'CoringaExplica/1.0 (private educational media QA; https://github.com/Heitor2404/coringa-news)'}
    with requests.get(source['url'],headers=headers,stream=True,timeout=(15,60),allow_redirects=False) as r:
        r.raise_for_status()
        if r.status_code!=200 or urlsplit(r.url).hostname!='upload.wikimedia.org':raise ValueError('E407-SOURCE-HTTP')
        size=0;start=time.monotonic()
        with dest.open('wb') as f:
            for b in r.iter_content(1024*256):
                size+=len(b)
                if size>60*1024*1024 or time.monotonic()-start>120:raise ValueError('E407-SOURCE-TRANSFER')
                f.write(b)
    return size
def samples(source,original,dest):
    from scripts.qa_pixels_finais_e405 import extract
    duration,v=source_info(original)
    if abs(duration-source['expect_seconds'])>2 or min(v['width'],v['height'])<600:raise ValueError('E407-REAL-SOURCE-DIMENSIONS')
    count=min(5,max(2,math.ceil(duration/6)))
    starts=sorted({math.floor((duration-6)*i/(count-1)*30)/30 for i in range(count)})
    sheet=Image.new('RGB',(960,52+count*218),'#111111');draw=ImageDraw.Draw(sheet)
    draw.text((12,8),source['id']+' | '+source['author']+' | '+source['license'],fill='white')
    draw.text((12,28),'TRIAGEM DE FONTE REAL - NAO APROVADO - tempos do original',fill='#ffce44')
    windows=[]
    for i,start in enumerate(starts):
        row={'id':i,'start':start,'duration':6,'samples':[]}
        for j,f in enumerate((.12,.5,.88)):
            t=round(start+6*f,6);b=extract(original,t)
            image=Image.open(io.BytesIO(b)).convert('RGB')
            image.thumbnail((310,185));x=j*320+(320-image.width)//2;y=52+i*218
            sheet.paste(image,(x,y));draw.text((j*320+8,y+187),f'Janela {i} | {t:.2f}s',fill='white')
            row['samples'].append({'source_time':t,'sha256':hashlib.sha256(b).hexdigest()})
        windows.append(row)
    sheet.save(dest,quality=90)
    return {'duration':duration,'dimensions':[v['width'],v['height']],'windows':windows}
def send_private(files,root):
    from src.v3 import previa_telegram as T
    from src.v4 import entrega_estado_e405 as E
    chat,_=T.chat_autorizado()
    for p in files:
        digest=sha(p);key=E.chave(digest,E.destino_sha(chat))
        book=E.Livro(E.armazem(root,key),key,digest,E.destino_sha(chat))
        lv=book.registrar_intencao()
        if lv['estado'] in E.FINAIS_ENTREGUES:continue
        pre={'video_sha256':digest,'sent_sha256':digest,'publicado':False,'file':p.name,'review_run':int(os.environ['GITHUB_RUN_ID'])}
        tid=book.iniciar_envio(pre)
        try:
            result=T._api('sendDocument',{'chat_id':chat,'caption':'CORINGA EXPLICA | TRIAGEM PRIVADA DE ANIMACAO REAL | '+p.stem+' | Nao e filme, nem candidato aprovado.'},('document',p),retry_ambiguous=False)
            if not isinstance(result,dict) or not result.get('message_id') or not result.get('document'):raise ValueError('E407-SEM-RECIBO')
        except Exception:
            book.ambigua(tid,'TRANSPORTE_SEM_CONFIRMACAO')
            raise RuntimeError('E407-TELEGRAM-AMBIGUO') from None
        receipt={**pre,'enviado':True,'message_id':result['message_id']}
        book.confirmar(tid,result['message_id'],receipt)
        print('E407 SOURCE DELIVERY '+json.dumps({'file':p.name,'message_id':result['message_id']}),flush=True)
def main():
    if os.environ.get('GITHUB_REF')!='refs/heads/chatgpt-direcao-artistica-20261209' or os.environ.get('CAIXA_TETO_USD')!='0':raise ValueError('E407-SCOPE')
    root=Path('qa_e407_fontes_reais');root.mkdir(exist_ok=True)
    report={'publish':False,'art_approval':False,'commercial_rights_approved':False,'manual_source_selection':True,'new_vision_calls':0,'new_render':False,'sources':[]}
    files=[]
    for s in SOURCES:
        start=time.monotonic();p=root/(s['id']+'.original');sheet=root/(s['id']+'.jpg')
        row={**s,'status':'PENDENTE'};report['sources'].append(row)
        try:
            size=fetch(s,p);row.update(bytes=size,original_sha256=sha(p))
            row.update(samples(s,p,sheet),status='AMOSTRAS_REAIS_DISPONIVEIS',contact_sha256=sha(sheet))
            files.append(sheet)
        except Exception as exc:
            row.update(status='BLOQUEADO',reason=type(exc).__name__+': '+str(exc)[:150])
        row['elapsed_s']=round(time.monotonic()-start,2)
        (root/'sources.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
        print('E407 REAL SOURCE '+json.dumps({k:v for k,v in row.items() if k!='windows'},ensure_ascii=False),flush=True)
    if not files:raise ValueError('E407-NO-REAL-SOURCE')
    send_private(files,root)
    if len(files)!=len(SOURCES):raise ValueError('E407-PARTIAL-SOURCE')
if __name__=='__main__':main()
