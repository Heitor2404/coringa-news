"""Render the authenticated named rivers through current ATLAS and certify
actual source pixels. Reuse prior geometry (not the old rendered MP4).
"""
import json,subprocess,sys
from pathlib import Path
from src.v4.formatos import plano as A,ponte_mapa_atlas as B,rio_documental_e409 as RD
from src.v4.formatos.geometria_registrada_e426 import REGISTRY,resolve
from scripts import qa_documentario_geografia_e219 as G
from scripts.qa_e409_aral_native import frame,cyan
from scripts.qa_e409_wide_source_pixels import expected,score

def run(source,store):
    r=json.loads(REGISTRY.read_text())['entries'][0]
    root=Path(store);out=root/r['key'];out.mkdir(parents=True,exist_ok=False)
    g,groups=RD.geometry(Path(source),Path('motor4/formatos/dados/mundo.topo.json'))
    pts=[p for v in groups.values() for p in v]+[RD.DESTINATION['lonlat']]
    bounds=[min(p[0] for p in pts)-.6,min(p[1] for p in pts)-.6,max(p[0] for p in pts)+.6,max(p[1] for p in pts)+.6]
    from scripts.regional_e430 import regional
    span=5.;spec={'raster':regional(bounds,'stage_atlas/ne2/source.tif')}
    ch={'title':'Rios do Mar de Aral','atlas':{'label':'Mar de Aral','lonlat':[60,45],'raster':spec['raster'],'roi':bounds}}
    p=G.mapplan(ch,span);p['rotulos']=[]
    p['documentary_map_only']=True
    p['beats'][0]['movimento']='aproxima'
    p['palco']=A.palco_dos_beats(p)
    projected=[]
    for i in range(round(span*30)):
        camera=A.camera_em(p['palco'],i/30)
        box=A.roi_tela(camera,bounds)
        projected.append(box['w'])
    print('E430_ROI',projected[0],projected[-1],p['palco'],flush=True)
    if projected[-1]<600 or projected[-1]<=projected[0]:raise ValueError('E430_SMALL_REFERENT')
    for i,name in enumerate(r['names']):
        target=(60.8,41.5) if i==0 else (66.5,43.5)
        q=min(groups[name],key=lambda v:(v[0]-target[0])**2+(v[1]-target[1])**2)
        p['rotulos'].append({'nome':name,'lonlat':q[:2],'t0':1.1+i*1.5,'t1':span,'estilo':'ponto'})
    # The source geometry is not a route to an invented shoreline. Show the
    # independently registered historical lake location as a separate pin.
    p['rotulos'].append({'nome':RD.DESTINATION['name'],'lonlat':RD.DESTINATION['lonlat'],'t0':3.4,'t1':span,'estilo':'ponto'})
    prep=B.preparar(p,0,span,out,G.PUBLIC,documentary_layout=True,river_context=source)
    clip=out/'mapa.mp4'
    subprocess.run(['npx','--no-install','remotion','render','remotion/src/index.ts','Formato',str(clip.resolve()),
       '--props='+str((out/'props_atlas_formato.json').resolve()),'--frames=0-149','--codec=h264','--crf=22','--concurrency=1','--public-dir=remotion/public','--log=error'],cwd='motor4',check=True,timeout=420)
    box=[100,350,980,1500];cam=A.camera_em(p['palco'],.2);ws=512*2**cam['zoom']
    pixq={'safe_slot':box,'center_merc':[cam['fx']+((box[0]+box[2])/2-cam['ancora'][0])/ws,cam['fy']+((box[1]+box[3])/2-cam['ancora'][1])/ws],'zoom':cam['zoom']}
    pixels=score(frame(clip,.2).crop(tuple(box)),expected(spec,pixq))
    actual=cyan(frame(clip,4.6));before=cyan(frame(clip,.2));cam=A.camera_em(p['palco'],4.6)
    lines=[]
    for name,points in groups.items():
        tested=matched=0
        for q in points[::max(1,len(points)//120)]:
            x,y=map(round,A.projetar(cam,*q[:2]))
            if not 12<x<1068 or not 12<y<1908:continue
            tested+=1
            if actual[y-7:y+8,x-7:x+8].any():matched+=1
        lines.append({'name':name,'tested':tested,'matched':matched,'ratio':matched/max(1,tested)})
    if int(actual.sum())<int(before.sum())+400:raise ValueError('E426-RIVER-NO-REVEAL')
    import numpy as np
    x,y=map(round,A.projetar(cam,*RD.DESTINATION['lonlat']))
    if not (24<x<1056 and 24<y<1896):raise ValueError('E435-DESTINATION-OFFSCREEN')
    rgb=np.asarray(frame(clip,4.6),dtype=np.int16)[y-16:y+17,x-16:x+17]
    yellow=(rgb[:,:,0]>200)&(rgb[:,:,1]>130)&(rgb[:,:,2]<120)&(rgb[:,:,0]-rgb[:,:,2]>100)
    count=int(yellow.sum())
    if count<12:raise ValueError('E435-DESTINATION-PIXELS')
    prep['destination_pixel_proof']={'source':RD.DESTINATION,'visible_at_s':4.6,'position':[x,y],'yellow_pixels':count,'video_sha256':B.sha256(clip),'props_sha256':prep['props_sha256']}
    prep['river_pixel_proof']={'video_sha256':B.sha256(clip),'props_sha256':prep['props_sha256'],'source_pixels':pixels,'line_pixels':lines,'roi_width_px':[projected[0],projected[-1]]}
    prep['geographic_obligation']={k:r[k] for k in ('case','need','facts','show')}
    proof=B.confirmar(prep,clip,out)
    n={'necessidade':'territorio','id':r['need'],'fatos':r['facts'],'mostrar':r['show']}
    delivery=resolve(n,{'case_id':r['case'],'objective':'localizacao'},store)
    if not delivery:raise ValueError('E426-RIVER-NOT-ROUTED')
    B.jwrite(out/'entrega.json',delivery)
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(clip),'-vf','fps=1,scale=270:480,tile=5x1','-frames:v','1',str(out/'contact.jpg')],check=True,timeout=45)
    print('E426_GEOMETRY '+json.dumps({'status':'PRIVATE_TECHNICAL_GEOMETRY_PASS','publish':False,'coverage_credit':False,'human_approval':'PENDING','source_pixels':pixels,'line_pixels':lines,'video_sha256':proof['video_sha256']},ensure_ascii=False),flush=True)
if __name__=='__main__':run(*sys.argv[1:])
