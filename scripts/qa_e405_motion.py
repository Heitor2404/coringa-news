"""E405 focal narrated chart: fresh canonical compositor, authenticated historical
source and exact PCM voice slice, not an old-film patch or an autonomous episode."""
import base64,copy,json,os,subprocess,sys,wave
from pathlib import Path
from PIL import Image,ImageDraw
from scripts import evidencias_estaticas_e321 as S,qa_e4022_integrity as V
from src.v4.formatos import filme_editorial as F,aderencia_motor_e405 as A,legenda_sync as LS,diretor_visual_e202 as D
from src.v4.formatos.motion_intake_e3888 import integrar
from src.v4.formatos.motion_postvoice_e3889 import preparar_alternativa,identidade_alternativa
from src.v4.formatos.stage_bytes_e405 import digest,preservar
ROOT=Path('qa_e405_motion')
PUBLIC=Path('motor4/remotion/public')
TAG='review-e326-45870900796-1'
MODE=os.environ.get('E405_MOTION_CASE','area')
assert MODE in ('area','speed')
START_FRAME,END_FRAME=(1012,1118) if MODE=='speed' else (2043,2157)
DURATION=(END_FRAME-START_FRAME)/30
def read(p):return json.loads(Path(p).read_text())
def write(name,v):(ROOT/name).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def stage_voice():
    meta=S.api('')
    assert meta.get('private') is True and meta.get('id')==1454059520
    rel=S.releases_exatas({TAG},familias=(326,))
    n=S.download_asset_exato(rel[TAG],'narracao.json',ROOT,100_000,expected='19ed0d467b16de361c2c9e378ac162729f8ff79fad9fdc3ac1c51fa46b766a0d')
    wav=S.download_asset_exato(rel[TAG],'narracao48k.wav',ROOT,20_000_000,expected='d7a6e9e05a8b16904a76f874c38b908a1b5955353943f127e1b29ae767818ad6')
    data=read(n);assert data['publish'] is False and data['voice_sha256']==digest(wav)
    whole=LS.conferir(n,wav,maximo=3);write('sync-original.json',whole)
    assert whole['ok'] is True
    a=START_FRAME/30;b=END_FRAME/30
    selected=[w for w in data['words'] if w['s']<b and w['e']>a]
    # Speed starts on the exact historical shot boundary, 12ms before the
    # end of the previous word. Do not invent a complete caption for that tail.
    partial=[w for w in selected if w['s']<a or w['e']>b]
    if MODE=='speed':
        assert len(partial)==1 and partial[0]['w']=='MAIS' and 0<partial[0]['e']-a<.02
    else:assert not partial
    words=[{**w,'s':w['s']-a,'e':w['e']-a} for w in selected if w not in partial]
    assert words and all(0<=w['s']<w['e']<=DURATION+1e-6 for w in words)
    write('boundary-words.json',{'publish':False,'partial_words':partial,'source_frames':[START_FRAME,END_FRAME]})
    local=ROOT/'voice-slice.wav'
    with wave.open(str(wav),'rb') as r:
        assert r.getframerate()==48000 and r.getnchannels()==1 and r.getsampwidth()==2
        r.setpos(START_FRAME*1600);samples=r.readframes((END_FRAME-START_FRAME)*1600)
        assert len(samples)==(END_FRAME-START_FRAME)*3200
        with wave.open(str(local),'wb') as out:
            out.setparams(r.getparams());out.writeframes(samples)
    h=digest(local);target=PUBLIC/'e202'/(h+'.wav');target.parent.mkdir(parents=True,exist_ok=True)
    preservar(target,h,source=local)
    words=LS.destacar_atlas(words,{'titulo':'Velocidade da lava' if MODE=='speed' else 'Área coberta pela lava','narracao':{'fatos':[]}},maximo=3)
    write('narracao-trecho.json',{'publish':False,'words':words,'source_sha256':digest(wav),'audio_sha256':h,'start_frame':START_FRAME,'end_frame':END_FRAME})
    sync=LS.conferir(ROOT/'narracao-trecho.json',local,maximo=3);write('sync-slice.json',sync)
    assert sync['ok'] is True
    groups=[]
    for g in LS.grupos(words,maximo=3):
        ws=words[g['i0']:g['i0']+g['n']]
        start=max(0,g['ini'],groups[-1]['end'] if groups else 0);end=min(DURATION,g['fim'])
        assert end>start
        groups.append({'start':start,'end':end,'words':[{'w':w['w'],'hl':w['hl']} for w in ws]})
    return words,sync,'e202/'+h+'.wav',groups
