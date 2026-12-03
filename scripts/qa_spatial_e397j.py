"""Three private art stills, not a motion or editorial approval."""
import json,hashlib,base64
from pathlib import Path
from PIL import Image,ImageStat,ImageChops
from scripts.asset3d_e397e import read_catalog
from scripts.asset3d_cache_replay import restore
ROOT=Path('qa_spatial_e397j')
def prepare():
    ROOT.mkdir(exist_ok=True)
    rec=next(r for r in read_catalog() if r['id']=='ship')
    receipt=restore(rec,Path('motor4/public/e397f'))
    (ROOT/'acquisition.json').write_text(json.dumps(receipt,indent=2))
def review():
    from src.v3 import previa_telegram as T
    paths=[];metrics=[]
    for mode in ('hero','detail','deck'):
        f=ROOT/(mode+'.png')
        with Image.open(f) as im:
            im=im.convert('RGB');assert im.size==(720,1280)
            crop=im.crop((35,310,685,880))
            # The water is blue-green. Require a material-colored region, not just sea or title.
            nonwater=sum(1 for r,g,b in crop.getdata() if r>g+15 and r>b+15 or min(r,g,b)>130 and max(r,g,b)-min(r,g,b)<35)
            assert nonwater>1500,('ART-NO-SHIP',mode,nonwater)
            jpg=ROOT/(mode+'.jpg');im.save(jpg,quality=90);paths.append(jpg)
            metrics.append({'mode':mode,'nonwater_proxy':nonwater,'sha256':hashlib.sha256(jpg.read_bytes()).hexdigest()})
        (ROOT/(mode+'.base64.json')).write_text(json.dumps({'content':base64.b64encode(jpg.read_bytes()).decode(),'mime':'image/jpeg'}))
    (ROOT/'qa.json').write_text(json.dumps({'publish':False,'visual_approval':'pending','frames':metrics,'motion_tested':False},indent=2))
    chat,_=T.chat_autorizado();receipts=[]
    for path in paths:
        r=T._api('sendPhoto',{'chat_id':chat,'caption':'E397J · quadro-chave '+path.stem+' · prova privada de direção de arte'},('photo',path))
        assert isinstance(r,dict) and r.get('message_id') and r.get('photo')
        receipts.append({'mode':path.stem,'message_id':r['message_id']})
        (ROOT/'delivery.json').write_text(json.dumps({'publish':False,'complete':len(receipts)==3,'items':receipts},indent=2))
if __name__=='__main__':
    import sys
    {'prepare':prepare,'review':review}[sys.argv[1]]()
