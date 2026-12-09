"""12s contrastive real-source integration proof; local Portuguese speech only.
No provider calls, no automatic discovery claim, no production approval.
The laboratory uses exact synthesis word events and checks the actual audio
using the same alignment fiscal as E254. The focus decision and compositor
are the production functions, with an explicitly segregated manual receipt.
"""
import ctypes as C,ctypes.util,hashlib,json,os,re,subprocess,wave
from pathlib import Path
import numpy as np
from scripts.qa_e407_recibos_artistica import open_tag
from scripts.qa_recuperar_cofre_e405 import LeituraExata,C as Vault
from scripts.animacoes_externas_e406 import adapt
from scripts.qa_pixels_finais_e405 import extract,sha,sample_times
from src.v4.formatos import ponte_animacao_editorial as B,politica_animacao as PA,legenda_sync as LS,diretor_visual_e202 as D,foco_postvoice_e407 as F
ROOT=Path('qa_e407_contraste_narrado')
PUBLIC=Path('motor4/remotion/public')
TAG='review-e407-fontes-reais-48408468991-1'
EXPECTED={'hidreletrica-convencional':'abe45bf5693545e3fad70019dcba43496450e41ea71b818498937a30b625d610','turbina-tyson':'c515860b06b010eb87b5ddbbca4b28b370536386978d59b97e63a9367105220b'}
SCENES=[
    ('hidreletrica-convencional',3,'Como a água movimenta turbinas?','O fluxo na tubulação leva a água até o rotor. A turbina move o eixo.'),
    ('turbina-tyson',0,'Turbina Tyson','Na turbina Tyson, a corrente atravessa as pás e faz o rotor girar continuamente.'),
]
DURATION=6*len(SCENES)
# Same reviewed sample intervals as the real clip, no geometry fabricated here.
FOCUS_TIMES=[{'time':179/30*z} for z in (.03,.16,.30,.46,.62,.78,.96)]
FOCUS_PHRASES=[(['na','tubulação'],0,3),(['A','turbina'],3,6)]
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2))
class EventID(C.Union):
    _fields_=[('number',C.c_int),('name',C.c_char_p),('string',C.c_char*8)]
class Event(C.Structure):
    _fields_=[('type',C.c_int),('unique_identifier',C.c_uint),('text_position',C.c_int),('length',C.c_int),('audio_position',C.c_int),('sample',C.c_int),('user_data',C.c_void_p),('id',EventID)]
def preflight_focus(words,groups):
    from src.v4.formatos.motion_postvoice_e3889 import measured_anchor
    shot={'start':0,'end':6};options=[];diagnostics=[]
    for i,(phrase,lo,hi) in enumerate(FOCUS_PHRASES):
        p={'anchor_phrase':phrase,'anchor_word_index':1,'first_sample':lo,'last_sample':hi}
        a,reason=measured_anchor(shot,p,words,groups)
        timing,reason=F.stable_window(shot,p,FOCUS_TIMES,a) if a else (None,reason)
        diagnostics.append({'phrase':phrase,'anchor':a,'timing':timing,'reason':reason})
        if timing:options.append({'bbox':[i,0,i+1,1],'anchor':a,'start_frame':timing[0],'end_frame':timing[1],'mark':'pointer' if i==0 else 'ellipse'})
    return len(F.nonoverlapping(options))==2,diagnostics

