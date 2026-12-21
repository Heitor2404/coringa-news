"""Geographic temporal evidence: original, registered field tiles over the ATLAS raster.
Maps animate source instants, never interpolated motion/data or an invented wavefront.
A verified render is NOT an independent factual/artistic review.
"""
from __future__ import annotations
import argparse, hashlib, json, math, os, re, subprocess, urllib.parse, urllib.request, zipfile
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
RASTER=ROOT/'motor4/formatos/dados/raster'
W,H,FPS=1080,1920,30
R=6378137.0
SCHEMA='coringa.geo.temporal.e448.v1'
KINDS={'OBSERVED_FIELD','OBSERVED_SAMPLES','MODEL_FIELD'}
FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
BOLD='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
HEX=re.compile(r'[0-9a-f]{64}\Z')
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def raw(q):return (json.dumps(q,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n').encode()
def write(p,q):Path(p).write_bytes(raw(q))
def read(p):return json.loads(Path(p).read_text(encoding='utf8'))
def safe(root,name):
    if not isinstance(name,str) or not name or Path(name).is_absolute():raise ValueError('E448_PATH')
    p=Path(root)/name
    if '..' in Path(name).parts or any((Path(root)/Path(*Path(name).parts[:i])).is_symlink() for i in range(1,len(Path(name).parts)+1)) or Path(root).resolve() not in p.resolve().parents:raise ValueError('E448_PATH')
    return p
def bound(root,row):
    if not isinstance(row,dict) or not HEX.fullmatch(str(row.get('sha256',''))):raise ValueError('E448_HASH')
    p=safe(root,row.get('path'))
    if not p.is_file() or sha(p)!=row['sha256']:raise ValueError('E448_HASH:'+str(row.get('path')))
    return p
def row(p,root):return {'path':str(Path(p).relative_to(root)),'sha256':sha(p)}
def merc(lon,lat):
    if not -85<=lat<=85:raise ValueError('E448_LATITUDE')
    return R*math.radians(lon),R*math.asinh(math.tan(math.radians(lat)))
def timestamp(t):
    if not isinstance(t,str):raise ValueError('E448_TIME')
    if re.fullmatch(r'\d{4}-\d\d-\d\d',t):t+='T00:00:00Z'
    if not t.endswith('Z'):raise ValueError('E448_TIME_ZONE')
    return datetime.fromisoformat(t[:-1]+'+00:00').timestamp()
def check_extent(b):
    if len(b)!=4 or not all(type(x) in (float,int) and math.isfinite(x) for x in b):raise ValueError('E448_BOUNDS')
    x,y,z,v=b;m=merc(180,85)
    if not -m[0]<=x<z<=m[0] or not -m[1]<=y<v<=m[1] or abs((z-x)/(v-y)-W/H)>.0001:raise ValueError('E448_BOUNDS')
def request_check(src,entry):
    u=urllib.parse.urlsplit(entry['url']);q={k.upper():v for k,v in urllib.parse.parse_qsl(u.query)}
    if u.scheme!='https' or u.netloc.lower()!=src['wms_host'] or u.path!=src['wms_path']:raise ValueError('E448_PROVIDER')
    expected={'SERVICE':'WMS','REQUEST':'GetMap','VERSION':'1.1.1','LAYERS':src['layer'],'STYLES':src['style'],
          'SRS':'EPSG:3857','WIDTH':str(src['size'][0]),'HEIGHT':str(src['size'][1]),'FORMAT':'image/png','TRANSPARENT':'TRUE','TIME':entry['time']}
    if any(q.get(k)!=v for k,v in expected.items()):raise ValueError('E448_WMS_REQUEST')
    if len(q.get('BBOX','').split(','))!=4 or any(abs(float(a)-b)>.001 for a,b in zip(q['BBOX'].split(','),src['bbox'])):raise ValueError('E448_WMS_BBOX')
def validate_source(root,src):
    if (src.get('schema')!='coringa.geo.temporal.source.e448.v1' or src.get('kind') not in KINDS or
        src.get('provider')!='WMS_3857_RGBA' or src.get('crs')!='EPSG:3857' or
        src.get('publish') is not False or src.get('coverage_credit') is not False):raise ValueError('E448_SOURCE')
    if not all(isinstance(src.get(k),str) and src[k].strip() for k in ('id','title','subtitle','source_url','license','license_url','credit','scope','wms_host','wms_path','layer','style','legend_mode')):
        raise ValueError('E448_SOURCE_METADATA')
    if not all(src[k].startswith('https://') for k in ('source_url','license_url')):raise ValueError('E448_SOURCE_URL')
    check_extent(src['bbox'])
    if src['size']!=[900,1600] or src.get('duration_s') not in range(4,31):raise ValueError('E448_SOURCE_SIZE')
    frames=src.get('assets',[])
    if not 3<=len(frames)<=60:raise ValueError('E448_SOURCE_COUNT')
    times=[timestamp(f['time']) for f in frames]
    if times!=sorted(set(times)):raise ValueError('E448_TIME_ORDER')
    if len({f['sha256'] for f in frames})!=len(frames):raise ValueError('E448_NO_TEMPORAL_CHANGE')
    for f in frames:
        request_check(src,f);p=bound(root,f)
        with Image.open(p) as im:
            if im.format!='PNG' or list(im.size)!=src['size'] or im.mode!='RGBA':raise ValueError('E448_SOURCE_RASTER')
            alpha=np.asarray(im.getchannel('A'))
            if not (0.000005<(alpha>0).mean()<.995):raise ValueError('E448_NO_VISIBLE_OR_OPAQUE_FIELD')
    if src['legend_mode']=='SOURCE_RAIN_LEGEND':
        if src.get('legend_ticks')!=[{'position':(x-31)/360,'label':l} for x,l in [(31,'0,1'),(118,'0,5'),(201,'2'),(290,'10'),(390,'≥53')]]:raise ValueError('E448_SOURCE_LEGEND_TICKS')
        p=bound(root,src['legend_asset'])
        if Image.open(p).size!=(420,195):raise ValueError('E448_LEGEND')
    elif src['legend_mode']=='DETECTIONS':
        if src['kind']!='OBSERVED_SAMPLES':raise ValueError('E448_LEGEND_SCOPE')
    elif src['legend_mode']=='EXACT_SOURCE_LEGEND':
        bound(root,src['legend_asset'])
    else:raise ValueError('E448_LEGEND_MODE')
    if src.get('legend_mode')=='SOURCE_RAIN_LEGEND' and src['kind']!='OBSERVED_FIELD':raise ValueError('E448_FIELD_SCOPE')
    for m in src.get('markers',[]):
        if not m['source'].startswith('https://') or not m.get('label'):raise ValueError('E448_MARKER_SOURCE')
        x,y=merc(*m['lonlat']);a,b,c,d=src['bbox']
        if not a<x<c or not b<y<d:raise ValueError('E448_MARKER_BOUNDS')
        timestamp(m['start_at'])
    return src
def timeline(src,source_hash):
    return {'schema':'coringa.geo.temporal.timeline.e448.v1','kind':src['kind'],'crs':src['crs'],'bbox':src['bbox'],
            'source_sha256':source_hash,'duration_s':src['duration_s'],'fps':FPS,
            'sampling':'DISCRETE_SOURCE_INSTANTS_NO_INTERPOLATION','frames':[
              {'time':f['time'],'path':f['path'],'sha256':f['sha256'],'first_frame':i*src['duration_s']*FPS//len(src['assets'])}
              for i,f in enumerate(src['assets'])]}
def basemap(src):
    meta=read(RASTER/'ne2_mundo.json');p=RASTER/meta['arquivo']
    if sha(p)!=meta['sha256'] or meta['cantos']!=[[-180.0,85.0],[180.0,85.0],[180.0,-85.0],[-180.0,-85.0]]:raise ValueError('E448_ATLAS_RASTER')
    im=Image.open(p).convert('RGB');x,y,z,v=src['bbox'];a,b=merc(180,85)
    crop=((x+a)/(2*a)*im.width,(b-v)/(2*b)*im.height,(z+a)/(2*a)*im.width,(b-y)/(2*b)*im.height)
    base=im.transform((W,H),Image.Transform.EXTENT,crop,resample=Image.Resampling.BICUBIC)
    # Darken only the basemap, NOT the scientific layer colors.
    base=ImageEnhance.Color(base).enhance(.68);base=ImageEnhance.Brightness(base).enhance(.66)
    return base,meta['sha256']
def font(s,b=False):return ImageFont.truetype(BOLD if b else FONT,s)
def text(d,xy,value,size,fill=(243,245,244),bold=False):
    f=font(size,bold);box=d.textbbox(xy,value,font=f)
    if min(box[:2])<0 or box[2]>W-70 or box[3]>H-75:raise ValueError('E448_TEXT_BOUNDS:'+value)
    d.text(xy,value,font=f,fill=fill,stroke_width=1,stroke_fill=(5,15,23) if bold else None)
def grad():
    o=Image.new('RGBA',(W,H));d=ImageDraw.Draw(o)
    for y in range(H):
        a=round(208*max(0,1-y/440, (y-1290)/(H-1290)))
        d.line((0,y,W,y),fill=(7,18,29,a))
    return o
def layer_img(root,f,base):
    with Image.open(safe(root,f['path'])) as im:
        lay=im.resize((W,H),Image.Resampling.NEAREST)
        result=base.copy();result.paste(lay,(0,0),lay.getchannel('A'))
    return result
def render_context(root,src):
    base,bsha=basemap(src)
    layers=[layer_img(root,f,base) for f in src['assets']]
    legend=None
    if src['legend_mode']=='SOURCE_RAIN_LEGEND':
        im=Image.open(safe(root,src['legend_asset']['path'])).convert('RGB')
        legend=im.crop((31,19,391,40)).resize((852,30),Image.Resampling.NEAREST)
    elif src['legend_mode']=='EXACT_SOURCE_LEGEND':
        legend=Image.open(safe(root,src['legend_asset']['path'])).convert('RGBA')
        legend.thumbnail((850,112),Image.Resampling.NEAREST)
    return layers,grad(),legend,bsha
def choose(tl,i):
    return max(j for j,f in enumerate(tl['frames']) if f['first_frame']<=i)
def compose(src,tl,ctx,i):
    layers,g,legend,_=ctx;j=choose(tl,i);f=tl['frames'][j];n=src['duration_s']*FPS
    # Camera and registered physical field use one transform; no fabricated
    # motion between successive source instants.
    t=i/max(1,n-1);z=1+.065*(t*t*(3-2*t));cw=W/z;ch=H/z
    left=(W-cw)/2;top=(H-ch)/2
    im=layers[j].transform((W,H),Image.Transform.EXTENT,(left,top,left+cw,top+ch),resample=Image.Resampling.NEAREST)
    im=Image.alpha_composite(im.convert('RGBA'),g).convert('RGB');d=ImageDraw.Draw(im)
    text(d,(82,150),'CORINGA EXPLICA',30,(194,216,229),True)
    d.rectangle((82,208,147,215),fill=(245,210,105))
    text(d,(82,245),src['title'],62,bold=True)
    text(d,(82,328),src['subtitle'],38,(223,235,244),True)
    dt=datetime.fromtimestamp(timestamp(f['time']),timezone.utc)
    label=dt.strftime('%d/%m/%Y  ·  %H:%M UTC') if 'T' in f['time'] else dt.strftime('%d/%m/%Y')
    # Fixed screen-space title, clock and legend; coordinates remain map-relative.
    text(d,(82,400),label,42,(245,210,105),True)
    # optional verified geographic points only; no estimated path or speed.
    x0,y0,x1,y1=src['bbox']
    for m in src.get('markers',[]):
        if timestamp(f['time'])<timestamp(m['start_at']):continue
        mx,my=merc(*m['lonlat']);x=(W*(mx-x0)/(x1-x0)-left)*z;y=(H*(y1-my)/(y1-y0)-top)*z
        if not 115<=x<=W-115 or not 510<=y<=1440:continue
        px,py=round(x),round(y);r=22+round(4*math.sin(i/8))
        d.ellipse((px-r,py-r,px+r,py+r),outline=(251,221,139),width=4)
        d.ellipse((px-5,py-5,px+5,py+5),fill=(251,221,139))
        fnt=font(30,True);tw=d.textlength(m['label'],font=fnt)
        xx=px+38 if px+38+tw<W-82 else px-38-tw
        if xx>=82:
            d.rounded_rectangle((xx-12,py-22,xx+tw+12,py+25),radius=8,fill=(7,20,31))
            text(d,(xx,py-16),m['label'],30,bold=True)
    # Useful source scale/qualification, never a decorative route.
    if src['legend_mode']=='SOURCE_RAIN_LEGEND':
        text(d,(82,1480),'Chuva estimada · mm/h',37,bold=True)
        im.paste(legend,(82,1535))
        for f in src['legend_ticks']:
            px=82+round(f['position']*852)
            label=f['label'];tw=d.textlength(label,font=font(26))
            d.line((px,1565,px,1575),fill=(218,228,235),width=2)
            d.text((px-tw/2,1580),label,font=font(26),fill=(235,240,245))
    elif src['legend_mode']=='DETECTIONS':
        d.ellipse((84,1510,110,1536),fill=(255,39,39))
        text(d,(128,1500),'Detecção térmica por satélite',36,bold=True)
        text(d,(82,1564),'Não indica área queimada.',33,(215,228,236))
    else:
        im.paste(legend,(82,1490),legend)
    text(d,(82,1650),src['credit'],28,(196,215,225))
    text(d,(82,1695),'Amostras temporais · Natural Earth',27,(196,215,225))
    return im
def probe(p):
    q=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(p)]))
    if len(q['streams'])!=1 or q['streams'][0]['codec_type']!='video':raise ValueError('E448_VIDEO_STREAM')
    v=q['streams'][0];return int(v['width']),int(v['height']),v['r_frame_rate'],int(v.get('nb_frames',0))
