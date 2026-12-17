"""Vertical camera on reviewed external vector layers. Requires Inkscape and pycairo."""
import json,hashlib,math,sys,subprocess,tempfile
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
FPS=30
# Centreline in the source illustration's coordinates, not real-world geography.
PIPE=[(-215,568),(-184,615),(-21,615),(104,811),(266,811),(266,873),(270,890),(279,899),(300,904),(375,898),(519,883),(530,850),(601,850)]
SHA=['2c6de1e92205c54ff6893311f62735d54c0daaee0d73e3a002f1eddc54d48b14','f8d2801eb195a093e7f22bd3fa45d95102ffc0df42743773a67a695e93623d80']


def source(folder,mode):
    if mode not in (1,2):raise ValueError('E432_MODE')
    name=f'Pumped_Storage_Hydroelectric_Power_Plant_0{mode}-ja.svg'
    receipt=json.loads((ROOT/'benchmarks/e432'/(name+'.json')).read_text())
    data=(Path(folder) if Path(folder).is_file() else Path(folder)/name).read_bytes()
    if (hashlib.sha256(data).hexdigest()!=SHA[mode-1] or receipt['sha256']!=SHA[mode-1]
        or receipt['license']!='https://creativecommons.org/licenses/by/4.0/' or receipt['author']!='Σ64'):
        raise ValueError('E432_BINDING')
    root=ET.fromstring(data)
    # The source has outlined Japanese lettering. Keep only inspected terrain,
    # water, electrical equipment and reversible turbine layers.
    keep=(*range(1,41),*range(51,59)) if mode==1 else (*range(39),*range(49,57))
    layers=list(root)
    root[:]=[layers[i] for i in keep]
    palette={'#E9F9FF':'#A4D1DF','#0013B3':'#152C49','#6FB8EF':'#008FC4',
             '#66CC33':'#24564F','#4D9926':'#204851','#DBDBDB':'#B0C0C1',
             '#000000':'#081F2C','#FFFF00':'#FFD21F','#FFFF96':'#FFF4AF'}
    for node in root.iter():
        for k,v in node.attrib.items():
            if k in ('stroke','fill'):node.set(k,palette.get(v,v))
            if k=='style':
                for x,y in palette.items():v=v.replace(x,y)
                node.set(k,v)
    ET.register_namespace('','http://www.w3.org/2000/svg')
    return root,receipt


def point(points,d):
    for a,b in zip(points,points[1:]):
        length=math.dist(a,b)
        if d<=length:
            dx,dy=b[0]-a[0],b[1]-a[1]
            return a[0]+d/length*dx,a[1]+d/length*dy,math.atan2(dy,dx)
        d-=length
    return *points[-1],0.


