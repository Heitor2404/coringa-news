"""E409 native ATLAS proof for the registered commercial locators.

Use the existing planner, original fiscal, raster SHA, MapLibre renderer and
full stream verification. A failed native plan stays blocked. No alternative
renderer, no voice, no coverage credit, no origin acquisition.
"""
import json,math,os,subprocess,sys
from pathlib import Path
from src.v4.formatos import plano as A, ponte_mapa_atlas as B, direcao_eventos as D
from scripts import qa_documentario_geografia_e219 as G, qa_e409_localizadores as L
REG=Path('benchmarks/e409/localizadores_comerciais_20261214.json')
OUT=Path('stage_documental/e409-native-commercial')
SPAN=5.0

def plan(spec):
    meta=A.raster_info(spec['raster'])
    west,south,east,north=meta['bbox']
    pts=[{**x,'lon':L.unwrap(x['lon'],west,east)} for x in spec['points']]
    if not pts or any(not x['source'].startswith('https://') for x in pts):raise ValueError('E409-GEO-SOURCE')
    xs=[x['lon'] for x in pts];ys=[x['lat'] for x in pts]
    # ROI is an editorial viewport around the sourced points, not a claimed
    # historical shoreline, route, facility boundary or event footprint.
    errors=[]
    for margin in (4.,2.,1.,.5,.2):
        roi=[min(xs)-margin,min(ys)-margin,max(xs)+margin,max(ys)+margin]
        if not A.cobre(meta,roi):continue
        label=pts[0]['name']
        ch={'title':label,'atlas':{'label':label,'lonlat':[xs[0],ys[0]],'raster':spec['raster'],'roi':roi}}
        try:
            p=G.mapplan(ch,SPAN)
            p['rotulos']=[{'nome':x['name'],'lonlat':[x['lon'],x['lat']],
                          't0':2.1+i*.45,'t1':SPAN,'estilo':'ponto'} for i,x in enumerate(pts)]
            # Prefer native smooth zoom only where the whole raster and ROI
            # survive the original fiscal; otherwise the fixed native map
            # can still reveal new geographic information.
            try:
                p,cam=D.aproximacao_geografica(p,zoom_desejado=.45)
                mode='NATIVE_ZOOM'
            except ValueError:
                mode='NATIVE_FIXED_REVEAL'
            proof=B.verificar_plano(p,0,SPAN)
            for i in range(int(SPAN*30)):
                c=A.camera_em(p['palco'],i/30)
                if not A.cobre(meta,A.tela_lonlat(c)) or c['zoom']>meta['nitido_ate']+1e-6:raise ValueError('E409-NATIVE-FRAME-BASE')
                for j,x in enumerate(pts):
                    if i/30<p['rotulos'][j]['t0']:continue
                    px,py=A.projetar(c,x['lon'],x['lat'])
                    if not 48<=px<=1032 or not 48<=py<=1872:raise ValueError('E409-NATIVE-POINT-OFFSCREEN')
            return ch,p,{'mode':mode,'roi':roi,'raster_sha256':meta['sha256'],'fiscal':proof,'points':pts}
        except (ValueError,KeyError,TypeError) as exc:errors.append(str(exc)[:190])
    raise ValueError('E409-NATIVE-PREFLIGHT: '+str(errors[-2:]))

def main():
    if os.environ.get('GITHUB_REF')!='refs/heads/chatgpt-e409-integracao-20261214':raise ValueError('E409-BRANCH')
    q=json.loads(REG.read_text())
    if q.get('publish') is not False or q.get('coverage_credit') is not False:raise ValueError('E409-SCOPE')
    OUT.mkdir(parents=True,exist_ok=True)
    rows=[];failures=[]
    for spec in q['cases']:
        dest=OUT/spec['id'];dest.mkdir(exist_ok=True)
        try:
            brief=json.loads(Path('benchmarks/e409',spec['case']+'_brief.json').read_text())['caso']
            n=next(x for x in brief['necessidades'] if x['id']==spec['need'])
            if n['necessidade']!='territorio':raise ValueError('E409-NATIVE-NEED')
            ch,p,receipt=plan(spec)
            B.jwrite(dest/'planning.json',{'publish':False,'coverage_credit':False,'case':spec['case'],'need':spec['need'],'plan':p,'receipt':receipt})
            print('E409 NATIVE PREFLIGHT '+json.dumps({'id':spec['id'],'mode':receipt['mode'],'roi':receipt['roi']},ensure_ascii=True),flush=True)
            old=G.MAP;G.MAP=dest
            try:clip,proof=G.mapclip(ch,SPAN,plano_resolvido=p,documentary_layout=True)
            finally:G.MAP=old
            v=json.loads(proof.read_text())
            if v.get('renderer')!='ATLAS/Formato/PalcoMapa/MapLibre' or v.get('video_sha256')!=B.sha256(clip) or v.get('quadros_decodificados')!=150 or v.get('editorial_title_baked') is not False:raise ValueError('E409-NATIVE-PROOF')
            subprocess.run(['ffmpeg','-v','error','-y','-i',str(clip),'-vf','fps=1,scale=270:480,tile=5x1','-frames:v','1',str(dest/'contact.jpg')],check=True,timeout=30)
            row={'id':spec['id'],'status':'NATIVE_RENDER_TECHNICAL_PASS','mode':receipt['mode'],'frames':150,'dimensions':[1080,1920],'video_sha256':v['video_sha256'],'visual_approval':'PENDING','publish':False,'coverage_credit':False}
            rows.append(row);print('E409 NATIVE COMMERCIAL '+json.dumps(row),flush=True)
        except (ValueError,RuntimeError,OSError,KeyError,StopIteration,TypeError,subprocess.SubprocessError) as exc:
            for name in ('mapa.mp4','comprovante_atlas.json','contact.jpg'):(dest/name).unlink(missing_ok=True)
            row={'id':spec['id'],'status':'BLOCKED','reason':str(exc)[:350],'publish':False,'coverage_credit':False}
            failures.append(row);print('E409 NATIVE BLOCK '+json.dumps(row),flush=True)
        B.jwrite(OUT/'summary.json',{'publish':False,'coverage_credit':False,'authorizes_production':False,'proofs':rows,'failures':failures})
    if failures:raise SystemExit(1)
if __name__=='__main__':main()
