"""Private regression of canonical ATLAS and USGS stills, existing cofre only.
No new external-source acquisition, no speech, no publication.
"""
import json,subprocess,sys,hashlib
from pathlib import Path
from PIL import Image,ImageDraw,ImageChops,ImageStat
from scripts import qa_clean_compositor_e4022 as Q,qa_e4022_integrity as V
from scripts.qa_e4024_mixed import acquire
from scripts.qa_historico_aquisicao_e404 import read_verified
from scripts.qa_e403_atlas_coverage import restore_map
from src.v4.formatos import filme_editorial as F,ponte_mapa_atlas as M,aderencia_motor_e405 as A
from src.v4.formatos.paineis_documentais_e405 import split
from src.v4.formatos.stage_bytes_e405 import digest
ROOT=Path('qa_e405_carto')
def write(name,data):(ROOT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
def read(name):return json.loads((ROOT/name).read_text(encoding='utf8'))
def original(m):
    a=read_verified(m['folder'],'acquisition.json')
    if a['sha256']!=m['sha256'] or a['publish'] is not False or not a['decode'] or a['errors'] or a['media_type']!='cartographic_reference' or a['continuous_motion'] is not False or a['license_declared']!='Public Domain':raise ValueError('E405-CARTO-ORIGINAL')
    src=acquire(m['folder'],a['filename'],a['sha256'],Path('stage_documental/e405-carto')/m['id'])
    with Image.open(src) as im:
        if list(im.size)!=a['dimensions'] or src.stat().st_size!=a['bytes']:raise ValueError('E405-CARTO-DIMENSIONS')
    return src,a

def prepare():
    ROOT.mkdir(exist_ok=True)
    if Q.gh('api','repos/'+Q.COFRE,'--jq','.private and (.id == 1454059520)')!='true':raise ValueError('E405-PRIVATE-COFRE')
    spec=json.loads(Path('benchmarks/e403/kilauea-cartographic-review.json').read_text())
    atlas=json.loads(Path('benchmarks/e403/kilauea-atlas.json').read_text())['cases'][0]
    clip,proof=restore_map(atlas,Path('stage_atlas/e405-carto'))
    plan={'formato':'filme_editorial','tipo':'PROVA_VISUAL_PRIVADA','publicar':False,
          'titulo':'Kīlauea: prova de composição cartográfica','duracao':16.,
          'documentary_identity':A.IDENTITY,'documentary_framing':'ADAPTIVE_REVIEW_V1','media':{},'shots':[]}
    def shot(sid,kind,mid,start,end,title,subject):
        return {'id':sid,'type':kind,'asset':mid,'start':start,'end':end,'headline':subject,
                'subject':subject,'lead':title,'source_display':'USGS Hawaiian Volcano Observatory',
                'evidence':'representative','focus':[.5,.5],'cues':[{'at':1.1,'label':title}]}
    def photo(sid,path,a,start,end,title,subject,derivation=None):
        mid='m-'+digest(path)[:16]
        with Image.open(path) as im:w,h=im.size
        entry={'local_source':str(path),'expected_sha256':digest(path),'media_type':'photo','page':a['page'],'credit':a['credit'],'license':'Public domain','rights_status':'REVIEW_PENDING','width':w,'height':h}
        if derivation:entry['panel_derivation']=derivation
        plan['media'][mid]=entry
        s=shot(sid,'photo',mid,start,end,title,subject);s['photo_framing']='integral';plan['shots'].append(s)
    plan['shots'].append(shot('atlas','atlas_map','',0,5.5,'Kīlauea, Havaí','Localizar o vulcão na ilha do Havaí'))
    plan=M.inserir_no_filme(plan,'atlas',clip,proof)
    src,a=original(spec['maps'][0]);photo('caldeira',src,a,5.5,9.,'Caldeira e cratera','Halemaʻumaʻu fica dentro da caldeira')
    src,a=original(spec['maps'][1])
    panels=split(src,a['sha256'],1049,Path('stage_documental/e405-carto/thermal-panels'))
    for i,d in enumerate(panels):
        title=f'{i+1} DE ABRIL DE 2025'
        photo('termica-'+str(i+1),Path(d['path']),a,9.+3.5*i,12.5+3.5*i,title,
              'Áreas quentes junto à abertura' if i==0 else 'Distribuição diferente de lava no dia seguinte',d)
    write('plano.json',plan)
    result=F.preparar(plan,ROOT,Q.PUBLIC,fragmento_misto=True)
    p=json.loads(Path(result['props']).read_text())
    p.update(documentary_media_preview=True,documentary_text_probe=True,
             documentary_caption_origin='TEMPOS_EDITORIAIS_QA_CARTOGRAFIA_E405',
             documentary_captions=[{'start':s['start'],'end':s['end'],'words':[{'w':w,'hl':j==len(s['headline'].split())-1} for j,w in enumerate(s['headline'].split())]} for s in p['shots']])
    write('props.json',p)
    write('source-manifest.json',{'publish':False,'atlas_sha256':digest(clip),'panels':panels,'visual_approval':'PENDING','no_continuous_motion_claim':True})
def finish():
    f=ROOT/'portrait.mp4';p=read('props.json');identity=read('identidade-documental.json');rows=read('text-probe.json')
    r=A.fiscalizar_cenas(p,identity,rows,read('detail-probe.json'));write('aderencia-cenas.json',r)
    v=next(s for s in json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(f)]))['streams'] if s['codec_type']=='video')
    errors=[]
    if (v['width'],v['height'],int(v['nb_frames']),v['r_frame_rate'])!=(720,1280,480,'30/1'):errors.append('VIDEO_GEOMETRY')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(f),'-f','null','-'],check=True)
    if r['status']=='FAIL':errors.append('ADHERENCE')
    diffs={}
    sheet=Image.new('RGB',(810,1506),'#111');draw=ImageDraw.Draw(sheet)
    for i,s in enumerate(p['shots']):
        q=[x for x in rows if x['shot']==s['id']]
        if not q or not any(x['role']=='subtitle' for x in q):errors.append('MISSING_PROBE:'+s['id']);continue
        if any(x['role']=='source' for x in q):errors.append('EDITORIAL_CREDIT:'+s['id'])
        if s['type']=='photo':
            if any(x['media'][0]!=0 or x['media'][2]!=1080 or x['roiStatus']!='FULL_SOURCE_PROTECTED' or x['evidenceCollision'] or x['unknownEvidenceOverlay'] for x in q):errors.append('FULL_WIDTH:'+s['id'])
            media=q[0]['media'];crop=tuple(round(x*2/3) for x in media)
            with Image.open(Q.PUBLIC/s['asset']) as src:
                expected=src.convert('RGB').resize((crop[2]-crop[0],crop[3]-crop[1]),Image.Resampling.LANCZOS)
                actual=V.frame(f,(s['start']+s['end'])/2).crop(crop)
                diff=sum(ImageStat.Stat(ImageChops.difference(expected,actual)).mean)/3
                diffs[s['id']]=round(diff,3)
                if diff>12:errors.append('PIXEL_DRIFT:'+s['id'])
        for k,frac in enumerate((.2,.7)):
            t=s['start']+(s['end']-s['start'])*frac;im=V.frame(f,t);im.thumbnail((270,480))
            j=i*2+k;x=j%3*270;y=j//3*502;sheet.paste(im,(x,y));draw.text((x+4,y+480),s['id']+' '+str(round(t,2)),fill='white')
    sheet.save(ROOT/'portrait-contact.jpg',quality=90)
    write('qa.json',{'publish':False,'technical_gate':not errors,'errors':errors,'frames':480,'sha256':digest(f),'props_sha256':digest(ROOT/'props.json'),'adherence_status':r['status'],'pixel_diff':diffs,'visual_approval':'PENDING','voice_approval':'NOT_TESTED'})
    # Always archive/send the private proof, with the real status. Workflow gates afterwards.
def deliver():
    from src.v3 import previa_telegram as T
    q=read('qa.json');f=ROOT/'portrait.mp4'
    if digest(f)!=q['sha256'] or q['publish'] is not False:raise ValueError('E405-PROOF-HASH')
    chat,_=T.chat_autorizado();label='REVISÃO PENDENTE' if q['technical_gate'] else 'REPROVADA PELO FISCAL'
    sent=T._caber(f)
    r=T._api('sendVideo',{'chat_id':chat,'caption':'CORINGA · E405 · prova privada cartografia integrada, 16s sem voz · '+label,'supports_streaming':'true'},('video',sent))
    if not isinstance(r,dict) or not r.get('message_id'):raise ValueError('E405-DELIVERY')
    write('delivery.json',{'publish':False,'message_id':r['message_id'],'status':'DELIVERED','sha256':digest(f),'sent_sha256':digest(sent),'technical_gate':q['technical_gate']})
if __name__=='__main__':
    {'prepare':prepare,'finish':finish,'deliver':deliver}[sys.argv[1]]()
