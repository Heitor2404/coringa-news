"""Render a private demonstration of a real, source-bound scientific animation.
No generated wavefront, interpolated geography, public posting or coverage claim.
The manifest sets the factual content and explicitly reviewed crop/window.
"""
from __future__ import annotations
import argparse, hashlib, json, math, os, subprocess, sys, tempfile, urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
ROOT=Path(__file__).resolve().parents[1]
REG=ROOT/'benchmarks/e447/tonga_phenomenon.json'
W,H,FPS=1080,1920,30
FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
BOLD='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
REF='refs/heads/chatgpt-e414-integracao-20261217'

def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(p,q):
    Path(p).write_text(json.dumps(q,indent=2,ensure_ascii=False),encoding='utf8')
def read(p):return json.loads(Path(p).read_text(encoding='utf8'))
def manifest(p=REG):
    q=read(p)
    if (q.get('schema')!='coringa.geo.phenomenon-source.e447.v1' or q.get('publish') is not False or
        q.get('coverage_credit') is not False or q.get('license')!='PD-USGov-NOAA' or
        q.get('duration_s')!=12 or q.get('fps')!=FPS or q.get('source_dimensions')!=[1920,1080] or
        not all(str(q.get(k,'')).startswith('https://') for k in ('source','source_media_url','license_source','measurement_source'))):
        raise ValueError('E447_SOURCE_CONTRACT')
    a,b=q['source_window_s']
    if not 0<=a<b or abs((b-a)/q['duration_s']-3)>1e-5:raise ValueError('E447_SOURCE_WINDOW')
    for k in ('overview_crop','detail_crop'):
        x,y,r,d=q[k]
        if not 0<=x<r<=1920 or not 0<=y<d<=1080:raise ValueError('E447_SOURCE_CROP')
    if q['measurement']['kind']!='altura máxima de crista a vale, registro maregráfico NOAA':raise ValueError('E447_MEASUREMENT_KIND')
    ctx=(ROOT/q['context_image']).resolve()
    if ROOT not in ctx.parents or sha(ctx)!=q['context_image_sha256']:raise ValueError('E447_CONTEXT_HASH')
    if q.get('context_scope')!='Localização comprovada da estação; não simula ondas nem comprova propagação isoladamente.':raise ValueError('E447_CONTEXT_SCOPE')
    return q

def source(q,path):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    if not path.exists():
        req=urllib.request.Request(q['source_media_url'],headers={'User-Agent':'CoringaExplica/1.0 source-provenance research'})
        with urllib.request.urlopen(req,timeout=90) as reply, tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
            tmp=Path(f.name)
            while chunk:=reply.read(1024*1024):f.write(chunk)
        try:
            if sha(tmp)!=q['source_media_sha256']:raise ValueError('E447_SOURCE_HASH')
            os.replace(tmp,path)
        finally:tmp.unlink(missing_ok=True)
    if sha(path)!=q['source_media_sha256']:raise ValueError('E447_SOURCE_HASH')
    return path

def ffprobe(path):
    return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)]))

def lerp(a,b,t):return a+(b-a)*t
def smooth(t):
    t=min(1,max(0,t));return t*t*(3-2*t)
def font(size,bold=False):return ImageFont.truetype(BOLD if bold else FONT,size)
def put(d,pos,s,size,color,bold=False):
    f=font(size,bold);box=d.textbbox(pos,s,font=f)
    if box[0]<0 or box[1]<0 or box[2]>W-24 or box[3]>H-24:raise ValueError('E447_TEXT_BOUNDS:'+s)
    d.text(pos,s,fill=color,font=f)
def base():
    # Intentional full-screen documentary palette, never duplicate a scientific map as background.
    im=Image.new('RGB',(W,H))
    d=ImageDraw.Draw(im)
    for y in range(H):
        t=y/H
        d.line((0,y,W,y),fill=(round(9+6*t),round(23+13*t),round(42+16*t)))
    return im
def top_label(d,s):
    put(d,(88,160),'CORINGA EXPLICA',31,(180,199,210),True)
    d.rectangle((88,220,155,227),fill=(243,205,107))
    put(d,(88,255),s[0],62,(244,245,244),True)
    put(d,(88,329),s[1],48 if len(s[1])<25 else 41,(244,245,244),True)
def footer(d):
    put(d,(88,1591),'Modelo NOAA / PMEL · tempo acelerado',35,(188,211,225),True)
    put(d,(88,1644),'Não inclui a onda de pressão atmosférica.',29,(170,195,211))
    put(d,(88,1689),'Simulação de pesquisa, não previsão oficial.',29,(170,195,211))

