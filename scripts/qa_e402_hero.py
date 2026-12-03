"""One final-looking native-scale proof, with previously measured laboratory audio.
Existing renderer, no new template, no API. Not yet the canonical compositor."""
import base64,hashlib,json,os,subprocess
from pathlib import Path
from scripts import qa_clean_compositor_e4022 as C,qa_exatas_e4013 as prior
from scripts import preparar_exatas_e4013 as P
from src.v3 import previa_telegram as T
ROOT=Path('qa_clean_e402')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def prepare():
    P.ROOT=ROOT;P.main()
    case=os.environ['MAP_CASE'];folder='e4022c-'+case+'-46512599871-1'
    assert C.gh('api','repos/'+C.COFRE,'--jq','.private and (.id == 1454059520)')=='true'
    q=C.read(folder,'qa.json');d=C.read(folder,'delivery.json');old=C.read(folder,'props.json')
    assert q['technical_gate'] and d['complete'] and d['items'][0]['original_sha256']==q['sha256']
    assert old['documentary_caption_origin']=='FRASES_MEDIDAS_LAB'
    tag='review-'+folder
    assert json.loads(C.gh('release','view',tag,'--repo',C.COFRE,'--json','isDraft'))['isDraft']
    target=ROOT/'audio-original';target.mkdir(exist_ok=True)
    subprocess.run(['gh','release','download',tag,'--repo',C.COFRE,'--pattern','portrait.mp4','--dir',str(target)],check=True)
    assert sha(target/'portrait.mp4')==q['sha256']
    p=json.loads((ROOT/'props.json').read_text())
    p.update(clean=True,hero=True,heroEditorial=True,heroCaptions=old['documentary_captions'])
    (ROOT/'props.json').write_text(json.dumps(p,ensure_ascii=False))
def finish():
    f=ROOT/'portrait.mp4';silent=ROOT/'native-video.mp4';f.rename(silent)
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(silent),'-i',str(ROOT/'audio-original'/'portrait.mp4'),'-map','0:v:0','-map','1:a:0','-c','copy','-movflags','+faststart',str(f)],check=True)
    prior.ROOT=ROOT;prior.main()
    rows=json.loads((ROOT/'projection.json').read_text())['frames'];p=json.loads((ROOT/'props.json').read_text())['plan']
    q=json.loads((ROOT/'qa.json').read_text())
    if p['kind']=='dna':
        overview=[r['overviewBounds'] for r in rows if r['frame']<144]
        heights=[b[3]-b[1] for b in overview]
        assert min(heights)>680,('OVERVIEW_TOO_SMALL',min(heights))
        assert all(10<=b[0] and b[2]<=710 and 10<=b[1] and b[3]<=910 for b in overview),'OVERVIEW_CLIPPED'
        assert min(r['pairSpan'] for r in rows if r['frame']>=168)>300
        q['overview_height_px']=[min(heights),max(heights)]
    else:q['plot_height_px']=760
    q.update(native_hero=True,canonical_compositor=False,visual_approval='PENDING',audio='reused measured laboratory audio')
    (ROOT/'qa.json').write_text(json.dumps(q,indent=2))
    b=(ROOT/'portrait-contact.jpg').read_bytes()
    (ROOT/'contact-envelope.json').write_text(json.dumps({'mime':'image/jpeg','base64':base64.b64encode(b).decode(),'sha256':hashlib.sha256(b).hexdigest()}))
    chat,_=T.chat_autorizado()
    r=T._api('sendVideo',{'chat_id':chat,'caption':'E402 · NOVO TAMANHO NATIVO · '+os.environ['MAP_CASE']+' · prova privada com voz de laboratório · NÃO PUBLICAR','supports_streaming':'true','width':720,'height':1280},('video',T._caber(f)))
    assert isinstance(r,dict) and r.get('video') and r.get('message_id')
    (ROOT/'delivery.json').write_text(json.dumps({'publish':False,'complete':True,'message_id':r['message_id'],'sha256':sha(f)}))
if __name__=='__main__':
    import sys
    prepare() if sys.argv[1]=='prepare' else finish()
