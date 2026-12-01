"""E405: archived clean clips through current E314/identity/fiscal, no new animation,
no voice, no origin access. Editorial captions are deliberate QA labels, not speech."""
import base64,hashlib,json,os,subprocess,sys
from pathlib import Path
from PIL import Image,ImageDraw,ImageChops,ImageStat
from scripts.qa_e4022_integrity import frame
from src.v4.formatos import ponte_animacao_editorial as B,complemento_integral_e314 as E,politica_animacao as P,filme_editorial as F,aderencia_motor_e405 as A
ROOT=Path('qa_e405_animation')
PUBLIC=Path('motor4/remotion/public')
COFRE='Heitor2404/coringa-cofre'
CASES={'dna':('reference_science_dna_e402','Dupla hélice'),'waves':('reference_science_waves_e402','Interferência de ondas'),'layers':('clean_shield_layers_e403','Camadas vulcânicas'),'wind':('clean_spatial_wind_e403','Turbina eólica')}
def read(path):return json.loads(Path(path).read_text())
def write(name,v):(ROOT/name).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def gh(*args):return subprocess.check_output(['gh',*args],text=True).strip()
def archived(entry,name,sha):
    obj=json.loads(gh('api',f"repos/{COFRE}/contents/revisoes/{entry['review_folder']}/{name}?ref=revisao-privada"))
    data=base64.b64decode(obj['content'])
    digest=hashlib.sha1(('blob '+str(len(data))+'\0').encode()+data).hexdigest()
    assert obj['sha']==sha==digest
    return json.loads(data)
def prepare():
    ROOT.mkdir(exist_ok=True)
    case=os.environ['MAP_CASE'];key,title=CASES[case];entry=P.POLICY['external_candidates'][key]
    assert gh('api','repos/'+COFRE,'--jq','.private and (.id == 1454059520)')=='true'
    action=(entry.get('routing_actions') or entry['allowed_actions'])[0]
    h=entry['reference_sha256'];tag='review-'+entry['review_folder']
    assert json.loads(gh('release','view',tag,'--repo',COFRE,'--json','isDraft'))['isDraft'] is True
    target=Path('stage_documental/e405-animation')/case;target.mkdir(parents=True,exist_ok=True)
    src=target/'portrait.mp4'
    if not src.exists():
        subprocess.run(['gh','release','download',tag,'--repo',COFRE,'--pattern','portrait.mp4','--dir',str(target)],check=True,timeout=120)
    assert not src.is_symlink() and B.sha(src)==h
    record=entry.get('phase_evidence') or entry['explanatory_evidence']
    reports={n:archived(entry,n,digest) for n,digest in record['report_blobs'].items()}
    write('archived-bindings.json',{'publish':False,'sha256':h,'report_blobs':record['report_blobs'],'tag':tag})
    if entry.get('phase_evidence'):
        assert reports['qa.json']['sha256']==h and reports['qa.json']['technical_gate'] is True
        fs=reports['projection.json']['frames']
        assert len(fs)==entry['frames'] and all(x['frame']==i for i,x in enumerate(fs))
        for phase in record['phases']:
            rows=fs[phase['start_frame']:phase['end_frame_exclusive']]
            if case=='dna':assert all(x['focus']==(phase['id']=='focus') for x in rows)
            if case=='waves':assert all(x['destructive']==(phase['id']=='opposite_sign') for x in rows)
            if case=='layers':assert all(phase['id'] in x['ids'] and not x['collision'] for x in rows)
        labels=[(x['start_frame'],x['end_frame_exclusive'],x['label']) for x in record['phases']]
    else:
        assert reports['clean-proof.json']['sha256']==h
        # One scope label only; don't invent timing of spatial annotations.
        labels=[(0,entry['frames'],'Rotação do rotor e nacele')]
    need={'id':case,'necessidade':'lacuna_explicativa','sujeito':title,'mostrar':action,'lacuna':'Esquema de estrutura ou funcionamento para revisão privada, não registro literal.','fatos':['f1']}
    packet={'publicar':False,'direitos_aprovados':False,'origem':'INSPECAO_ASSISTIDA_PRIVADA','necessidade_id':case,'fatos':['f1'],'acao':action,'lacuna':need['lacuna'],'midia_adequada':False,'revisao_id':'e405-'+h[:16],'justificativa':'Reuso de clipe histórico autenticado no compositor atual, não aprovação.','motivo_lacuna':'IMPOSSIVEL_FILMAR','local_source':str(src),'renderer':key,'sha256':h,'referencia':entry['source']}
    clip=E.entrega(need,{'estado':'LACUNA_PENDENTE'},packet,canonical=True)
    prepared=E.preparar(clip,PUBLIC);prepared['lead']=title
    plan={'tipo':'PROVA_VISUAL_PRIVADA','publicar':False,'documentary_identity':A.IDENTITY,'shots':[clip],'media':{}}
    assert A.validar_plano(plan)['ok']
    props=B.inserir({'shots':[],'duracao':0.,'preview':True,'private_review_only':True},prepared,0,PUBLIC)
    props,manifest=F.aplicar_identidade_documental(props,plan)
    props.update(documentary_contract_version=A.VERSION,documentary_media_preview=True,documentary_text_probe=True,documentary_caption_origin='TEMPOS_EDITORIAIS_QA_SEM_VOZ',documentary_captions=[{'start':a/entry['fps'],'end':z/entry['fps'],'words':[{'w':w.upper(),'hl':i==0} for i,w in enumerate(label.split())]} for a,z,label in labels])
    write('props.json',props);write('identity.json',manifest);write('source.json',{'path':str(src),'sha256':h,'frames':entry['frames'],'fps':entry['fps'],'case':case,'labels':labels})