def render_frame(raw,q,t,background,context):
    # The crop is a camera on original simulation pixels. All wavefront motion
    # comes from the downloaded frames, not a synthesized/interpolated field.
    if t>=9.7:
        # This separate verified geographic still is a localization shot, not
        # a continuation or interpolation of the NOAA wave simulation.
        im=context.copy()
        overlay=Image.new('RGBA',(W,H));d=ImageDraw.Draw(overlay)
        for y in range(0,485):
            d.line((0,y,W,y),fill=(8,23,42,round(200*(1-y/485))))
        for y in range(770,H):
            d.line((0,y,W,y),fill=(8,23,42,round(200*min(1,(y-770)/350))))
        im=Image.alpha_composite(im.convert('RGBA'),overlay).convert('RGB')
        d=ImageDraw.Draw(im)
        top_label(d,['ATÉ A CALIFÓRNIA','15 de janeiro de 2022'])
        put(d,(88,1020),q['measurement_heading'],39,(185,211,226),True)
        put(d,(80,1074),f"{q['measurement']['value']} {q['measurement']['unit']}",154,(243,205,107),True)
        put(d,(88,1261),q['measurement_label'],37,(243,245,248))
        put(d,(88,1420),'Dados observados: NOAA / CGS',35,(188,211,225),True)
        put(d,(88,1476),'Cartografia: Natural Earth',30,(170,195,211))
        return im
    src=Image.frombytes('RGB',(1440,810),raw)
    u=smooth((t-1.7)/1.5)
    coords=[round(.75*lerp(a,b,u)) for a,b in zip(q['detail_crop'],q['overview_crop'])]
    mapimg=src.crop(coords)
    h=round(W*mapimg.height/mapimg.width)
    mapimg=mapimg.resize((W,h),Image.Resampling.BICUBIC)
    # First use almost the full screen for the visible wave origin; pull out to
    # preserve the scientific overview, including the original NOAA legend.
    y=round(lerp(432,470,u))
    im=background.copy();im.paste(mapimg,(0,y))
    d=ImageDraw.Draw(im)
    if t<2.6:top_label(d,q['intro'])
    else:top_label(d,q['overview'])
    if t>=3.35:
        d.line((88,y+h+29,992,y+h+29),fill=(78,119,153),width=2)
        put(d,(88,1251),'MEDIDO POR SENSORES OCEÂNICOS',34,(243,205,107),True)
        put(d,(88,1320),'A NOAA usou os registros DART',36,(224,235,243))
        put(d,(88,1374),'para modelar a propagação.',36,(224,235,243))
    # Crop and footer are spatially exclusive: if detail covers footer, defer
    # the qualification until a safe lower panel is visible.
    if y+h<1545:footer(d)
    else:
        # Embed attribution + method in the fixed safe upper header on close-up.
        put(d,(88,394),'Simulação NOAA · tempo acelerado',25,(180,199,210))
    return im

