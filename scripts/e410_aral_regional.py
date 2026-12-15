"""E410: regional geographic labels from sourced points, verified native Atlas.

Use the existing MapLibre renderer, source raster checks, full decode and
canonical map receipt. Country points are independently checked against
the bundled Natural Earth polygons. No current shoreline or dam footprint
is inferred. The pipeline may admit these only for their exact territory need.
"""
import json,math,subprocess
from pathlib import Path
from PIL import Image
from io import BytesIO
from src.v4.formatos import plano as A, ponte_mapa_atlas as B
from scripts import qa_documentario_geografia_e219 as G
from scripts.qa_e409_native_commercial import plan
from scripts.qa_e409_wide_source_pixels import expected,score
from scripts.e409_integrated_portfolio import validate_checkpoint,bind,run

OUT=Path('stage_atlas/e410-aral-regional')
REG=Path('benchmarks/e409/aral_regional_locators_e410.json')
def read(p):return json.loads(Path(p).read_text())
def country_contains(name,lon,lat,topo):
    g=next(x for x in topo['objects']['paises']['geometries'] if x['properties']['name']==name)
    tr=topo.get('transform')
    def arc(i):
        a=topo['arcs'][i if i>=0 else ~i]
        if tr:
            coords=[];x=y=0
            for dx,dy in a:
                x+=dx;y+=dy
                coords.append((x*tr['scale'][0]+tr['translate'][0],y*tr['scale'][1]+tr['translate'][1]))
        else:coords=a
        return coords if i>=0 else coords[::-1]
    def ring(indices):
        points=[p for i in indices for p in arc(i)]
        inside=False
        for (x,y),(u,v) in zip(points,points[1:]+points[:1]):
            if (y>lat)!=(v>lat) and lon<(u-x)*(lat-y)/(v-y)+x:inside=not inside
        return inside
    polygons=g['arcs'] if g['type']=='MultiPolygon' else [g['arcs']]
    return any(ring(p[0]) and not any(ring(hole) for hole in p[1:]) for p in polygons)

