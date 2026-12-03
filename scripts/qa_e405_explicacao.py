"""Focal private regression: native local map and previously reviewed still.
Uses repository raster + exact private original. No voice, external source
download, new geographic claim, episode, or publication."""
import json,subprocess,sys
from pathlib import Path
from PIL import Image,ImageDraw
from scripts import qa_documentario_geografia_e219 as E,qa_clean_compositor_e4022 as Q,evidencias_estaticas_e321 as S,qa_e4022_integrity as V
from src.v4.formatos import filme_editorial as F,aderencia_motor_e405 as A,ponte_mapa_atlas as M
from src.v4.formatos.stage_bytes_e405 import digest
ROOT=Path('qa_e405_explicacao')
MAP=Path('stage_atlas/e405-explain')
def read(path):return json.loads(Path(path).read_text())
def write(name,data):(ROOT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
def stage():
    ROOT.mkdir(parents=True,exist_ok=True)
    # The native bridge creates its complete staging tree atomically before writing props.
    ch=next(c for c in read('benchmarks/e219/kilauea_2018.json')['chapters'] if 'atlas' in c)
    p=E.mapplan(ch,5.5)
    prep=M.preparar(p,0,5.5,MAP,Q.PUBLIC,documentary_layout=True)
    assert prep['credit_layout']=='E396G_BOTTOM_RIGHT_PRIVATE'
    cfg=read('benchmarks/e299/evidencias_estaticas_e325.json')
    cut=next(c for c in cfg['cuts'] if c['shot']=='c4-3')
    S.restore({**cfg,'cuts':[cut]},ROOT,Path('stage_documental/e405-explain'))
def prepare():
    prep=read(MAP/'preparo_atlas.json');clip=MAP/'mapa.mp4'
    M.confirmar(prep,clip,MAP)
    cfg=read('benchmarks/e299/evidencias_estaticas_e325.json')
    cut=next(c for c in cfg['cuts'] if c['shot']=='c4-3')
    m=read(ROOT/'static-restaurado.json')['acquired'][cut['source']]
    S.validate_media(m,cut)
    assert m['width']>m['height']
    shot={'id':'local','type':'atlas_map','asset':'','start':0,'end':5.5,
        'headline':'Localização da ilha do Havaí','subject':'Localização geográfica estática','lead':'HAVAÍ',
        'source_display':'Natural Earth','evidence':'representative','focus':[.5,.5],'cues':[{'at':1.1,'label':'HAVAÍ'}]}
    still={'id':'c4-3','type':'photo','asset':m['id'],'start':5.5,'end':9.,
        'headline':m['label'],'subject':m['subject'],'lead':cut['lead'],'source_display':m['credit'],
        'photo_framing':'integral','evidence':'representative','focus':[.5,.5],
        'cues':[{'at':.2,'label':cut['lead']},{'at':1.2,'label':cut['reveal']['label']}],
        'static_fact_reveal':{'schema':'coringa.static.reveal.private.v1','publicar':False,'shot':'c4-3',
          'sha256':cut['sha256'],'review_ref':cut['review_ref'],'at':1.2,'label':cut['reveal']['label'],
          'bbox':cut['reveal']['bbox'],'observation':cut['reveal']['observation']}}
    p={'formato':'filme_editorial','tipo':'PROVA_VISUAL_PRIVADA','publicar':False,'titulo':'Regressão visual E405',
       'duracao':9.,'documentary_identity':A.IDENTITY,'documentary_framing':'ADAPTIVE_REVIEW_V1',
       'media':{m['id']:m},'shots':[shot,still]}
    p=M.inserir_no_filme(p,'local',clip,MAP/'comprovante_atlas.json')
    write('plano.json',p)
    result=F.preparar(p,ROOT,Q.PUBLIC,fragmento_misto=True)
    props=read(result['props']);props.update(documentary_media_preview=True,documentary_text_probe=True)
    assert props['documentary_contract_version']==A.VERSION
    write('props.json',props)
def finish():
    f=ROOT/'portrait.mp4';p=read(ROOT/'props.json')
    report=A.fiscalizar_cenas(p,read(ROOT/'identidade-documental.json'),read(ROOT/'text-probe.json'),read(ROOT/'detail-probe.json'))
    write('aderencia-cenas.json',report)
    v=next(s for s in json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(f)]))['streams'] if s['codec_type']=='video')
    errors=[]
    if (v['width'],v['height'],int(v['nb_frames']),v['r_frame_rate'])!=(720,1280,270,'30/1'):errors.append('GEOMETRY')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(f),'-f','null','-'],check=True)
    if report['status']=='FAIL':errors.append('ADHERENCE')
    still=next(s for s in report['scenes'] if s['id']=='c4-3')
    if still['rules']['STATIC_REVEAL']['reason']!='STATIC_REVEAL_MEASURED_PIXEL_REVIEW_REQUIRED':errors.append('DETAIL_MISSING')
    board=Image.new('RGB',(810,1004),'#111');draw=ImageDraw.Draw(board)
    for i,t in enumerate((.5,2.5,5.,5.8,7.2,8.6)):
        im=V.frame(f,t);im.thumbnail((270,480))
        x=i%3*270;y=i//3*502;board.paste(im,(x,y));draw.text((x+4,y+480),str(t)+'s',fill='white')
    board.save(ROOT/'contact.jpg',quality=90)
    write('qa.json',{'publish':False,'technical_gate':not errors,'errors':errors,'sha256':digest(f),
       'adherence_status':report['status'],'visual_approval':'PENDING','caption_tested':False,
       'native_credit_layout':read(MAP/'comprovante_atlas.json')['credit_layout']})
def deliver():
    from src.v3 import previa_telegram as T
    q=read(ROOT/'qa.json');f=ROOT/'portrait.mp4'
    assert q['publish'] is False and q['sha256']==digest(f)
    chat,_=T.chat_autorizado();sent=T._caber(f)
    label='REVISÃO PENDENTE' if q['technical_gate'] else 'REPROVADA PELO FISCAL'
    r=T._api('sendVideo',{'chat_id':chat,'caption':'CORINGA · E405 · regressão focal: crédito ATLAS e destaque factual, 9s sem voz/legenda · '+label,'supports_streaming':'true'},('video',sent))
    if not isinstance(r,dict) or not r.get('message_id'):raise ValueError('E405-DELIVERY')
    write('delivery.json',{'publish':False,'message_id':r['message_id'],'status':'DELIVERED','sha256':digest(f),'sent_sha256':digest(sent),'technical_gate':q['technical_gate']})
if __name__=='__main__':{'stage':stage,'prepare':prepare,'finish':finish,'deliver':deliver}[sys.argv[1]]()