def prepare_speed():
    # Independent contextual proof; the original literal shot remains untouched.
    # Source and measured narration bytes are the exact archived originals.
    r=read('benchmarks/e342/dados.json')['entries'][0]
    assert r['shot']=='c3-2' and r['value']=='≈ 21–26 km/h'
    base='review-e287-45685353176-1'
    rel=S.releases_exatas({TAG,base},familias=(287,326))
    old=S.download_asset_exato(rel[TAG],'plano.json',ROOT/'historico',100000,expected='2ac09fb444abc262e4d01fab49354037d0be4f09015553af70658fe5140edc63')
    original=read(old)
    s=next(x for x in original['shots'] if x['id']==r['shot'])
    m=copy.deepcopy(original['media'][s['asset']]);h=r['sha256']
    assert m['expected_sha256']==h and m['license']=='Public domain' and [m['width'],m['height']]==[1920,1080]
    assert abs(s['start']-START_FRAME/30)<1e-6 and abs(s['end']-END_FRAME/30)<1e-6
    source=S.download_asset_exato(rel[base],h+'.mp4',Path('stage_documental/e405-motion-speed'),250_000_000,expected=h)
    m['local_source']=str(source)
    words,sync,audio,groups=stage_voice()
    sid='context-speed'
    shot={**s,'id':sid,'start':0.,'end':DURATION,'evidence':'representative','lead':'VELOCIDADE DOCUMENTADA'}
    shot.pop('literal_identity',None)
    plan={'formato':'filme_editorial','tipo':'PROVA_VISUAL_PRIVADA','publicar':False,'titulo':'Prova focal motion E405 — velocidade',
          'duracao':DURATION,'documentary_identity':A.IDENTITY,'documentary_framing':'ADAPTIVE_REVIEW_V1','media':{m['id']:m},'shots':[shot]}
    out=F.preparar(plan,ROOT,PUBLIC,fragmento_misto=True)
    props=read(out['props']);props.update(documentary_media_preview=True,documentary_text_probe=True)
    identity=read(ROOT/'identidade-documental.json')
    props=D.anexar_audio_documental(props,audio,groups,PUBLIC,'PALAVRAS_MEDIDAS')
    write('canonical-context-props.json',props);write('canonical-context-identity.json',identity)
    url=r['source_url']
    fact={'id':'speed','fonte':url,'quantitative_review':{'schema':'coringa.fact.quantity.review.private.v1','publish':False,'reviewed':True,
          'fact_id':'speed','relevance':'central','source_url':url,'source_sha256':h,'source_date':r['source_date'],
          'statement':r['source_statement'],'review_id':'benchmarks/e342/dados.json#c3-2',
          'anchor_phrase':['VINTE','QUILÔMETROS','POR','HORA'],'anchor_word_index':3,
          'measurement':{'kind':'range','title':'VELOCIDADE DOCUMENTADA','scope':r['scope']+' · não medida do vídeo','unit':'km/h','qualifier':'approx','values':[{'label':'mínimo','value':21},{'label':'máximo','value':26}]}}}
    need={'id':sid,'fatos':['speed'],'necessidade':'explicacao_quantitativa','papel_visual':'quantificacao','exigir_evidencia_direta':False,'evidencia_visual':'estatica','mostrar':'Explicar faixa de velocidade documentada; filmagem apenas contextual'}
    case={'motion_private_alternatives':True,'fatos':[fact],'necessidades':[need],'motion_attached_reviews':{sid:{'schema':'coringa.motion.attached.review.v1','publish':False,'sha256':h,'review_ref':'46780279556 speed: prior delivered full-width frames reviewed by assistant; contextual, not measurement','composition':'BALANCED_PRIVATE_CANDIDATE','crop':[.135,0,.51,1],'target':[.27,.32,.47,.61],'slot':[.14,.54,.265,.67],'protected':[[.27,.32,.47,.61]],'crop_only':[[.24,.32,.50,1]],'label':'Saída do cone · dado documentado, não medido no vídeo'}}}
    plan['necessidades_direcao']=[need.copy()]
    plan=integrar(case,plan)
    before=copy.deepcopy(props)
    alt,report=preparar_alternativa(case,plan,props,words,sync,PUBLIC)
    write('motion-postvoice.json',report)
    assert alt is not None and props==before and report['alternative_scenes']==[sid],report
    assert alt['shots'][0]['documentary_chart_context']['presentation']['mode']=='OVER_MEDIA_ATTACHED'
    write('motion-alternative-identity.json',identidade_alternativa(props,alt,identity,report))
    write('plano.json',plan);write('props.json',alt)