def render(out,src,q):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    info=ffprobe(src);v=next(s for s in info['streams'] if s['codec_type']=='video')
    if [v['width'],v['height']]!=q['source_dimensions'] or float(info['format']['duration'])<q['source_window_s'][1]:raise ValueError('E447_SOURCE_MEDIA')
    a,b=q['source_window_s'];n=q['duration_s']*FPS
    dec=subprocess.Popen(['ffmpeg','-v','error','-nostdin','-ss',str(a),'-i',str(src),'-t',str(b-a),
      '-an','-vf','fps=10,scale=1440:810','-pix_fmt','rgb24','-f','rawvideo','pipe:1'],stdout=subprocess.PIPE)
    video=out/'phenomenon.mp4'
    enc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}',
      '-r',str(FPS),'-i','pipe:0','-an','-c:v','libx264','-preset','veryfast','-crf','21','-threads','4',
      '-pix_fmt','yuv420p','-movflags','+faststart',str(video)],stdin=subprocess.PIPE)
    background=base();context=Image.open(ROOT/q['context_image']).convert('RGB');samples=[];sample_frames={0,45,90,135,180,225,290}
    size=1440*810*3
    try:
        for i in range(n):
            raw=dec.stdout.read(size)
            if len(raw)!=size:raise ValueError(f'E447_SOURCE_SHORT:{i}')
            if i in sample_frames:
                samples.append({'frame':i,'video_s':i/FPS,'source_s':a+i/10,'source_frame_sha256':hashlib.sha256(raw).hexdigest()})
            im=render_frame(raw,q,i/FPS,background,context)
            enc.stdin.write(im.tobytes())
        dec.stdout.close();enc.stdin.close()
        if dec.wait(timeout=90)!=0 or enc.wait(timeout=90)!=0:raise ValueError('E447_FFMPEG')
    finally:
        for p in (dec,enc):
            if p.poll() is None:p.kill();p.wait()
    o=ffprobe(video);vs=next(s for s in o['streams'] if s['codec_type']=='video')
    if [vs['width'],vs['height']]!=[W,H] or int(vs.get('nb_frames',0))!=n or vs['r_frame_rate']!='30/1' or len(o['streams'])!=1:
        raise ValueError('E447_OUTPUT_CONTRACT')
    if len(set(x['source_frame_sha256'] for x in samples))!=len(samples):raise ValueError('E447_SOURCE_STATIC')
    proof={'schema':'coringa.geo.phenomenon-preview.e447.v1','publish':False,'coverage_credit':False,'human_approval':'PENDING','semantic_approval':False,
           'phenomenon':q['phenomenon'],'source':q['source'],'source_media_url':q['source_media_url'],'source_media_sha256':sha(src),
           'video_sha256':sha(video),'model':q['model'],'scope':q['scope'],'license':q['license'],'license_source':q['license_source'],
           'measurement':q['measurement'],'measurement_source':q['measurement_source'],'time_basis':'SOURCE_MODEL_TIME_NOT_EVENT_VIDEO',
           'source_window_s':q['source_window_s'],'duration_s':q['duration_s'],'fps':FPS,'frames':n,'dimensions':[W,H],
           'actual_temporal_samples':samples,'wave_model_until_s':9.7,'context_image_sha256':q['context_image_sha256'],'context_parent_sha256':q['context_parent_sha256'],'context_scope':q['context_scope'],'not_measured_path':True,'cost_usd':0}
    write(out/'phenomenon-proof.json',proof)
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(video),'-vf','fps=1/2,scale=270:480,tile=3x2','-frames:v','1',str(out/'contact.jpg')],check=True)
    print('E447_PREVIEW',json.dumps(proof,ensure_ascii=False),flush=True)
    return proof

def verify(out,q):
    out=Path(out);p=read(out/'phenomenon-proof.json');video=out/'phenomenon.mp4'
    if (p.get('schema')!='coringa.geo.phenomenon-preview.e447.v1' or p.get('publish') is not False or p.get('coverage_credit') is not False
        or p.get('human_approval')!='PENDING' or p.get('semantic_approval') is not False or p.get('not_measured_path') is not True or
        p.get('time_basis')!='SOURCE_MODEL_TIME_NOT_EVENT_VIDEO' or p.get('video_sha256')!=sha(video) or
        any(p.get(k)!=q[k] for k in ('source','source_media_sha256','model','scope','license','license_source','measurement','measurement_source','duration_s','fps','source_window_s','context_image_sha256','context_parent_sha256','context_scope'))
        or p.get('wave_model_until_s')!=9.7 or p.get('frames')!=360 or p.get('dimensions')!=[W,H]):
        raise ValueError('E447_PREVIEW_RECEIPT')
    samples=p.get('actual_temporal_samples') or []
    if [s.get('frame') for s in samples]!=[0,45,90,135,180,225,290] or len(set(s.get('source_frame_sha256') for s in samples))!=7:
        raise ValueError('E447_SAMPLE_PROOF')
    for s in samples:
        if abs(s['video_s']-s['frame']/FPS)>1e-6 or abs(s['source_s']-(q['source_window_s'][0]+s['frame']/10))>1e-6:raise ValueError('E447_SAMPLE_TIME')
    return p
def send(out,q):
    if os.environ.get('GITHUB_REF')!=REF:raise ValueError('E447_PRIVATE_BRANCH')
    from scripts.e445_diagnostic_delivery import deliver
    out=Path(out);p=verify(out,q)
    row={'publish':False,'scope':'DIAGNOSTIC_ONLY','commercial_approval':False,'video_sha256':p['video_sha256'],'frames':p['frames'],
         'duration_s':p['duration_s'],'width':W,'height':H,'audio':False,'title':'E447 · tsunami de Tonga: propagação simulada pela NOAA + registro em San Diego',
         'source_tag':'review-e447-phenomenon-'+os.environ['GITHUB_RUN_ID']+'-1','status':'PRIVATE_TECHNICAL_PASS_PENDING_ART'}
    receipt=deliver(out/'phenomenon.mp4',row,out/'delivery')
    print('E447_PRIVATE_RECEIPT',json.dumps(receipt,ensure_ascii=False),flush=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('out',type=Path);ap.add_argument('--source',type=Path);ap.add_argument('--send',action='store_true')
    a=ap.parse_args();q=manifest()
    if a.send:send(a.out,q)
    else:render(a.out,source(q,a.source or a.out/'source.webm'),q)
