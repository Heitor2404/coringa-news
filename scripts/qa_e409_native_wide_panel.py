"""Private native wide-map viewport proof. Not a canonical receipt or coverage."""
import json, math, os, shutil, subprocess
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageStat
from src.v4.formatos import plano as A, ponte_mapa_atlas as B, atlas_ref
from src.v4.formatos.qa_area_segura import carregar
from scripts.qa_e409_wide_map import evaluate
from scripts.qa_e409_localizadores import unwrap

OUT=Path('stage_documental/e409-wide-native')
REG=Path('benchmarks/e409/localizadores_comerciais_20261214.json')
PUBLIC=Path('motor4/remotion/public/_formato/raster')
SPAN=5
def lat(y):
    return math.degrees(math.atan(math.sinh(math.pi*(1-2*y))))

def prepare(spec, dest):
    geo=A.RAIZ/'motor4/formatos/dados/mundo.topo.json'
    g=json.loads(geo.read_text())
    if 'Natural Earth' not in ' '.join(g.get('meta',{}).get('atribuicao',[])):
        raise ValueError('E409-WIDE-GEO')
    m=A.raster_info(spec['raster'])
    src=A.RASTER_DIR/(m.get('arquivo') or spec['raster']+'.jpg')
    ds=atlas_ref.datasets().get(m.get('dataset'),{})
    if not ds.get('uso_comercial') or not m.get('atribuicao') or B.sha256(src)!=m['sha256']:
        raise ValueError('E409-WIDE-LICENSE-SHA')
    q=evaluate(spec,carregar())
    if not q['panel_possible'] or q['legacy_possible'] or q['raster_sha256']!=m['sha256']:
        raise ValueError('E409-WIDE-GEOMETRY')
    l,t,r,b=q['safe_slot'];cx,cy=q['center_merc'];z=q['zoom'];ws=512*2**z
    bounds=[(cx-(r-l)/2/ws)*360-180,lat(cy+(b-t)/2/ws),
            (cx+(r-l)/2/ws)*360-180,lat(cy-(b-t)/2/ws)]
    if not A.cobre(m,bounds) or z>m['nitido_ate']:
        raise ValueError('E409-WIDE-BASE')
    points=[]
    for i,p in enumerate(spec['points']):
        if not p['source'].startswith('https://'):raise ValueError('E409-WIDE-SOURCE')
        x=unwrap(p['lon'],m['bbox'][0],m['bbox'][2])
        mx,my=A.merc(x,p['lat'])
        px,py=(l+r)/2+(mx-cx)*ws,(t+b)/2+(my-cy)*ws
        if not (l+47<=px<=r-47 and t+47<=py<=b-47):raise ValueError('E409-WIDE-PIN')
        points.append({'nome':p['name'],'lonlat':[x,p['lat']],'t0':.6+i*.7,'t1':SPAN+.3,'estilo':'ponto'})
    p={'formato':'atlas','canal':'coringa','duracao':SPAN,'beats':[],
       'palco':[{'t':0,'tipo':'mapa','veu':'nenhum','camera':{'centro':[cx*360-180,lat(cy)],'zoom':z}}],
       'rasters':[{'nome':spec['raster']}],'rotulos':points,'rotas':[],'destaques':[]}
    props=A.props(p,A.tokens_canal(A.canal('coringa')),g,{})
    props=B.layout_documental_privado(props)
    props['e409_wide_panel']={'box':q['safe_slot']}
    # Native renderer keeps its actual raster, credits and projection.
    # This different viewport does NOT get the original full-height fiscal receipt.
    PUBLIC.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(src,PUBLIC/src.name)
    if B.sha256(PUBLIC/src.name)!=m['sha256']:raise ValueError('E409-WIDE-COPY')
    B.jwrite(dest/'props.json',props)
    return q