def sample_decode(p,i):
    b=subprocess.check_output(['ffmpeg','-v','error','-nostdin','-ss',f'{i/FPS:.8f}','-i',str(p),'-frames:v','1','-vf','scale=270:480','-pix_fmt','rgb24','-f','rawvideo','pipe:1'],timeout=20)
    if len(b)!=270*480*3:raise ValueError('E448_DECODE')
    return np.frombuffer(b,dtype=np.uint8).reshape(480,270,3)
def pixel_check(root,src,tl,video,ctx):
    # Independently reconstruct each source instant's expected composition.
    # Compare decoded pixels, not merely a self-declared successful render log.
    checks=[]
    for j,f in enumerate(tl['frames']):
        start=f['first_frame'];end=tl['frames'][j+1]['first_frame'] if j+1<len(tl['frames']) else src['duration_s']*FPS
        i=(start+end-1)//2
        actual=sample_decode(video,i)
        expected=np.asarray(compose(src,tl,ctx,i).resize((270,480),Image.Resampling.BILINEAR))
        mae=float(np.abs(actual.astype(float)-expected).mean())
        if mae>7.5:raise ValueError(f'E448_PIXEL_MISMATCH:{i}:{mae:.2f}')
        checks.append({'frame':i,'source_time':f['time'],'source_sha256':f['sha256'],'decoded_sha256':hashlib.sha256(actual.tobytes()).hexdigest(),'mae':round(mae,4)})
    if len({c['decoded_sha256'] for c in checks})!=len(checks):raise ValueError('E448_VIDEO_STATIC')
    return checks
