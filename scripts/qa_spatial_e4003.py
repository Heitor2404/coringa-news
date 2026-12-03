"""E400.3: private composition of exact archived 3D plus existing motion backend."""
import hashlib,json,re,subprocess
from pathlib import Path
from src.v4.compositor import concatenar
from src.v4.util import rodar
from PIL import Image,ImageDraw
from io import BytesIO
ROOT=Path('qa_spatial_e4003')
REPO='Heitor2404/coringa-cofre'
def require(x,reason):
    if not x:raise ValueError(reason)
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,x):
    p.write_text(json.dumps(x,indent=2,ensure_ascii=False))
def load():
    p=json.loads(Path('benchmarks/e4003/wind-multimodal.json').read_text())
    require(p['schema']=='coringa.multimodal.private.v1' and p['publish'] is False,'PRIVATE')
    facts={x['id'] for x in p['facts'] if x.get('source','').startswith('https://') and x.get('text')}
    require(len(facts)==len(p['facts']),'FACTS')
    seen=set()
    for s in p['scenes']:
        require(s['id'] not in seen and re.fullmatch('[a-z0-9-]+',s['id']),'SCENE_ID');seen.add(s['id'])
        require(type(s['frames']) is int and 30<=s['frames']<=900 and s['fact_ids'] and set(s['fact_ids'])<=facts and s['narration'],'SCENE_CONTRACT')
        require(s['backend'] in ('spatial_e4002','motion_editorial'),'BACKEND')
        if s['backend']=='spatial_e4002':
            a=s['archive'];require(s['evidence']=='illustrative' and re.fullmatch('review-[a-z0-9-]+',a['tag']) and a['name']=='portrait.mp4' and re.fullmatch('[a-f0-9]{64}',a['sha256']),'ARCHIVE')
        else:
            g=s['graphic'];require(s['evidence']=='diagram' and g['kind']=='causal_flow' and len(g['stages'])==3 and all(3<=len(x)<=26 for x in g['stages']) and s['caption'],'GRAPHIC')
    return p
def probe(p):
    j=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(p)]))
    return next(x for x in j['streams'] if x['codec_type']=='video')
def check_frames(p,n):
    v=probe(p);require((v['width'],v['height'],v['r_frame_rate'],int(v['nb_frames']))==(720,1280,'30/1',n),'VIDEO_CONTRACT')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(p),'-f','null','-'],check=True)
def restore():
    p=load();ROOT.mkdir(exist_ok=True)
    meta=json.loads(subprocess.check_output(['gh','api','repos/'+REPO]))
    require(meta['private'] is True and meta['id']==1454059520,'COFRE')
    for s in p['scenes']:
        if s['backend']=='spatial_e4002':
            a=s['archive'];folder=ROOT/s['id'];folder.mkdir(exist_ok=True)
            r=json.loads(subprocess.check_output(['gh','release','view',a['tag'],'--repo',REPO,'--json','isDraft,tagName,assets']))
            require(r['isDraft'] is True and r['tagName']==a['tag'],'DRAFT')
            assets=[x for x in r['assets'] if x['name']==a['name']]
            require(len(assets)==1 and 0<assets[0]['size']<=25_000_000,'RELEASE_ASSET')
            subprocess.run(['gh','release','download',a['tag'],'--repo',REPO,'--pattern',a['name'],'--dir',str(folder)],check=True,timeout=120)
            clip=folder/a['name'];require(sha(clip)==a['sha256'] and clip.stat().st_size==assets[0]['size'],'SOURCE_HASH');check_frames(clip,s['frames'])
        else:
            write(ROOT/(s['id']+'-props.json'),{'title':p['title'],'graphic':s['graphic'],'caption':s['caption'],'frames':s['frames']})
    write(ROOT/'recipe.json',p)
def assemble():
    p=load();clipes=[];rows=[];start=0
    for s in p['scenes']:
        src=ROOT/s['id']/s['archive']['name'] if s['backend']=='spatial_e4002' else ROOT/(s['id']+'.mp4')
        if s['backend']=='spatial_e4002':require(sha(src)==s['archive']['sha256'],'SOURCE_HASH')
        check_frames(src,s['frames'])
        dest=ROOT/(s['id']+'-normalized.mp4')
        # Common codec/timebase, no padding or invented frames. Keep source resolution.
        rodar(['ffmpeg','-v','error','-y','-i',src,'-map','0:v:0','-an','-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-r','30','-video_track_timescale','15360',dest])
        check_frames(dest,s['frames'])
        clipes.append({'arq':dest,'dur':s['frames']/30,'transicao':{'tipo':'corte'}})
        rows.append({'id':s['id'],'backend':s['backend'],'start_frame':start,'end_frame_exclusive':start+s['frames'],'source_sha256':sha(src),'normalized_sha256':sha(dest),'facts':s['fact_ids'],'narration_intended':s['narration'],'evidence':s['evidence']})
        start+=s['frames']
    out=ROOT/'portrait.mp4';concatenar(clipes,ROOT,out);check_frames(out,start)
    sheet=Image.new('RGB',(720,2*450),'black');draw=ImageDraw.Draw(sheet)
    for i,row in enumerate(rows):
        for k,frac in enumerate((.1,.5,.9)):
            frame=row['start_frame']+int((row['end_frame_exclusive']-row['start_frame'])*frac)
            raw=subprocess.check_output(['ffmpeg','-v','error','-ss',str(frame/30),'-i',str(out),'-frames:v','1','-f','image2pipe','-vcodec','png','-'])
            im=Image.open(BytesIO(raw)).convert('RGB');im.thumbnail((240,426));sheet.paste(im,(k*240,i*450));draw.text((k*240+4,i*450+426),f'{frame/30:.2f}s',fill='white')
    sheet.save(ROOT/'portrait-contact.jpg',quality=87)
    write(ROOT/'qa.json',{'publish':False,'visual_approval':'PENDING','frames':start,'duration':start/30,'dimensions':[720,1280],'sha256':sha(out),'scenes':rows,'three_d_rerendered':False,'audio':'none in proof; silent AAC for Telegram','limitations':'Private assembly proof of two backends, not full documentary or automatic editorial selection.'})
if __name__=='__main__':
    import sys
    {'restore':restore,'assemble':assemble}[sys.argv[1]]()