def voice():
    libname=ctypes.util.find_library('espeak-ng') or ctypes.util.find_library('espeak')
    if not libname:raise ValueError('E407-LOCAL-VOICE-UNAVAILABLE')
    lib=C.CDLL(libname)
    lib.espeak_Initialize.argtypes=[C.c_int,C.c_int,C.c_char_p,C.c_int]
    lib.espeak_Initialize.restype=C.c_int
    rate=lib.espeak_Initialize(2,0,None,0) # synchronous PCM callback
    if rate<=0:raise ValueError('E407-LOCAL-VOICE-INIT')
    lib.espeak_SetVoiceByName.argtypes=[C.c_char_p]
    if lib.espeak_SetVoiceByName(b'pt-br')!=0 and lib.espeak_SetVoiceByName(b'pt')!=0:raise ValueError('E407-LOCAL-VOICE-PT')
    lib.espeak_SetParameter(1,165,0)
    callback=C.CFUNCTYPE(C.c_int,C.POINTER(C.c_short),C.c_int,C.POINTER(Event))
    chunks=[];events=[]
    @callback
    def collect(p,n,e):
        if p and n:chunks.append(np.ctypeslib.as_array(p,shape=(n,)).copy())
        i=0
        while e[i].type:
            x=e[i]
            if x.type==1 and x.length>0:events.append((x.text_position,x.audio_position/1000))
            i+=1
        return 0
    lib.espeak_SetSynthCallback.argtypes=[callback];lib.espeak_SetSynthCallback(collect)
    lib.espeak_Synth.argtypes=[C.c_void_p,C.c_size_t,C.c_uint,C.c_int,C.c_uint,C.c_uint,C.POINTER(C.c_uint),C.c_void_p]
    master=np.zeros(DURATION*rate,dtype='<i2');words=[];receipt=[]
    try:
        for sid,idx,_,sentence in SCENES:
            chunks.clear();events.clear()
            raw=sentence.encode('utf-8')
            if lib.espeak_Synth(raw,len(raw)+1,0,1,0,1|0x1000,None,None)!=0 or lib.espeak_Synchronize()!=0:raise ValueError('E407-LOCAL-SYNTH')
            data=np.concatenate(chunks)
            pos=round((len(receipt)*6+.18)*rate)
            if pos+len(data)>(len(receipt)+1)*6*rate:raise ValueError('E407-LOCAL-VOICE-DOES-NOT-FIT')
            master[pos:pos+len(data)]=data
            tokens=list(re.finditer(r'\S+',sentence))
            # Word positions are actual synthesizer events, not durations
            # interpolated from word counts. Use last voiced sample for end.
            if len(events)!=len(tokens) or any(a[0]!=b.start()+1 for a,b in zip(events,tokens)):raise ValueError('E407-LOCAL-WORD-EVENTS')
            audible=np.flatnonzero(np.abs(data.astype(np.int32))>max(12,int(np.max(np.abs(data.astype(np.int32)))*.006)))
            if not len(audible):raise ValueError('E407-LOCAL-SILENT')
            last=(audible[-1]+1)/rate
            for j,(m,(_,start)) in enumerate(zip(tokens,events)):
                end=events[j+1][1] if j+1<len(events) else last
                if end<=start:raise ValueError('E407-LOCAL-WORD-DURATION')
                words.append({'w':m.group(),'s':pos/rate+start,'e':pos/rate+end,'hl':m.group().strip('.,') in ('energia','eixo','turbina'),'frase_inicio':j==0})
            receipt.append({'source':sid,'window':idx,'sentence':sentence,'word_events':list(events),'duration_s':len(data)/rate})
    finally:lib.espeak_Terminate()
    wav=ROOT/'voice.wav'
    with wave.open(str(wav),'wb') as out:
        out.setnchannels(1);out.setsampwidth(2);out.setframerate(rate);out.writeframes(master.tobytes())
    # Same unmodified sound and gate used by the real narration path.
    mask=LS.mascara_fala(LS.energia(wav))
    sync=LS.conferir_palavras(words,mask,maximo=3)
    from src.v4.formatos.ritmo_narrado_e407 import medir
    write(ROOT/'rhythm.json',medir(mask,words))
    write(ROOT/'voice-events.json',{'publish':False,'origin':'LOCAL_ESPEAK_WORD_EVENTS_NOT_PRODUCTION_NARRATOR','voice_sha256':sha(wav),'words':words,'segments':receipt,'sync':sync})
    if not sync['ok']:raise ValueError('E407-LOCAL-VOICE-SYNC '+json.dumps(sync,ensure_ascii=False))
    groups=[]
    for g in LS.grupos(words,maximo=3):
        ws=words[g['i0']:g['i0']+g['n']];seen=False;items=[]
        for w in ws:
            mark=w['hl'] and not seen;seen=seen or mark;items.append({'w':w['w'],'hl':mark})
        groups.append({'start':max(groups[-1]['end'] if groups else 0,g['ini']),'end':min(DURATION,g['fim']),'words':items})
    asset='e202/'+sha(wav)+'.wav';dst=PUBLIC/asset;dst.parent.mkdir(exist_ok=True,parents=True);dst.write_bytes(wav.read_bytes())
    return asset,words,groups,sync
