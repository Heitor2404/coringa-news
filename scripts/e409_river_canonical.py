"""Reconstruct the approved river proof's exact props before canonical receipt.
No render and no media acquisition. The original bridge's fiscal stays active.
"""
import json,shutil
from pathlib import Path
from src.v4.formatos import ponte_mapa_atlas as B
from scripts import qa_documentario_geografia_e219 as G
from scripts.qa_e409_aral_native import geometry,ROOT
from scripts.qa_e409_native_wide_panel import verify

OUT=Path('stage_atlas/e409-aral-rivers')
PREV=Path('stage_documental/e409-aral-native')
EXPECTED_VIDEO='09a92a5821327ea2955e27e3b9bcaaba07cc01fbdbf0f302c5c5017ab348f68a'
def read(p):return json.loads(p.read_text())

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    g,groups=geometry()
    pts=[p for v in groups.values() for p in v]
    bounds=[min(p[0] for p in pts)-.6,min(p[1] for p in pts)-.6,max(p[0] for p in pts)+.6,max(p[1] for p in pts)+.6]
    span=5.
    ch={'title':'Rios do Mar de Aral','atlas':{'label':'Mar de Aral','lonlat':[60,45],'raster':'ne2_mundo','roi':bounds}}
    p=G.mapplan(ch,span);p['rotulos']=[]
    for i,name in enumerate(('Amu Dária','Sir Dária')):
        target=(60.8,41.5) if i==0 else (66.5,43.5)
        q=min(groups[name],key=lambda v:(v[0]-target[0])**2+(v[1]-target[1])**2)
        p['rotulos'].append({'nome':name,'lonlat':q[:2],'t0':1.1+i*1.5,'t1':span,'estilo':'ponto'})
    prep=B.preparar(p,0,span,OUT,G.PUBLIC,documentary_layout=True,river_context=ROOT)
    original=PREV/'river_props.json'
    if B.sha256(original)!=prep['props_sha256']:raise ValueError('E409-RIVER-PROPS-REPRODUCTION')
    clip=PREV/'rivers.mp4';summary=read(PREV/'summary.json')
    if summary.get('status')!='PRIVATE_NATIVE_RIVER_PROOF' or summary.get('sha256')!=EXPECTED_VIDEO or B.sha256(clip)!=EXPECTED_VIDEO or summary.get('source_sha256')!=prep['river_context']['source_sha256']:
        raise ValueError('E409-RIVER-REUSE-SHA')
    # Reproduce the proof from the actual preserved MP4, not only its summary.
    from scripts.qa_e409_aral_native import frame,cyan
    from scripts.qa_e409_wide_source_pixels import expected,score
    from src.v4.formatos import plano as A
    box=[100,350,980,1500];cam=A.camera_em(p['palco'],.2);ws=512*2**cam['zoom']
    pixq={'safe_slot':box,'center_merc':[cam['fx']+((box[0]+box[2])/2-cam['ancora'][0])/ws,cam['fy']+((box[1]+box[3])/2-cam['ancora'][1])/ws],'zoom':cam['zoom']}
    source=score(frame(clip,.2).crop(tuple(box)),expected({'raster':'ne2_mundo'},pixq))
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
    if int(actual.sum())<int(before.sum())+400:raise ValueError('E409-RIVER-NO-REVEAL')
    prep['river_pixel_proof']={'video_sha256':EXPECTED_VIDEO,'props_sha256':prep['props_sha256'],'source_pixels':source,'line_pixels':lines}
    B.jwrite(OUT/'preparo_atlas.json',prep)
    target=OUT/'mapa.mp4';shutil.copyfile(clip,target)
    proof=B.confirmar(prep,target,OUT)
    case=read(Path('benchmarks/e409/mar_de_aral_brief.json'))['caso']
    n=next(n for n in case['necessidades'] if n['id']=='n3_1')
    media={'local_source':str(target),'atlas_proof':str(OUT/'comprovante_atlas.json'),'expected_sha256':proof['video_sha256'],'necessidade_id':n['id'],'fatos':n['fatos'],'mostrar':n['mostrar'],'origem':'CURADORIA_GEOGRAFICA_VERIFICADA','intencao':'localizar'}
    if B.validar_comprovante(media):raise ValueError('E409-RIVER-DELIVERY')
    B.jwrite(OUT/'entregas_verificadas.json',{'atlas':{n['id']:media}})
    print('E409 RIVER CANONICAL '+json.dumps({'publish':False,'coverage_credit':False,'candidate':n['id'],'video_sha256':proof['video_sha256'],'source_pixels':source,'line_pixels':lines}),flush=True)
if __name__=='__main__':main()
