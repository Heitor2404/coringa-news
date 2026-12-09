"""18s real-source integration proof; local Portuguese speech only.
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
ROOT=Path('qa_e407_foco_narrado')
PUBLIC=Path('motor4/remotion/public')
TAG='review-e407-fontes-reais-48408468991-1'
SID='hidreletrica-convencional'
EXPECTED='abe45bf5693545e3fad70019dcba43496450e41ea71b818498937a30b625d610'
SCENES=[
    (0,'Como a água gera energia?','Em uma hidrelétrica, a água em movimento fornece energia para o sistema.'),
    (2,'Turbina e eixo','O movimento da água aciona a turbina e o eixo ligado ao gerador.'),
    (3,'Percurso da água','A água passa pela turbina, que gira e transmite movimento ao eixo.'),
]
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2))
class EventID(C.Union):
    _fields_=[('number',C.c_int),('name',C.c_char_p),('string',C.c_char*8)]
class Event(C.Structure):
    _fields_=[('type',C.c_int),('unique_identifier',C.c_uint),('text_position',C.c_int),('length',C.c_int),('audio_position',C.c_int),('sample',C.c_int),('user_data',C.c_void_p),('id',EventID)]
def voice():
    raise RuntimeError('E407-VOZ-ROBOTICA-DESATIVADA: usar narracao Gemini da rota canonica E254, sem fallback de laboratorio')

def prepare():
    if os.environ.get('GITHUB_REF')!='refs/heads/chatgpt-direcao-artistica-20261209' or os.environ.get('CAIXA_TETO_USD')!='0':raise ValueError('E407-SCOPE')
    ROOT.mkdir(exist_ok=True)
    asset,words,groups,sync=voice()
    client=LeituraExata();meta=client.get('/repos/'+Vault.REPO)
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('E407-COFRE')
    v=open_tag(client,TAG);v.baixar('sources.json',ROOT/'sources.json')
    report=json.loads((ROOT/'sources.json').read_text());row=next(r for r in report['sources'] if r['id']==SID)
    if report.get('publish') is not False or report.get('art_approval') is not False or row.get('original_sha256')!=EXPECTED:raise ValueError('E407-SOURCE-SCOPE')
    raw=ROOT/(SID+'.original');v.baixar(raw.name,raw)
    if sha(raw)!=EXPECTED:raise ValueError('E407-ORIGINAL')
    policy_path=Path('motor4/remotion/src/formatos/animation-policy.json');policy=json.loads(policy_path.read_text())
    props={'shots':[],'duracao':0.,'preview':True,'private_review_only':True}
    plan={'publicar':False,'focus_lab_only':True,'titulo':'Como a água gera energia?','shots':[],'necessidades_direcao':[]}
    identity={'publish':False,'focus_lab_only':True,'routes':[]}
    for idx,title,sentence in SCENES:
        win=next(w for w in row['windows'] if w['id']==idx)
        receipt={'publish':False,'original_sha256':sha(raw),'source_duration':row['duration'],'selected':win,'reviewed_windows':row['windows'],'origin':'MANUAL_SOURCE_QA','observation':'Janela original da animação convencional recuperada; sem homologação artística.'}
        clip=ROOT/f'window-{idx}.mp4';frames,q=adapt(raw,clip,window=receipt)
        h=sha(clip);key='external_e406_'+h[:24];nid=f'lab-{idx}';fact=f'lab-fact-{idx}'
        entry={'status':'CANDIDATO','reference_sha256':h,'reference_run':int(os.environ['GITHUB_RUN_ID']),'frames':frames,'fps':30,'dimensions':[1080,1920],'clean_layout':'E402_EXPANDED_TAIWAN_PRIVATE','source':row['page'],'credit':row['author']+' · '+row['license'],'allowed_actions':[sentence],'external_source_rect_1080':q['external_source_rect_1080']}
        # Runtime-local registry only; no production complement or coverage credit.
        PA.POLICY['external_candidates'][key]=entry;policy['external_candidates'][key]=entry
        s=B.preparar(key,clip,PUBLIC,cid=nid,acao=sentence,lacuna='Laboratório privado de integração entre foco e fala medida.',motivo_lacuna='IMPOSSIVEL_FILMAR',midia_adequada=False,start=props['duracao'])
        s['lead']=title;s['headline']=title;s['subject']=title
        props=B.inserir(props,s,len(props['shots']),PUBLIC)
        n={'id':nid,'fatos':[fact],'mostrar':sentence};plan['necessidades_direcao'].append(n)
        review={'sha256':h,'need_id':nid,'status':'FOCUS_LAB_ONLY','lab_only':True,'origin':'MANUAL_OBSERVED_SOURCE_QA','publish':False,'focus':None,'samples':[]}
        if idx==3:
            # Same exact original window and observed assembly as the owner-
            # accepted silent proof, no fabricated flow arrows or new ROI.
            x,y,r,b=q['external_source_rect_1080'];w=r-x;hh=b-y
            def project(z):return [(x+z[0]*w)/1080,(y+z[1]*hh)/1920,(x+z[2]*w)/1080,(y+z[3]*hh)/1920]
            ts=[(frames-1)/30*z for z in (.03,.16,.30,.46,.62,.78,.96)]
            review['samples']=[{'time':t,'sha256':hashlib.sha256(extract(clip,t)).hexdigest()} for t in ts]
            review['focus']={'anchor_phrase':['pela','turbina,'],'anchor_word_index':1,'bbox':project([.275,.31,.435,.63]),'essential_bbox':project([.20,.22,.66,.74]),'mark':'ellipse','first_sample':0,'last_sample':6,'observation':'Conjunto vertical da turbina e eixo acima da curva azul, no plano estável já inspecionado; região essencial conserva o encontro da tubulação com o mecanismo.'}
        packet={'sha256':h,'art_review':review,'fatos':[fact],'acao':sentence,'revisao_id':hashlib.sha256(json.dumps(review,sort_keys=True,ensure_ascii=False).encode()).hexdigest()}
        plan['shots'].append({**s,'animation_review':packet})
        identity['routes'].append({'id':nid,'type':'animation_clip','route':'CLEAN_ANIMATION','sha256':h,'placement':'ON_SCREEN','rights_status':'REVIEW_PENDING'})
    props.update(documentary_contract_version='coringa.aderencia.e405.v1',documentary_media_preview=True,documentary_text_probe=True)
    props=D.anexar_audio_documental(props,asset,groups,PUBLIC,'PALAVRAS_MEDIDAS')
    focused,manifest,focus_report=F.prepare(plan,props,identity,words,sync,PUBLIC,lab_review=True)
    if focus_report['applied']!=['lab-3']:raise ValueError('E407-REAL-FOCUS-NOT-APPLIED '+json.dumps(focus_report,ensure_ascii=False))
    if focused['scene_narration_asset']!=props['scene_narration_asset']:raise ValueError('E407-VOICE-CHANGED')
    write(policy_path,policy);write(ROOT/'props.json',focused);write(ROOT/'focus-original-props.json',props);write(ROOT/'focus-postvoice.json',focus_report);write(ROOT/'identity.json',manifest);write(ROOT/'plan.json',plan)
def finish():
    from src.v3 import previa_telegram as T
    from src.v4 import entrega_estado_e405 as E
    p=json.loads((ROOT/'props.json').read_text());v=ROOT/'previa.mp4'
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(v)]))
    streams=probe['streams'];video=next(s for s in streams if s['codec_type']=='video')
    if (video['width'],video['height'])!=(540,960) or not any(s['codec_type']=='audio' for s in streams) or abs(float(probe['format']['duration'])-18)>.15:raise ValueError('E407-FOCUS-RENDER-FORMAT')
    rows=json.loads((ROOT/'text-probe.json').read_text());s=next(s for s in p['shots'] if s.get('documentary_explanatory_focus'))
    # Inspect actual decoded frame at the anchored word. Yellow pixels in the
    # media prove marking exists, not that the target is semantically correct.
    import cv2
    at=s['start']+s['documentary_explanatory_focus']['anchor']['at'];im=cv2.imdecode(np.frombuffer(extract(v,at),np.uint8),cv2.IMREAD_COLOR)
    x,y,r,b=s['documentary_explanatory_focus']['rect'];crop=im[y//2:b//2,x//2:r//2];gold=(crop[:,:,2]>205)&(crop[:,:,1]>145)&(crop[:,:,1]<245)&(crop[:,:,0]<100)
    control=cv2.imdecode(np.frombuffer(extract(v,s['start']+.10),np.uint8),cv2.IMREAD_COLOR)[y//2:b//2,x//2:r//2]
    base=(control[:,:,2]>205)&(control[:,:,1]>145)&(control[:,:,1]<245)&(control[:,:,0]<100)
    ok=bool(rows) and all(r.get('fits') is True and not r.get('evidenceCollision') for r in rows) and int(gold.sum())>int(base.sum())+80
    report={'publish':False,'production_approval':False,'voice':'LOCAL_ESPEAK_NOT_PRODUCTION','source_selection':'MANUAL','duration':18,'sha256':sha(v),'anchor_s':at,'sample_times':sample_times(s),'marked_pixels':int(gold.sum()),'control_pixels':int(base.sum()),'text_samples':len(rows),'technical_pass':ok}
    write(ROOT/'result.json',report)
    chat,_=T.chat_autorizado();h=sha(v);key=E.chave(h,E.destino_sha(chat));book=E.Livro(E.armazem(ROOT,key),key,h,E.destino_sha(chat));lv=book.registrar_intencao()
    if lv['estado'] in E.FINAIS_ENTREGUES:receipt=lv['recibo']
    else:
        pre={'video_sha256':h,'sent_sha256':h,'publicado':False,'file':v.name,'review_run':int(os.environ['GITHUB_RUN_ID'])};tid=book.iniciar_envio(pre)
        try:
            result=T._api('sendVideo',{'chat_id':chat,'caption':'CORINGA EXPLICA | INTEGRAÇÃO PRIVADA 18s | voz local de laboratório, NÃO é a voz final. Fonte convencional, seleção manual. '+('Teste técnico passou; qualidade pendente.' if ok else 'TESTE REPROVADO. Não postar.'),'supports_streaming':'true'},('video',v),retry_ambiguous=False)
            if not isinstance(result,dict) or not result.get('message_id') or not result.get('video'):raise ValueError('E407-RECIBO')
        except Exception:
            book.ambigua(tid,'TRANSPORTE_SEM_CONFIRMACAO');raise RuntimeError('E407-TELEGRAM-AMBIGUO') from None
        receipt={**pre,'enviado':True,'message_id':result['message_id']};book.confirmar(tid,result['message_id'],receipt)
    report['delivery']=receipt;write(ROOT/'result.json',report)
    print('E407 FOCUS NARRATED '+json.dumps(report),flush=True)
    if not ok:raise ValueError('E407-FOCUS-PIXEL-OR-TEXT')
if __name__=='__main__':
    import sys
    if sys.argv[1:]==['prepare']:prepare()
    elif sys.argv[1:]==['finish']:finish()
    else:raise ValueError('E407-MODE')
