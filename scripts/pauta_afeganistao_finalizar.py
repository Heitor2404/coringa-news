"""Verify the actual editorial cut and send only a private review."""
import base64,hashlib,json,subprocess
from pathlib import Path
from PIL import Image,ImageDraw
from scripts import qa_e4022_integrity as V
from src.v3 import previa_telegram as T
ROOT=Path('qa_e4022')
def main():
    f=ROOT/'portrait.mp4';p=json.loads((ROOT/'props.json').read_text());e=json.loads((ROOT/'edit.json').read_text())
    m=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(f)]))
    v=next(s for s in m['streams'] if s['codec_type']=='video');assert (v['width'],v['height'])==(720,1280)
    assert int(v['nb_frames'])==round(p['duracao']*30) and abs(float(m['format']['duration'])-p['duracao'])<.12 and any(s['codec_type']=='audio' for s in m['streams'])
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(f),'-f','null','-'],check=True)
    rows=json.loads((ROOT/'text-probe.json').read_text())
    errors=[x for x in rows if not x['fits'] or x['evidenceCollision']]
    frames=[]
    for s in p['shots']:
        t=(s['start']+s['end'])/2;im=V.frame(f,t);im.thumbnail((216,384));frames.append((im,t))
    sheet=Image.new('RGB',(216*4,406*((len(frames)+3)//4)),'#111');d=ImageDraw.Draw(sheet)
    for i,(im,t) in enumerate(frames):
        x=i%4*216;y=i//4*406;sheet.paste(im,(x,y));d.text((x+5,y+384),f'{t:.2f}s',fill='white')
    sheet.save(ROOT/'portrait-contact.jpg',quality=88)
    b=(ROOT/'portrait-contact.jpg').read_bytes()
    (ROOT/'contact-envelope.json').write_text(json.dumps({'mime':'image/jpeg','base64':base64.b64encode(b).decode()}))
    digest=hashlib.sha256(f.read_bytes()).hexdigest()
    q={'publish':False,'duration':p['duracao'],'frames':int(v['nb_frames']),'sha256':digest,'shots':len(p['shots']),'text_errors':errors,'technical_gate':not errors,'visual_approval':'PENDING','rights_review':'PENDING','voice_approval':'PENDING','scope':e['scope']}
    (ROOT/'qa.json').write_text(json.dumps(q,ensure_ascii=False,indent=2))
    assert not errors,'TEXT_GATE'
    chat,_=T.chat_autorizado();actual=T._caber(f)
    result=T._api('sendVideo',{'chat_id':chat,'caption':'CORINGA EXPLICA · AFEGANISTÃO · corte completo 64s · revisão privada · direitos e revisão humana pendentes · NÃO PUBLICAR','supports_streaming':'true','width':720,'height':1280},('video',actual))
    assert isinstance(result,dict) and result.get('message_id') and result.get('video')
    (ROOT/'delivery.json').write_text(json.dumps({'publish':False,'complete':True,'message_id':result['message_id'],'original_sha256':digest,'sent_sha256':hashlib.sha256(actual.read_bytes()).hexdigest()}))
if __name__=='__main__':main()