def render(root,src,tl):
    root=Path(root);ctx=render_context(root,src);out=root/'mapa.mp4';n=src['duration_s']*FPS
    p=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','pipe:0','-an','-c:v','libx264','-preset','veryfast','-crf','19','-threads','4','-pix_fmt','yuv420p','-movflags','+faststart',str(out)],stdin=subprocess.PIPE)
    try:
        for i in range(n):p.stdin.write(compose(src,tl,ctx,i).tobytes())
        p.stdin.close()
        if p.wait(timeout=90)!=0:raise ValueError('E448_ENCODE')
    finally:
        if p.poll() is None:p.kill();p.wait()
    if probe(out)!=(W,H,'30/1',n):raise ValueError('E448_VIDEO_CONTRACT')
    checks=pixel_check(root,src,tl,out,ctx)
    receipt={'schema':'coringa.geo.temporal.render.e448.v1','publish':False,'coverage_credit':False,'artistic_approval':'PENDING',
             'source_sha256':sha(root/'source.json'),'timeline_sha256':sha(root/'timeline.json'),'output_sha256':sha(out),
             'base_sha256':ctx[-1],'samples':checks,'frames':n,'fps':FPS,'dimensions':[W,H]}
    write(root/'render.json',receipt)
    return out
def verify_package(root,proof):
    root=Path(root)
    if (proof.get('schema')!=SCHEMA or proof.get('kind') not in KINDS or proof.get('publish') is not False or
        proof.get('coverage_credit') is not False):raise ValueError('E448_PROOF')
    sp=bound(root,proof['source']);tp=bound(root,proof['timeline']);rp=bound(root,proof['render']);vp=bound(root,proof['output'])
    src=validate_source(root,read(sp));tl=read(tp);rc=read(rp);n=src['duration_s']*FPS
    if proof.get('scope')!=src['scope'] or proof['kind']!=src['kind'] or any(proof['source'].get(k)!=src[v] for k,v in (('url','source_url'),('license','license'),('license_url','license_url'),('credit','credit'))):raise ValueError('E448_SOURCE_BINDING')
    if tl!=timeline(src,sha(sp)):raise ValueError('E448_TIMELINE')
    if (rc.get('schema')!='coringa.geo.temporal.render.e448.v1' or rc.get('publish') is not False or rc.get('coverage_credit') is not False or
        rc.get('artistic_approval')!='PENDING' or rc.get('source_sha256')!=sha(sp) or rc.get('timeline_sha256')!=sha(tp) or rc.get('output_sha256')!=sha(vp)):raise ValueError('E448_RENDER_BINDING')
    if (proof['output'].get('frames')!=n or proof['output'].get('fps')!=FPS or proof['output'].get('dimensions')!=[W,H] or
        rc.get('frames')!=n or rc.get('fps')!=FPS or rc.get('dimensions')!=[W,H] or probe(vp)!=(W,H,'30/1',n)):raise ValueError('E448_OUTPUT')
    ctx=render_context(root,src)
    if rc['base_sha256']!=ctx[-1] or rc['samples']!=pixel_check(root,src,tl,vp,ctx):raise ValueError('E448_RENDER_PIXELS')
    return True