def render(folder,out,mode,span=5.6):
    try:import cairo
    except ImportError:import cairocffi as cairo
    root,receipt=source(folder,mode)
    with tempfile.TemporaryDirectory() as work:
        svg=Path(work)/'layer.svg';png=Path(work)/'layer.png'
        ET.ElementTree(root).write(svg,encoding='utf-8')
        import shutil
        if shutil.which('inkscape'):
            subprocess.run(['inkscape',str(svg),'-w','4200','-o',str(png)],check=True,timeout=40)
        else:
            import cairosvg
            cairosvg.svg2png(url=str(svg),write_to=str(png),output_width=4200,output_height=2800)
        bg=cairo.ImageSurface.create_from_png(str(png))
    points=PIPE if mode==1 else [(x-2.859,y-.835) for x,y in reversed(PIPE)]
    total=sum(math.dist(a,b) for a,b in zip(points,points[1:]))
    frames=round(FPS*span)
    changes='Adaptação vertical, cores, movimento e realce do fluxo. Esquema sem escala.'
    proc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgra','-s','1080x1920','-r','30','-i','-',
        '-c:v','libx264','-threads','4','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-vf','setsar=1',
        '-metadata','comment='+receipt['author']+' • '+receipt['page']+' • '+receipt['license']+' • '+changes,'-movflags','+faststart',str(out)],stdin=subprocess.PIPE)
    surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,1080,1920)
    try:
        for i in range(frames):
            t=i/FPS;u=i/(frames-1);smooth=u*u*(3-2*u)
            pos=(smooth if mode==1 else 1-smooth)
            # Follow the two reservoirs through the machine with a continuous lens.
            zoom=2.86+.75*math.sin(math.pi*u)**2
            cx=-126+650*pos;cy=642+94*pos
            cx=max(-324.5+540/zoom,min(725.5-540/zoom,cx))
            cy=max(300.5+960/zoom,min(1000.5-960/zoom,cy))
            c=cairo.Context(surface);c.set_source_rgb(.04,.12,.18);c.paint()
            c.translate(540,960);c.scale(zoom,zoom);c.translate(-cx,-cy)
            c.save();c.translate(-324.5,300.5);c.scale(.25,.25);c.set_source_surface(bg);c.paint();c.restore()
            for j in range(15):
                x,y,theta=point(points,(j*total/15+t*96)%total)
                if 226<x<310 and y<847:continue
                c.save();c.translate(x,y);c.rotate(theta)
                c.move_to(-6,-6);c.line_to(2,0);c.line_to(-6,6)
                c.set_line_join(cairo.LINE_JOIN_ROUND);c.set_line_cap(cairo.LINE_CAP_ROUND)
                c.set_source_rgba(.02,.19,.29,.7);c.set_line_width(5.4);c.stroke_preserve()
                c.set_source_rgb(.89,1,1);c.set_line_width(3);c.stroke();c.restore()
            surface.flush();proc.stdin.write(surface.get_data())
    finally:
        proc.stdin.close()
        if proc.wait(timeout=90):raise ValueError('E432_ENCODING')
    from scripts.media_contract_e418 import verify
    proof=verify(out,frames)
    result={**receipt,'changes':changes,'media':proof,'mode':mode,'animation':'direction_only',
            'human_approval':'PENDING','semantic_approval':'PENDING','publish':False,'coverage_credit':False}
    Path(out).with_suffix('.json').write_text(json.dumps(result,indent=2,ensure_ascii=False))


if __name__=='__main__':
    render(sys.argv[1],Path(sys.argv[2]),int(sys.argv[3]))


def candidate(mode):
    name=f'Pumped_Storage_Hydroelectric_Power_Plant_0{mode}-ja.svg'
    r=json.loads((ROOT/'benchmarks/e432'/(name+'.json')).read_text())
    if mode not in (1,2) or r['sha256']!=SHA[mode-1] or r['author']!='Σ64' or r['license']!='https://creativecommons.org/licenses/by/4.0/':
        raise ValueError('E432_CATALOG')
    return dict(fonte='commons_vector',source_id='svg-'+r['sha256'],pagina=r['page'],url=r['source'],
        autor_integral=r['author'],credito='Σ64 · CC BY 4.0 · adaptação',licenca='CC BY 4.0',
        licenca_url=r['license'],restricoes='',natureza_preliminar='REPRESENTACAO_DECLARADA',
        direitos='DECLARACAO_INDIVIDUAL_PENDENTE_AUDITORIA',mode=mode,sha256=r['sha256'])


def discover(need,unit):
    from src.v4.formatos.escala_cartografica_e409 import norm
    import re
    context=norm(' '.join(str(x or '') for x in (need.get('sujeito'),need.get('mostrar'),unit.get('text'))))
    if not (re.search(r'reversivel|pumped storage|usina de bombeamento',context) or ('reservatorio superior' in context and 'agua' in context and 'hidraulic' in context) or ('reservatorio inferior' in context and 'superior' in context and 'bomba' in context)):return []
    action=norm(unit.get('text',''))
    down=bool(re.search(r'geracao|desc[eir]|turbina|downhill',action))
    up=bool(re.search(r'bombe|bomba|recarreg|elevar|pump',action))
    if down==up:return []
    return [candidate(2 if up else 1)]


def adapt_vector(original,dest,c):
    import shutil
    from scripts.media_contract_e418 import digest
    if c!=candidate(c['mode']) or digest(original)!=c['sha256']:raise ValueError('E432_ORIGINAL')
    cache=original.parent/('portrait-'+digest(__file__)[:16]+'.mp4')
    proof=cache.with_suffix('.json')
    if not (cache.is_file() and proof.is_file() and json.loads(proof.read_text())['media']['video_sha256']==digest(cache)):
        render(original,cache,c['mode'])
    shutil.copyfile(cache,dest)
    q=verify_portrait(dest,c,proof)
    if q['sha256']!=json.loads(proof.read_text())['media']['video_sha256']:raise ValueError('E432_RENDER_BINDING')
    return 168,q


