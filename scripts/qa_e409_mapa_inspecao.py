"""Read-only map pixel diagnostic on the already authenticated local map.
No acquisition, rerender, planning, narration, or approval. Review assets stay
inside the established private vault. Exact frame, not a new cartographic map.
"""
import json,os,subprocess,tempfile,zipfile,hashlib
from pathlib import Path
from scripts.qa_recuperar_cofre_e405 import LeituraExata,C
from src.v4.formatos import ponte_mapa_atlas as B
from src.v4.formatos.escala_cartografica_e409 import validar_camera
RID=482435521
TAG='review-e409-integrated-lab-49417096678-1'
OUT=Path('stage_atlas/e409-map-inspection')
def read(p):return json.loads(p.read_text())
def main():
    if os.getenv('GITHUB_REF')!='refs/heads/chatgpt-e409-integracao-20261214':
        raise ValueError('E409-MAP-INSPECTION-REF')
    client=LeituraExata()
    meta=client.get('/repos/'+C.REPO)
    if meta.get('id')!=1454059520 or meta.get('private') is not True:
        raise ValueError('COFRE_PRIVADO_NAO_CONFIRMADO')
    r=client.get(f'/repos/{C.REPO}/releases/{RID}')
    if r.get('id')!=RID or r.get('tag_name')!=TAG or r.get('draft') is not True:
        raise ValueError('E409-MAP-INSPECTION-SOURCE')
    assets=[a for a in r.get('assets',[]) if a.get('name')=='e409-integrated-review.zip']
    if len(assets)!=1 or not 0<assets[0]['size']<=10_000_000:
        raise ValueError('E409-MAP-INSPECTION-ASSET')
    OUT.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'map.zip';client.asset(assets[0],p)
        with zipfile.ZipFile(p) as z:
            for name in ('mapa.mp4','map-summary.json','delivery.json','comprovante_atlas.json','planejamento.json'):
                key='e409-local-map/'+name
                infos=[i for i in z.infolist() if i.filename==key]
                if len(infos)!=1 or not 0<infos[0].file_size<=10_000_000:
                    raise ValueError('E409-MAP-INSPECTION-MEMBER')
                (OUT/name).write_bytes(z.read(infos[0]))
    v=OUT/'mapa.mp4';s=read(OUT/'map-summary.json');d=read(OUT/'delivery.json')
    q=read(OUT/'comprovante_atlas.json');p=read(OUT/'planejamento.json')
    if s.get('publish') is not False or s.get('authorizes_production') is not False or s.get('source_run')!=48637421190 or s.get('status')!='RENDERED_DIAGNOSTIC_ONLY' or s.get('video_sha256')!=B.sha256(v) or s.get('need_id')!=d.get('necessidade_id'):
        raise ValueError('E409-MAP-INSPECTION-BINDING')
    d.update(local_source=str(v),atlas_proof=str(OUT/'comprovante_atlas.json'))
    if B.validar_comprovante(d):raise ValueError('E409-MAP-INSPECTION-PROOF')
    validar_camera(p['review'],p['camera'],p['rasters'])
    if abs(p['camera']['zoom_fim']-s['camera_zoom'])>1e-6:raise ValueError('E409-MAP-INSPECTION-ZOOM')
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(v)],timeout=30))
    streams=[x for x in probe['streams'] if x['codec_type']=='video']
    if len(streams)!=1 or any(x['codec_type']=='audio' for x in probe['streams']):raise ValueError('E409-MAP-INSPECTION-STREAM')
    stream=streams[0];w,h=stream['width'],stream['height']
    if (w,h)!=(1080,1920) and (w,h)!=(720,1280):raise ValueError('E409-MAP-INSPECTION-DIMENSIONS')
    import numpy as np
    raw=subprocess.check_output(['ffmpeg','-v','error','-xerror','-i',str(v),'-vf','scale=108:192,format=rgb24','-f','rawvideo','-'],timeout=45)
    a=np.frombuffer(raw,np.uint8).reshape(-1,192,108,3)
    if len(a)!=150 or abs(float(probe['format']['duration'])-5)>.1:raise ValueError('E409-MAP-INSPECTION-FRAMES')
    dark=(a.max(axis=3)<=18).mean(axis=(1,2))
    if float(dark.max())>=.995:raise ValueError('E409-MAP-INSPECTION-BLACK')
    for frame,name in ((0,'inicio.png'),(75,'meio.png'),(149,'aproximacao-final.png')):
        subprocess.run(['ffmpeg','-v','error','-y','-i',str(v),'-vf',f'select=eq(n\\,{frame})','-frames:v','1',str(OUT/name)],check=True,capture_output=True,timeout=45)
        if not (OUT/name).is_file():raise ValueError('E409-MAP-INSPECTION-STILL')
    detail=q['facility_detail']
    report={'schema':'coringa.e409.map_inspection.v1','publish':False,'authorizes_production':False,
            'visual_approval':'PENDING_HUMAN','source_release':RID,'video_sha256':B.sha256(v),'frames':len(a),
            'dimensions':[w,h],'zoom_final':s['camera_zoom'],'viewport_m':[detail['viewport_width_m'],detail['viewport_height_m']],
            'reference_runway_length_m':detail['scale_reference_m'],'max_near_black_fraction':round(float(dark.max()),4),
            'status':'EXACT_FRAMES_EXTRACTED','runway_visibility':'NOT_CERTIFIED','imagery_date':'S2_2016'}
    (OUT/'inspecao.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print('E409 map inspection:',json.dumps(report,ensure_ascii=True),flush=True)
if __name__=='__main__':main()