def materialize(spec,out,fixtures=None):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    src=read(spec)
    def obtain(a):
        dst=safe(out,a['path']);dst.parent.mkdir(parents=True,exist_ok=True)
        if dst.exists() and sha(dst)==a['sha256']:return
        if fixtures:
            with zipfile.ZipFile(fixtures) as z:b=z.read(a['fixture'])
        else:
            req=urllib.request.Request(a['url'],headers={'User-Agent':'CoringaExplica/1.0 source-provenance'})
            with urllib.request.urlopen(req,timeout=90) as r:b=r.read(25*1024*1024+1)
        if len(b)>25*1024*1024 or hashlib.sha256(b).hexdigest()!=a['sha256']:raise ValueError('E448_ORIGINAL_HASH')
        dst.write_bytes(b)
    for a in src['assets']:obtain(a)
    if src.get('legend_asset'):obtain(src['legend_asset'])
    validate_source(out,src)
    write(out/'source.json',src);tl=timeline(src,sha(out/'source.json'));write(out/'timeline.json',tl)
    video=render(out,src,tl)
    proof={'schema':SCHEMA,'kind':src['kind'],'publish':False,'coverage_credit':False,'human_approval':'PENDING','semantic_approval':False,
        'source':{**row(out/'source.json',out),'url':src['source_url'],'license':src['license'],'license_url':src['license_url'],'credit':src['credit']},
        'timeline':row(out/'timeline.json',out),'render':row(out/'render.json',out),'output':{**row(video,out),'frames':src['duration_s']*FPS,'fps':FPS,'dimensions':[W,H]},
        'scope':src['scope'],'time_basis':'SOURCE_INSTANTS_NOT_REALTIME','cost_usd':0}
    write(out/'proof.json',proof);verify_package(out,proof)
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(video),'-vf','fps=1,scale=270:480,tile=4x2','-frames:v','1',str(out/'contact.jpg')],check=True)
    print('E448_PREVIEW',json.dumps(proof,ensure_ascii=False),flush=True);return proof