def prepare():
    ROOT.mkdir(parents=True,exist_ok=True)
    if MODE=='speed':
        meta=S.api('')
        assert meta.get('private') is True and meta.get('id')==1454059520
        return prepare_speed()
    cfg=read('benchmarks/e299/evidencias_estaticas_e325.json')
    cut=next(c for c in cfg['cuts'] if c['shot']=='c6-0')
    S.restore({**cfg,'cuts':[cut]},ROOT,Path('stage_documental/e405-motion'))
    m=read(ROOT/'static-restaurado.json')['acquired'][cut['source']]
    S.validate_media(m,cut)
    words,sync,audio,groups=stage_voice()
    assert ' '.join(w['w'] for w in words)==cut['speech']
    # A distinct source-reviewed quantity, tied to the measured spoken phrase.
    anchors=[w['s'] for w in words if w['w']=='TRINTA']
    assert len(anchors)==1 and .35<=anchors[0]<=DURATION-1.4
    sid='context-area'
    shot={'id':sid,'type':'photo','asset':m['id'],'start':0.,'end':DURATION,
          'headline':m['label'],'subject':m['subject'],'lead':cut['lead'],'source_display':m['credit'],
          'photo_framing':'integral','evidence':'representative','focus':[.5,.5],
          'cues':[{'at':.2,'label':cut['lead']},{'at':anchors[0],'label':cut['reveal']['label']}]}
    plan={'formato':'filme_editorial','tipo':'PROVA_VISUAL_PRIVADA','publicar':False,'titulo':'Prova focal motion E405',
          'duracao':DURATION,'documentary_identity':A.IDENTITY,'documentary_framing':'ADAPTIVE_REVIEW_V1','media':{m['id']:m},'shots':[shot]}
    # This is a separate contextual storyboard, NOT a replacement of the historical protected reveal.
    out=F.preparar(plan,ROOT,PUBLIC,fragmento_misto=True)
    props=read(out['props']);props.update(documentary_media_preview=True,documentary_text_probe=True)
    identity=read(ROOT/'identidade-documental.json')
    props=D.anexar_audio_documental(props,audio,groups,PUBLIC,'PALAVRAS_MEDIDAS')
    write('canonical-context-props.json',props);write('canonical-context-identity.json',identity)
    url=m['page'];h=m['expected_sha256']
    fact={'id':'area-total','fonte':url,'quantitative_review':{'schema':'coringa.fact.quantity.review.private.v1','publish':False,'reviewed':True,
          'fact_id':'area-total','relevance':'central','source_url':url,'source_sha256':h,'source_date':'2018-08',
          'statement':'USGS map: total flow area 35.5 square kilometers, includes lava delta.','review_id':cut['review_ref'],
          'anchor_phrase':['TRINTA','E','CINCO'],'anchor_word_index':0,
          'measurement':{'kind':'measurement','title':'ÁREA COBERTA PELA LAVA','scope':'Maio–agosto de 2018 · inclui o delta de lava','unit':'km²','qualifier':'approx','values':[{'label':'Área total coberta','value':35.5}]}}}
    need={'id':sid,'fatos':['area-total'],'necessidade':'explicacao_quantitativa','papel_visual':'quantificacao','exigir_evidencia_direta':False,'evidencia_visual':'estatica','mostrar':'Explicar magnitude da área total documentada'}
    case={'motion_private_alternatives':True,'fatos':[fact],'necessidades':[need],'motion_attached_reviews':{sid:{'schema':'coringa.motion.attached.review.v1','publish':False,'sha256':h,'review_ref':cut['review_ref']+'; prior delivered full map frames 46780279556 reviewed','composition':'BALANCED_PRIVATE_CANDIDATE','target':cut['reveal']['bbox'],'slot':[.06,.65,.43,.81],'protected':[[0,0,.36,.09],[.86,0,1,.09],[0,.83,.43,1],[.57,.82,.77,.98],[.77,.70,1,1],[.31,.28,.88,.64],[.44,.64,.68,.78]],'label':'Área total'}}}
    plan['necessidades_direcao']=[need.copy()]
    plan=integrar(case,plan)
    before=copy.deepcopy(props)
    alt,report=preparar_alternativa(case,plan,props,words,sync,PUBLIC)
    write('motion-postvoice.json',report)
    assert alt is not None and props==before and report['alternative_scenes']==[sid]
    assert alt['shots'][0]['documentary_chart_context']['presentation']['mode']=='OVER_MEDIA_ATTACHED'
    manifest=identidade_alternativa(props,alt,identity,report)
    write('motion-alternative-identity.json',manifest);write('plano.json',plan)
    write('props.json',alt)