def verify(clip,q,dest):
    d=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries',
      'stream=codec_type,width,height,r_frame_rate,nb_frames:format=duration','-of','json',str(clip)],text=True))
    v=d['streams'][0]
    if len(d['streams'])!=1 or v['codec_type']!='video' or (v['width'],v['height'],v['r_frame_rate'],int(v.get('nb_frames',0)))!=(1080,1920,'30/1',150) or abs(float(d['format']['duration'])-5)>.07:
        raise ValueError('E409-WIDE-MP4')
    dec=subprocess.check_output(['ffmpeg','-v','error','-xerror','-i',str(clip),'-map','0:v:0',
      '-progress','pipe:1','-nostats','-f','null','-'],text=True,timeout=90)
    if int([x.split('=')[1] for x in dec.splitlines() if x.startswith('frame=')][-1])!=150:
        raise ValueError('E409-WIDE-DECODE')
    l,t,r,b=q['safe_slot'];checks=[]
    for sec in (.2,1.5,3,4.7):
        raw=subprocess.check_output(['ffmpeg','-v','error','-ss',str(sec),'-i',str(clip),'-frames:v','1','-f','image2pipe','-vcodec','png','pipe:1'],timeout=30)
        im=Image.open(BytesIO(raw)).convert('RGB').crop((l,t,r,b)).convert('L')
        stats=ImageStat.Stat(im)
        if stats.mean[0]<10 or stats.stddev[0]<3:raise ValueError('E409-WIDE-RASTER-PIXELS')
        checks.append({'t':sec,'mean':round(stats.mean[0],2),'std':round(stats.stddev[0],2)})
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(clip),'-vf','fps=1,scale=270:480,tile=5x1','-frames:v','1',str(dest/'contact.jpg')],check=True,timeout=30)
    return {'sha256':B.sha256(clip),'frames':150,'dimensions':[1080,1920],'pixel_samples':checks}

def main():
    if os.environ.get('GITHUB_REF')!='refs/heads/chatgpt-e409-integracao-20261214':
        raise ValueError('E409-WIDE-BRANCH')
    reg=json.loads(REG.read_text())
    if reg.get('publish') is not False or reg.get('coverage_credit') is not False:
        raise ValueError('E409-WIDE-SCOPE')
    OUT.mkdir(parents=True,exist_ok=True)
    rows=[]
    for s in reg['cases']:
        if len(s['points'])<2:continue
        dest=OUT/s['id'];dest.mkdir(exist_ok=True);clip=dest/'mapa.mp4'
        try:
            q=prepare(s,dest)
            from scripts.qa_e409_wide_source_pixels import expected, score
            from src.v4.formatos.raster_antimeridiano_e409 import subdividir
            props=json.loads((dest/'props.json').read_text())
            props['rasters'],tiles=subdividir(props['rasters'][0],PUBLIC)
            B.jwrite(dest/'props.json',props)
            subprocess.run(['npx','--no-install','remotion','render','remotion/src/index.ts','Formato',
                str(clip.resolve()),'--props='+str((dest/'props.json').resolve()),
                '--frames=0-149','--codec=h264','--crf=22','--concurrency=1',
                '--public-dir=remotion/public','--log=error'],cwd='motor4',check=True,timeout=420)
            proof=verify(clip,q,dest)
            raw=subprocess.check_output(['ffmpeg','-v','error','-ss','0.2','-i',str(clip),'-frames:v','1','-f','image2pipe','-vcodec','png','pipe:1'],timeout=30)
            actual=Image.open(BytesIO(raw)).convert('RGB').crop(tuple(q['safe_slot']))
            pixels=score(actual,expected(s,q))
            if not pixels['pass']:raise ValueError('E409-WIDE-SOURCE-PIXELS: '+str(pixels))
            row={'id':s['id'],'status':'PRIVATE_PANEL_TECHNICAL_PROOF','geometry':q,
                 'source_pixels':pixels,'raster_tiles':tiles,**proof}
        except (ValueError,RuntimeError,OSError,KeyError,IndexError,subprocess.SubprocessError) as exc:
            clip.unlink(missing_ok=True)
            row={'id':s['id'],'status':'BLOCKED','reason':str(exc)[:400]}
        rows.append(row)
        print('E409 WIDE NATIVE '+json.dumps(row),flush=True)
        B.jwrite(OUT/'summary.json',{'renderer':'ATLAS/Formato/PalcoMapa/MapLibre','publish':False,
           'coverage_credit':False,'canonical_receipt':False,'human_approval':'PENDING','proofs':rows})
    if len(rows)!=2 or any(x['status']=='BLOCKED' for x in rows):raise SystemExit(1)
if __name__=='__main__':main()
