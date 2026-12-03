import json,hashlib,os,subprocess
from pathlib import Path
from src.v3 import previa_telegram as T
ROOT=Path('qa_e4022')
def probe(f):
    return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(f)]))['streams']
def main():
    f=ROOT/'portrait.mp4'
    assert f.is_file() and json.loads((ROOT/'qa.json').read_text()).get('audio_checks'),'E397M-UNVERIFIED'
    chat,_=T.chat_autorizado()
    # Preserve actual narrated audio; never replace with silence.
    out=f
    actual=T._caber(out)
    streams=probe(actual);v=next(s for s in streams if s['codec_type']=='video')
    assert (v['width'],v['height'])==(720,1280) and v['codec_name']=='h264'
    assert any(s['codec_type']=='audio' and s['codec_name']=='aac' for s in streams)
    r=T._api('sendVideo',{'chat_id':chat,'caption':('E402.2c · palco ampliado · ' if os.environ.get('E402_EXPANDED')=='1' else 'E402.3 · ')+os.environ.get('MAP_CASE','mapa')+' · VOZ DE LABORATÓRIO · frases medidas, ainda NÃO aprovada; sem publicação','supports_streaming':'true','width':720,'height':1280},('video',actual))
    if not isinstance(r,dict) or not r.get('message_id') or not r.get('video') or r.get('animation'):raise ValueError('E397M-DELIVERY-NOT-VIDEO')
    (ROOT/'delivery.json').write_text(json.dumps({'publish':False,'complete':True,'items':[{'file':f.name,'mode':'sendVideo','telegram_type':'video','message_id':r['message_id'],'original_sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'sent_sha256':hashlib.sha256(actual.read_bytes()).hexdigest(),'audio':'measured laboratory AAC','dimensions':[720,1280]}]},indent=2))
if __name__=='__main__':main()