def verify_portrait(dest,c,proof):
    """An inspected full-frame drawing has different geometry from a black-padded clip."""
    import numpy as np
    from scripts.media_contract_e418 import verify
    from src.v4.formatos import fiscal_progressao as FP
    report=proof if isinstance(proof,dict) else json.loads(Path(proof).read_text())
    actual=verify(dest,168)
    if (c!=candidate(c['mode']) or report['sha256']!=c['sha256'] or report['mode']!=c['mode']
        or report['media']['video_sha256']!=actual['video_sha256'] or report['coverage_credit'] is not False
        or report['publish'] is not False):raise ValueError('E432_PORTRAIT_SOURCE')
    raw=subprocess.check_output(['ffmpeg','-v','error','-xerror','-i',str(dest),'-vf','scale=270:480,format=rgb24','-f','rawvideo','-'],timeout=90)
    a=np.frombuffer(raw,np.uint8).reshape(168,480,270,3)
    lit=a.max(axis=3)>38
    if min(float(lit[:,i:j].mean(axis=(1,2)).min()) for i,j in [(0,110),(114,336),(340,480)])<.95:
        raise ValueError('E432_EMPTY_OR_BARS')
    stage=a[:,114:336].astype(np.int16)
    if float((np.abs(np.diff(stage,axis=0)).max(axis=3)>15).any(axis=0).mean())<.01:
        raise ValueError('E432_NO_MOVEMENT')
    motion=FP.diagnosticar_nativo(dest,168/30)
    if motion.get('status')=='REVISAR_CENA_QUASE_ESTATICA':raise ValueError('E432_STATIC')
    return {'sha256':actual['video_sha256'],'media':actual,'motion':motion,'publish':False,
            'source_sha256':c['sha256'],'layout':'FULL_FRAME_VECTOR','coverage_credit':False,'vector_receipt':report}

# Full-frame vectors are a distinct source class, not old native graphics
# or padded clips. A proof identifies its actual source, renderer and bytes.
def vector_binding(entry):
    ext=entry.get('external_origin') or {}
    proof=entry.get('vector_receipt')
    if not isinstance(proof,dict):raise ValueError('E437_VECTOR_RECEIPT')
    mode=proof.get('mode')
    if mode not in (1,2):raise ValueError('E437_VECTOR_MODE')
    c=candidate(mode)
    media=proof.get('media') or {}
    if (entry.get('clean_layout')!='E402_REFERENCE_NATIVE_PRIVATE'
        or entry.get('external_source_rect_1080') is not None
        or ext.get('original_sha256')!=c['sha256'] or ext.get('url')!=c['url']
        or ext.get('page')!=c['pagina'] or entry.get('source')!=c['pagina']
        or ext.get('author')!=c['autor_integral'] or ext.get('license')!=c['licenca']
        or ext.get('license_url')!=c['licenca_url'] or ext.get('rights_status')!='PENDING_INDIVIDUAL_AUDIT'
        or proof.get('sha256')!=c['sha256'] or proof.get('author')!=c['autor_integral']
        or proof.get('page')!=c['pagina'] or proof.get('source')!=c['url']
        or proof.get('license')!=c['licenca_url']
        or proof.get('publish') is not False or proof.get('coverage_credit') is not False
        or proof.get('human_approval')!='PENDING' or proof.get('semantic_approval')!='PENDING'
        or proof.get('animation')!='direction_only'
        or media.get('video_sha256')!=entry.get('reference_sha256')
        or media.get('frames')!=entry.get('frames') or media.get('frames')!=168
        or media.get('width')!=1080 or media.get('height')!=1920 or media.get('fps')!=30
        or media.get('pts_contiguous') is not True or media.get('audio_streams')!=0):
        raise ValueError('E437_VECTOR_BINDING')
    return c

def revalidate_vector(video,entry):
    c=vector_binding(entry)
    return verify_portrait(video,c,entry['vector_receipt'])