def finish():
    source=read(ROOT/'source.json');props=read(ROOT/'props.json');video=ROOT/'portrait.mp4'
    probes=read(ROOT/'text-probe.json')
    report=A.fiscalizar_cenas(props,read(ROOT/'identity.json'),probes)
    write('aderencia-cenas.json',report)
    streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(video)]))['streams']
    v=next(x for x in streams if x['codec_type']=='video')
    errors=[]
    if (v['width'],v['height'],int(v['nb_frames']),v['r_frame_rate'])!=(720,1280,source['frames'],'30/1'):errors.append('GEOMETRY')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(video),'-f','null','-'],check=True)
    if report['status']=='FAIL':errors.append('FISCAL')
    expected={' '.join(w['w'] for w in x['words']) for x in props['documentary_captions']}
    if expected!={x['text'] for x in probes if x['role']=='subtitle'}:errors.append('LABEL_COVERAGE')
    # Compare only the shared central region outside the current title/caption lanes.
    # Full-frame artistic review still pending; no claim of all-frame pixel equality.
    region=(0,330,720,785);diffs=[]
    sheet=Image.new('RGB',(810,1506),'#111');d=ImageDraw.Draw(sheet)
    duration=source['frames']/source['fps']
    for i in range(9):
        t=(i+.5)*duration/9
        a=frame(source['path'],t);b=frame(video,t)
        diffs.append(sum(ImageStat.Stat(ImageChops.difference(a.crop(region),b.crop(region))).mean)/3)
        b.thumbnail((270,480));x=i%3*270;y=i//3*502;sheet.paste(b,(x,y));d.text((x+4,y+480),f'{t:.2f}s',fill='white')
    sheet.save(ROOT/'contact.jpg',quality=90)
    data=(ROOT/'contact.jpg').read_bytes();write('contact-envelope.json',{'mime':'image/jpeg','base64':base64.b64encode(data).decode(),'sha256':hashlib.sha256(data).hexdigest()})
    if max(diffs)>8:errors.append('CENTRAL_REGION_DRIFT')
    write('qa.json',{'publish':False,'technical_gate':not errors,'errors':errors,'frames':source['frames'],'sha256':B.sha(video),'central_region':region,'sample_diffs':diffs,'visual_approval':'PENDING','voice_alignment':'NOT_TESTED_SILENT','new_ai':0,'new_tts':0})
def deliver():
    from src.v3 import previa_telegram as T
    q=read(ROOT/'qa.json');f=ROOT/'portrait.mp4';assert q['sha256']==B.sha(f)
    chat,_=T.chat_autorizado()
    out=ROOT/'telegram'/'portrait.mp4';out.parent.mkdir(exist_ok=True)
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(f),'-f','lavfi','-i','anullsrc=channel_layout=stereo:sample_rate=48000','-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-shortest','-movflags','+faststart',str(out)],check=True)
    sent=T._caber(out)
    result=T._api('sendVideo',{'chat_id':chat,'caption':'CORINGA · E405 · '+os.environ['MAP_CASE']+' · prova de fases SEM VOZ · '+('REVISÃO PENDENTE' if q['technical_gate'] else 'REPROVADA PELO FISCAL'),'supports_streaming':'true'},('video',sent))
    if not isinstance(result,dict) or not result.get('message_id'):raise ValueError('E405-ANIMATION-DELIVERY')
    write('delivery.json',{'publish':False,'status':'DELIVERED','message_id':result['message_id'],'sha256':q['sha256'],'sent_sha256':B.sha(sent),'technical_gate':q['technical_gate']})
if __name__=='__main__':{'prepare':prepare,'finish':finish,'deliver':deliver}[sys.argv[1]]()