def scope():
    if os.environ.get('GITHUB_REF')!='refs/heads/chatgpt-direcao-artistica-20261209' or os.environ.get('CAIXA_TETO_USD')!='0':raise ValueError('E407-SCOPE')
    ROOT.mkdir(exist_ok=True)

def preflight():
    scope()
    asset,words,groups,sync=voice()
    ok,diagnostics=preflight_focus(words,groups)
    write(ROOT/'focus-timing-preflight.json',{'publish':False,'ready':ok,'decisions':diagnostics})
    if not ok:raise ValueError('E407-FOCUS-TIMING-PREFLIGHT '+json.dumps(diagnostics,ensure_ascii=False))
    write(ROOT/'voice-preflight.json',{'publish':False,'asset':asset,'words':words,'groups':groups,'sync':sync,'sha256':sha(ROOT/'voice.wav')})
    return asset,words,groups,sync

def prepare():
    scope()
    receipt=json.loads((ROOT/'voice-preflight.json').read_text())
    asset,words,groups,sync=(receipt[k] for k in ('asset','words','groups','sync'))
    if receipt.get('publish') is not False or sync.get('ok') is not True or sha(ROOT/'voice.wav')!=receipt['sha256'] or asset!='e202/'+receipt['sha256']+'.wav' or sha(PUBLIC/asset)!=receipt['sha256'] or not preflight_focus(words,groups)[0]:raise ValueError('E407-VOICE-PREFLIGHT-BINDING')
    client=LeituraExata();meta=client.get('/repos/'+Vault.REPO)
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('E407-COFRE')
    v=open_tag(client,TAG);v.baixar('sources.json',ROOT/'sources.json')
    report=json.loads((ROOT/'sources.json').read_text());rows={r['id']:r for r in report['sources']}
    if report.get('publish') is not False or report.get('art_approval') is not False:raise ValueError('E407-SOURCE-SCOPE')
    for sid,h in EXPECTED.items():
        raw=ROOT/(sid+'.original');v.baixar(raw.name,raw)
        if sha(raw)!=h or rows[sid]['original_sha256']!=h:raise ValueError('E407-ORIGINAL')
    policy_path=Path('motor4/remotion/src/formatos/animation-policy.json');policy=json.loads(policy_path.read_text())
    props={'shots':[],'duracao':0.,'preview':True,'private_review_only':True}
    plan={'publicar':False,'focus_lab_only':True,'titulo':'Como a água movimenta turbinas?','shots':[],'necessidades_direcao':[]}
    identity={'publish':False,'focus_lab_only':True,'routes':[]}
    for sid,idx,title,sentence in SCENES:
        row=rows[sid];raw=ROOT/(sid+'.original')
        win=next(w for w in row['windows'] if w['id']==idx)
        receipt={'publish':False,'original_sha256':sha(raw),'source_duration':row['duration'],'selected':win,'reviewed_windows':row['windows'],'origin':'MANUAL_SOURCE_QA','observation':'Janela original da animação convencional recuperada; sem homologação artística.'}
        clip=ROOT/f'{sid}-{idx}.mp4';frames,q=adapt(raw,clip,window=receipt)
        h=sha(clip);key='external_e406_'+h[:24];nid=f'lab-{idx}';fact=f'lab-fact-{idx}'
        entry={'status':'CANDIDATO','reference_sha256':h,'reference_run':int(os.environ['GITHUB_RUN_ID']),'frames':frames,'fps':30,'dimensions':[1080,1920],'clean_layout':'E402_EXPANDED_TAIWAN_PRIVATE','source':row['page'],'credit':row['author']+' · '+row['license'],'allowed_actions':[sentence],'external_source_rect_1080':q['external_source_rect_1080']}
        # Runtime-local registry only; no production complement or coverage credit.
        PA.POLICY['external_candidates'][key]=entry;policy['external_candidates'][key]=entry
        s=B.preparar(key,clip,PUBLIC,cid=nid,acao=sentence,lacuna='Laboratório privado de integração entre foco e fala medida.',motivo_lacuna='IMPOSSIVEL_FILMAR',midia_adequada=False,start=props['duracao'])
        s['lead']=title;s['headline']=title;s['subject']=title
        props=B.inserir(props,s,len(props['shots']),PUBLIC)
        n={'id':nid,'fatos':[fact],'mostrar':sentence};plan['necessidades_direcao'].append(n)
        review={'sha256':h,'need_id':nid,'status':'FOCUS_LAB_ONLY','lab_only':True,'origin':'MANUAL_OBSERVED_SOURCE_QA','publish':False,'focus':None,'samples':[]}
        if sid=='hidreletrica-convencional' and idx==3:
            # Same exact original window and observed assembly as the owner-
            # accepted silent proof, no fabricated flow arrows or new ROI.
            x,y,r,b=q['external_source_rect_1080'];w=r-x;hh=b-y
            def project(z):return [(x+z[0]*w)/1080,(y+z[1]*hh)/1920,(x+z[2]*w)/1080,(y+z[3]*hh)/1920]
            ts=[(frames-1)/30*z for z in (.03,.16,.30,.46,.62,.78,.96)]
            review['samples']=[{'time':t,'sha256':hashlib.sha256(extract(clip,t)).hexdigest()} for t in ts]
            # Both regions were inspected in the earlier silent proof (§808).
            # Each protects the visible conduit-to-mechanism connection.
            review['focus']=[
                {'anchor_phrase':['na','tubulação'],'anchor_word_index':1,'bbox':project([.50,.36,.88,.59]),'essential_bbox':project([.20,.22,.91,.74]),'mark':'pointer','first_sample':0,'last_sample':3,'observation':'Trecho azul da tubulação à direita, preservando sua ligação visual com o mecanismo central.'},
                {'anchor_phrase':['A','turbina'],'anchor_word_index':1,'bbox':project([.275,.31,.435,.63]),'essential_bbox':project([.20,.22,.66,.74]),'mark':'ellipse','first_sample':3,'last_sample':6,'observation':'Conjunto vertical da turbina e eixo acima da curva azul, com a ligação da tubulação preservada.'},
            ]
        packet={'sha256':h,'art_review':review,'fatos':[fact],'acao':sentence,'revisao_id':hashlib.sha256(json.dumps(review,sort_keys=True,ensure_ascii=False).encode()).hexdigest()}
        plan['shots'].append({**s,'animation_review':packet})
        identity['routes'].append({'id':nid,'type':'animation_clip','route':'CLEAN_ANIMATION','sha256':h,'placement':'ON_SCREEN','rights_status':'REVIEW_PENDING'})
    props.update(documentary_contract_version='coringa.aderencia.e405.v1',documentary_media_preview=True,documentary_text_probe=True)
    props=D.anexar_audio_documental(props,asset,groups,PUBLIC,'PALAVRAS_MEDIDAS')
    focused,manifest,focus_report=F.prepare(plan,props,identity,words,sync,PUBLIC,lab_review=True)
    write(ROOT/'focus-postvoice.json',focus_report)
    if focus_report['applied']!=['lab-3'] or len(F.focus_sequence(focused['shots'][0]))!=2:raise ValueError('E407-REAL-SEQUENCE-NOT-APPLIED '+json.dumps(focus_report,ensure_ascii=False))
    if focused['scene_narration_asset']!=props['scene_narration_asset']:raise ValueError('E407-VOICE-CHANGED')
    write(policy_path,policy);write(ROOT/'props.json',focused);write(ROOT/'focus-original-props.json',props);write(ROOT/'identity.json',manifest);write(ROOT/'plan.json',plan)