def main():
    reg=read(REG)
    if reg['publish'] is not False or reg['coverage_credit'] is not False:raise ValueError('E410-REGIONAL-SCOPE')
    geo=read('motor4/formatos/dados/mundo.topo.json')['topo']
    case=read('benchmarks/e409/mar_de_aral_brief.json')['caso']
    OUT.mkdir(parents=True,exist_ok=True);packet={'atlas':{}};rows=[]
    saved=read(OUT/'entregas_verificadas.json') if (OUT/'entregas_verificadas.json').is_file() else {'atlas':{}}
    for spec in reg['cases']:
        dest=OUT/spec['id'];dest.mkdir(exist_ok=True)
        try:
            n=next(n for n in case['necessidades'] if n['id']==spec['need'])
            if n['necessidade']!='territorio':raise ValueError('E410-REGIONAL-NEED')
            cached=saved['atlas'].get(n['id'])
            if n['id']=='n2_1' and cached:
                if cached['expected_sha256']!='957d62c2abda644eeb69059a94b1fc278c989e41c1c70fc9983511a9c3a17a62' or cached['fatos']!=n['fatos'] or cached['mostrar']!=n['mostrar'] or B.validar_comprovante(cached):
                    raise ValueError('E410-REGIONAL-REUSE-SHA')
                ctx=read(dest/'geographic_context.json')
                if ctx['spec']!=spec or ctx['source_pixels']['pass'] is not True:raise ValueError('E410-REGIONAL-REUSE-CONTEXT')
                packet['atlas'][n['id']]=cached
                rows.append({'need':n['id'],'status':'PRIVATE_PLANNING_CANDIDATE','reused':True,'sha256':cached['expected_sha256'],'duration_s':5,'source_pixels':ctx['source_pixels']})
                print('E410 REGIONAL REUSE '+json.dumps(rows[-1]),flush=True)
                continue
            for p in spec['points']:
                if p.get('country') and not country_contains(p['country'],p['lon'],p['lat'],geo):raise ValueError('E410-COUNTRY-POINT '+p['name'])
            ch,atlas,geo_receipt=plan(spec)
            old=G.MAP;G.MAP=dest
            try:clip,proof=G.mapclip(ch,5.,plano_resolvido=atlas,documentary_layout=True)
            finally:G.MAP=old
            receipt=read(proof);cam=A.camera_em(atlas['palco'],.2);ws=512*2**cam['zoom'];box=[160,500,920,1420]
            q={'safe_slot':box,'center_merc':[cam['fx']+((box[0]+box[2])/2-cam['ancora'][0])/ws,cam['fy']+((box[1]+box[3])/2-cam['ancora'][1])/ws],'zoom':cam['zoom']}
            raw=subprocess.check_output(['ffmpeg','-v','error','-ss','0.2','-i',str(clip),'-frames:v','1','-f','image2pipe','-vcodec','png','pipe:1'],timeout=30)
            pix=score(Image.open(BytesIO(raw)).convert('RGB').crop(tuple(box)),expected(spec,q))
            if not pix['pass'] or receipt['quadros_decodificados']!=150:raise ValueError('E410-REGIONAL-PIXELS '+str(pix))
            # Label geometry and provenance remain in the sidecar, not in a
            # claim that a historic background shows the present-day lake.
            B.jwrite(dest/'geographic_context.json',{'spec':spec,'plan':atlas,'source_pixels':pix,'scope':reg['scope'],'publish':False,'coverage_credit':False})
            media={'local_source':str(clip),'atlas_proof':str(proof),'expected_sha256':receipt['video_sha256'],'necessidade_id':n['id'],'fatos':n['fatos'],'mostrar':n['mostrar'],'origem':'CURADORIA_GEOGRAFICA_VERIFICADA','intencao':'localizar'}
            if B.validar_comprovante(media):raise ValueError('E410-REGIONAL-RECEIPT')
            packet['atlas'][n['id']]=media
            rows.append({'need':n['id'],'status':'PRIVATE_PLANNING_CANDIDATE','source_pixels':pix,'sha256':receipt['video_sha256'],'duration_s':5})
            subprocess.run(['ffmpeg','-v','error','-y','-i',str(clip),'-vf','fps=1,scale=270:480,tile=5x1','-frames:v','1',str(dest/'contact.jpg')],check=True,timeout=30)
        except (ValueError,RuntimeError,KeyError,TypeError,OSError,StopIteration,subprocess.SubprocessError) as exc:
            rows.append({'need':spec['need'],'status':'BLOCKED','reason':str(exc)[:400]})
        B.jwrite(OUT/'entregas_verificadas.json',packet)
        B.jwrite(OUT/'summary.json',{'proofs':rows,'publish':False,'coverage_credit':False,'human_approval':'PENDING'})
        print('E410 REGIONAL '+json.dumps(rows[-1],ensure_ascii=False),flush=True)
    root=Path('stage_documental/dirigida-mar_de_aral')
    report=read(root/'revisao.json');checkpoint=validate_checkpoint(report,root)
    river=read('stage_atlas/e409-aral-rivers/entregas_verificadas.json')
    all_packets={'atlas':{**river['atlas'],**packet['atlas']}}
    old,rejected_old=bind(report,{'atlas':{**river['atlas'],**{k:v for k,v in packet['atlas'].items() if k=='n2_1'}}});new,rejected=bind(report,all_packets)
    result={'checkpoint':checkpoint,'before':run(report,old),'after':run(report,new),'accepted':list(new),'rejected':rejected,
        'publish':False,'coverage_credit':False,'human_approval':'PENDING'}
    B.jwrite(OUT/'planning.json',result)
    print('E410 REGIONAL PLANNING '+json.dumps(result,ensure_ascii=False),flush=True)
    if len(packet['atlas'])!=2 or rejected:raise SystemExit(1)
if __name__=='__main__':main()
