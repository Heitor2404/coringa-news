import json,subprocess,hashlib
from pathlib import Path
from src.v3 import previa_telegram as T
ROOT=Path('qa_spatial_perf')
def main():
    chat,_=T.chat_autorizado();receipts=[]
    for variant in ('reference1','optimized1','optimized2'):
        f=ROOT/(variant+'.mp4')
        if not f.is_file():continue
        out=ROOT/(variant+'-telegram.mp4')
        subprocess.run(['ffmpeg','-v','error','-y','-i',str(f),'-f','lavfi','-i','anullsrc=channel_layout=stereo:sample_rate=48000','-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-shortest','-movflags','+faststart',str(out)],check=True)
        actual=T._caber(out)
        r=T._api('sendVideo',{'chat_id':chat,'caption':'E397PERF · '+variant+' · amostra de velocidade, não aprovada','supports_streaming':'true','width':720,'height':1280},('video',actual))
        if not isinstance(r,dict) or not r.get('message_id') or not r.get('video') or r.get('animation'):raise ValueError('PERF_DELIVERY')
        receipts.append({'variant':variant,'message_id':r['message_id'],'sha256':hashlib.sha256(actual.read_bytes()).hexdigest()})
        (ROOT/'delivery.json').write_text(json.dumps({'publish':False,'items':receipts},indent=2))
if __name__=='__main__':main()