def finish():
    from src.v3 import previa_telegram as T
    from src.v4 import entrega_estado_e405 as E
    p=json.loads((ROOT/'props.json').read_text());v=ROOT/'previa.mp4'
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(v)]))
    streams=probe['streams'];video=next(s for s in streams if s['codec_type']=='video')
    if (video['width'],video['height'])!=(540,960) or not any(s['codec_type']=='audio' for s in streams) or abs(float(probe['format']['duration'])-DURATION)>.15:raise ValueError('E407-FOCUS-RENDER-FORMAT')
    rows=json.loads((ROOT/'text-probe.json').read_text());s=next(s for s in p['shots'] if s.get('documentary_explanatory_focus'))
    # Inspect actual decoded frame at the anchored word. Yellow pixels in the
    # media prove marking exists, not that the target is semantically correct.
    import cv2
    measurements=[]
    for focus in F.focus_sequence(s):
        at=s['start']+focus['anchor']['at'];im=cv2.imdecode(np.frombuffer(extract(v,at),np.uint8),cv2.IMREAD_COLOR)
        x,y,r,b=focus['rect'];crop=im[y//2:b//2,x//2:r//2]
        control=cv2.imdecode(np.frombuffer(extract(v,s['start']+.10),np.uint8),cv2.IMREAD_COLOR)[y//2:b//2,x//2:r//2]
        def gold(c):return int(((c[:,:,2]>205)&(c[:,:,1]>145)&(c[:,:,1]<245)&(c[:,:,0]<100)).sum())
        measurements.append({'anchor_s':at,'word':focus['anchor']['word'],'marked_pixels':gold(crop),'control_pixels':gold(control)})
    from scripts.qa_pixels_finais_e405 import visual_metrics
    metrics=[{'id':shot['id'],'samples':[visual_metrics(extract(v,t),shot) for t in sample_times(shot)]} for shot in p['shots']]
    rhythm=json.loads((ROOT/'rhythm.json').read_text())
    ok=bool(rows) and all(r.get('fits') is True and not r.get('evidenceCollision') for r in rows) and len(measurements)==2 and all(m['marked_pixels']>m['control_pixels']+40 for m in measurements)
    report={'publish':False,'production_approval':False,'voice':'LOCAL_ESPEAK_NOT_PRODUCTION','source_selection':'MANUAL','duration':DURATION,'sha256':sha(v),'focus_measurements':measurements,'visual_metrics':metrics,'rhythm':rhythm,'text_samples':len(rows),'technical_pass':ok}
    write(ROOT/'result.json',report)
    chat,_=T.chat_autorizado();h=sha(v);key=E.chave(h,E.destino_sha(chat));book=E.Livro(E.armazem(ROOT,key),key,h,E.destino_sha(chat));lv=book.registrar_intencao()
    if lv['estado'] in E.FINAIS_ENTREGUES:receipt=lv['recibo']
    else:
        pre={'video_sha256':h,'sent_sha256':h,'publicado':False,'file':v.name,'review_run':int(os.environ['GITHUB_RUN_ID'])};tid=book.iniciar_envio(pre)
        try:
            result=T._api('sendVideo',{'chat_id':chat,'caption':'CORINGA EXPLICA | CONTRASTE PRIVADO 12s | hidrelétrica convencional e turbina Tyson | voz local de laboratório, NÃO é a voz final. Seleção manual. '+('Teste técnico passou; qualidade pendente.' if ok else 'TESTE REPROVADO. Não postar.'),'supports_streaming':'true'},('video',v),retry_ambiguous=False)
            if not isinstance(result,dict) or not result.get('message_id') or not result.get('video'):raise ValueError('E407-RECIBO')
        except Exception:
            book.ambigua(tid,'TRANSPORTE_SEM_CONFIRMACAO');raise RuntimeError('E407-TELEGRAM-AMBIGUO') from None
        receipt={**pre,'enviado':True,'message_id':result['message_id']};book.confirmar(tid,result['message_id'],receipt)
    report['delivery']=receipt;write(ROOT/'result.json',report)
    print('E407 CONTRAST NARRATED '+json.dumps(report),flush=True)
    if not ok:raise ValueError('E407-FOCUS-PIXEL-OR-TEXT')
if __name__=='__main__':
    import sys
    if sys.argv[1:]==['preflight']:preflight()
    elif sys.argv[1:]==['prepare']:prepare()
    elif sys.argv[1:]==['finish']:finish()
    else:raise ValueError('E407-MODE')