def send(out):
    from scripts.e445_diagnostic_delivery import deliver
    out=Path(out);p=read(out/'proof.json');verify_package(out,p)
    if os.environ.get('GITHUB_REF')!='refs/heads/chatgpt-e414-integracao-20261217':raise ValueError('E448_BRANCH')
    src=read(out/'source.json');q=p['output']
    r={'publish':False,'scope':'DIAGNOSTIC_ONLY','commercial_approval':False,'video_sha256':q['sha256'],'frames':q['frames'],'duration_s':q['frames']/FPS,'width':W,'height':H,
       'audio':False,'title':'E448 · '+src['title']+' · '+src['subtitle'],'source_tag':f"review-e448-{src['id']}-{os.environ['GITHUB_RUN_ID']}-1",
       'status':'PRIVATE_TECHNICAL_PASS_PENDING_ART'}
    receipt=deliver(out/q['path'],r,out/'delivery');print('E448_PRIVATE_RECEIPT',json.dumps(receipt,ensure_ascii=False),flush=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('out',type=Path);ap.add_argument('--spec',type=Path);ap.add_argument('--fixtures',type=Path);ap.add_argument('--send',action='store_true')
    a=ap.parse_args()
    if a.send:send(a.out)
    else:materialize(a.spec,a.out,a.fixtures)
