"""Private factual photo detail using the existing general bridge and renderer."""
import json,sys,subprocess
from pathlib import Path
from PIL import Image,ImageDraw
from scripts import qa_replay_multitema_e330 as R
from scripts.recuperar_checkpoints_documentais import api,listar_releases
from scripts.qa_e4022_integrity import frame
from src.v4.formatos import aderencia_motor_e405 as A
from src.v4.formatos.stage_bytes_e405 import digest
ROOT=Path('qa_e405_real_detail')
STAGE=Path('stage_documental/e405-real-detail')
def read(p):return json.loads(Path(p).read_text())
def write(n,x):(ROOT/n).write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
def prepare():
    ROOT.mkdir(exist_ok=True);STAGE.mkdir(parents=True,exist_ok=True)
    cfg=read('benchmarks/e330/replay.json');row=next(r for r in cfg['cases'] if r['id']=='roma')
    meta=api('');assert meta['private'] is True and meta['id']==1454059520
    releases={r['tag_name']:r for r in listar_releases()}
    review={'schema':'coringa.photo.subdetail.private.v1','publish':False,'sha256':row['sha256'],
            'parent_review':'bb64bc04d348d37f1800f30f92e923b78fcdd7a9331322395864ec86e8f337dc',
            'need_id':'n1','facts':['f1'],'obligation':'arcos externos reconhecíveis da estrutura em fotografia real',
            'pixels_sha256':'63b18730e37f966f9cbb0f1e34a3d9a467bba91909a52e8232138f0b309faf7e',
            'review_ref':'e2812-45639629861-1/revisao-1.jpg; source photo bounds x221–859 y45–385',
            'label':'Arcos em níveis','observation':'Na região central e direita da fachada, fileiras de arcos abertos aparecem em níveis superpostos, observáveis na fotografia real.',
            'bbox':[.44,.47,.83,.84]}
    record=R.run_one(row,cfg['ref'],releases,STAGE,subdetail=review)
    for name in ('plano.json','props.json','identidade-documental.json'):
        (ROOT/name).write_bytes((STAGE/'roma'/name).read_bytes())
    write('source-review.json',record)
def finish():
    f=ROOT/'portrait.mp4';p=read(ROOT/'props.json');s=p['shots'][0];span=p['duracao'];reveal=s['documentary_static_reveal']
    r=A.fiscalizar_cenas(p,read(ROOT/'identidade-documental.json'),read(ROOT/'text-probe.json'),read(ROOT/'detail-probe.json'))
    write('aderencia-cenas.json',r);errors=[]
    if r['status']=='FAIL':errors.append('FISCAL')
    if r['scenes'][0]['rules']['STATIC_REVEAL']['reason']!='STATIC_REVEAL_MEASURED_PIXEL_REVIEW_REQUIRED':errors.append('DETAIL_NOT_MEASURED')
    v=next(x for x in json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(f)]))['streams'] if x['codec_type']=='video')
    if (v['width'],v['height'],int(v['nb_frames']))!=(720,1280,round(span*30)):errors.append('GEOMETRY')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(f),'-f','null','-'],check=True)
    sheet=Image.new('RGB',(810,502),'#111');d=ImageDraw.Draw(sheet)
    for i,t in enumerate((.25,reveal['at']+.45,span-.15)):
        im=frame(f,t);im.thumbnail((270,480));sheet.paste(im,(270*i,0));d.text((270*i+4,480),str(round(t,2))+'s',fill='white')
    sheet.save(ROOT/'contact.jpg',quality=90)
    write('qa.json',{'publish':False,'technical_gate':not errors,'errors':errors,'sha256':digest(f),'duration':span,'scope':'FACTUAL_REAL_PHOTO_DETAIL_NO_VOICE','voice_alignment':'NOT_TESTED','editorial_approval':'PENDING','new_ai':0,'new_tts':0})
def deliver():
    from src.v3 import previa_telegram as T
    q=read(ROOT/'qa.json');f=ROOT/'portrait.mp4';assert q['sha256']==digest(f)
    chat,_=T.chat_autorizado();sent=T._caber(f)
    r=T._api('sendVideo',{'chat_id':chat,'caption':'CORINGA · E405 · Coliseu: arcos em níveis · prova factual sem voz · '+('REVISÃO PENDENTE' if q['technical_gate'] else 'REPROVADA PELO FISCAL'),'supports_streaming':'true'},('video',sent))
    assert isinstance(r,dict) and r.get('message_id')
    write('delivery.json',{'publish':False,'message_id':r['message_id'],'sha256':q['sha256'],'sent_sha256':digest(sent),'technical_gate':q['technical_gate']})
if __name__=='__main__':{'prepare':prepare,'finish':finish,'deliver':deliver}[sys.argv[1]]()