def finish():
    f=ROOT/'portrait.mp4';p=read(ROOT/'props.json')
    q=A.fiscalizar_cenas(p,read(ROOT/'motion-alternative-identity.json'),read(ROOT/'text-probe.json'),
         read(ROOT/'detail-probe.json'),read(ROOT/'chart-probe.json'),read(ROOT/'chart-context-probe.json'))
    write('aderencia-cenas.json',q)
    streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(f)]))['streams']
    v=next(s for s in streams if s['codec_type']=='video');a=next(s for s in streams if s['codec_type']=='audio')
    errors=[]
    layout=p['shots'][0]['documentary_chart_context']['presentation']
    if layout['mode']!='OVER_MEDIA_ATTACHED' or layout.get('composition')!='BALANCED_PRIVATE_CANDIDATE':errors.append('ATTACHMENT_REQUIRED')
    if MODE=='speed' and (layout['media'][2]-layout['media'][0])*(layout['media'][3]-layout['media'][1])/(1080*1920)<.80:errors.append('OCCUPATION_GAIN_REQUIRED')
    write('occupation.json',{'publish':False,'mode':layout['mode'],'media_fraction':(layout['media'][2]-layout['media'][0])*(layout['media'][3]-layout['media'][1])/(1080*1920),'target':layout['target'],'callout':layout['rect'],'comparison':'geometry, not pixel or editorial approval'})
    if (v['width'],v['height'],int(v['nb_frames']),v['r_frame_rate'])!=(720,1280,END_FRAME-START_FRAME,'30/1'):errors.append('VIDEO_GEOMETRY')
    if abs(float(a['duration'])-DURATION)>.1:errors.append('AUDIO_DURATION')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(f),'-f','null','-'],check=True)
    if q['status']=='FAIL' or q['scenes'][0]['rules'].get('CHART',{}).get('status')!='PENDING':errors.append('CHART_ADHERENCE')
    expected={' '.join(w['w'] for w in g['words']) for g in p['documentary_captions']}
    observed={x['text'] for x in read(ROOT/'text-probe.json') if x['role']=='subtitle'}
    if expected!=observed:errors.append('CAPTION_COVERAGE')
    anchor=p['shots'][0]['documentary_chart_anchor']['at']
    sheet=Image.new('RGB',(810,1004),'#111');d=ImageDraw.Draw(sheet)
    for i,t in enumerate((.3,anchor-.15,anchor+.05,anchor+.5,anchor+1.1,DURATION-.1)):
        im=V.frame(f,t);im.thumbnail((270,480));x=i%3*270;y=i//3*502
        sheet.paste(im,(x,y));d.text((x+4,y+480),f'{t:.2f}s',fill='white')
    sheet.save(ROOT/'contact.jpg',quality=90)
    raw=(ROOT/'contact.jpg').read_bytes()
    write('contact-envelope.json',{'mime':'image/jpeg','base64':base64.b64encode(raw).decode(),'sha256':digest(ROOT/'contact.jpg')})
    write('qa.json',{'publish':False,'technical_gate':not errors,'errors':errors,'sha256':digest(f),'frames':END_FRAME-START_FRAME,
          'adherence_status':q['status'],'duration_s':DURATION,'visual_approval':'PENDING','audio_review':'PENDING',
          'scope':'FRESH_FOCAL_CONTEXTUAL_ALTERNATIVE_NOT_AUTONOMOUS_EPISODE','new_tts':0,'new_ai':0})
def deliver():
    from src.v3 import previa_telegram as T
    q=read(ROOT/'qa.json');f=ROOT/'portrait.mp4'
    assert q['publish'] is False and q['sha256']==digest(f)
    chat,_=T.chat_autorizado();sent=T._caber(f)
    label=MODE.upper()+' · '+('REVISÃO PENDENTE' if q['technical_gate'] else 'REPROVADA PELO FISCAL')
    r=T._api('sendVideo',{'chat_id':chat,'caption':'CORINGA · E405 · prova focal motion com voz medida reaproveitada · '+label,'supports_streaming':'true'},('video',sent))
    if not isinstance(r,dict) or not r.get('message_id'):raise ValueError('E405-DELIVERY')
    write('delivery.json',{'publish':False,'message_id':r['message_id'],'status':'DELIVERED','sha256':digest(f),'sent_sha256':digest(sent),'technical_gate':q['technical_gate']})
if __name__=='__main__':{'prepare':prepare,'finish':finish,'deliver':deliver}[sys.argv[1]]()
