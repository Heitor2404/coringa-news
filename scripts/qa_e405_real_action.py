"""Private factual action proof: authentic archived coastal runup video.
Three inspected samples, no continuous-action certification, no voice or AI."""
import json,sys,math,subprocess,shutil
from pathlib import Path
from PIL import Image,ImageDraw
from scripts import qa_clean_compositor_e4022 as Q,qa_e4024_mixed as M
from scripts.qa_documentario_geografia_e219 import frame as source_frame
from scripts.qa_e4022_integrity import frame
from src.v4.formatos import filme_editorial as F,direcao_eventos as D,revisao_documental as R,observacao_temporal_e315 as O,aderencia_motor_e405 as A
from src.v4.formatos.stage_bytes_e405 import digest
ROOT=Path('qa_e405_real_action')
STAGE=Path('stage_documental/e405-real-action')
FOLDER='e403-waves-usgs-46521959374-1'
def read(p):return json.loads(Path(p).read_text())
def write(n,x):(ROOT/n).write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
def prepare():
    ROOT.mkdir(exist_ok=True)
    assert Q.gh('api','repos/'+Q.COFRE,'--jq','.private and (.id == 1454059520)')=='true'
    a=Q.read(FOLDER,'acquisition.json')
    h='d7074d32ed5da11e0bab00fa815d5e767afd8f2718726e3bd95f83594e8ea346'
    assert a['sha256']==h and a['decode'] and a['http']==200 and not a['errors']
    assert a['license']=='Public domain' and a['license_evidence']=='Sources/Usage: Public Domain.'
    src=M.acquire(FOLDER,'original.mp4',h,STAGE)
    assert src.stat().st_size==a['bytes'] and digest(src)==h
    n={'id':'coast','fatos':['recuo'],'mostrar':'Mudança da cobertura da água e espuma sobre a areia entre os quadros, durante o recuo da água','sujeito':'Ondas na costa','necessidade':'registro','papel_visual':'acao','evidencia_visual':'movimento','exigir_evidencia_direta':True}
    start=7.5;span=5.6
    times=[7.699,10.265,12.831]
    assert all(t in a['sample_times'] for t in times)
    fractions=tuple((t-start)/span for t in times)
    frames=[source_frame(src,t,width=320) for t in times]
    mid={'expected_sha256':h,'duration_s':a['duration_s']}
    p=D.pacote_observacao(mid,start,span,frames,fato_id='recuo',necessidade=n['mostrar'],fracoes=fractions)
    # Human-assisted interpretation of the three existing archival contact
    # samples at these exact source times; do not infer hydrodynamic causes.
    raw={'veredito':'pertinente','inspecao':'Nos três quadros a praia e o edifício ao fundo permanecem reconhecíveis; a cobertura de espuma diminui e deixa mais areia molhada visível.',
         'natureza_visual':'registro_compativel','mudanca_observada':True,'indices_mudanca':[0,1],
         'descricao_mudanca':'A espuma que cobria a faixa inferior da areia recua e expõe uma extensão maior de areia molhada.',
         'rotulo_mudanca':'Recuo da água',
         'correspondencia_acao':{'estado':'direta','referente':'Água e espuma sobre a areia','mudanca':'Menor cobertura de espuma e mais areia exposta','referencia_estavel':'Edifício ao fundo e borda da vegetação'},
         'pontos':[{'indice':i,'observacao':t,'elementos':[]} for i,t in enumerate(['Espuma cobre grande parte da praia no primeiro plano.','Faixa de areia molhada torna-se mais visível entre linhas de espuma.','Areia molhada ocupa grande parte da metade inferior.'])],
         'evidencia_direta':{'classe':'direta','detalhe':'Mudança de cobertura da espuma e areia molhada no primeiro plano','escala':'xy_0_1000','bbox':{'esquerda':140,'topo':470,'direita':950,'base':980}}}
    q=D.revisar_janela_visao(p,frames,lambda *_:raw,permitir_chamada=True,evidencia_visual='movimento',exigir_evidencia_direta=True)
    q.update(sha256_origem=h,necessidade_id=n['id'])
    p['revisao_assistida']=q
    c={'fonte':'curadoria_privada','source_id':'usgs-coast','tipo':'video','pagina':a['page'],'credito':a['credit'],'licenca':a['license'],'local_source':str(src),'aquisicao':{'sha256':h,'width':1920,'height':1080,'duration_s':a['duration_s'],'bytes':a['bytes']},'janelas':[{'pacote':p}]}
    c['decisao']=R.decidir(n,c,q,tipo='video')
    assert c['decisao']['estado']=='PERTINENTE_PRIVADO',c['decisao']
    w=D.candidato_revisado(p,mid,fato_id='recuo')
    assert w['estado']=='CANDIDATO_PERTINENTE'
    obs=O.candidato(n,c,w,span)
    assert obs and obs['label']=='Recuo da água',obs
    # The regular short bridge caps a single ordinary clip at 3.8s; the
    # archived reviewed samples span longer. This explicit private focal
    # proof keeps all samples and natural speed, not a production bypass.
    shot={'id':'coast','type':'video','asset':'sea','start':0,'end':span,'source_in_seconds':start,'video_zoom':1,'video_context_layout':'cena_integral',
          'headline':'O recuo da água na praia','lead':'Ondas na costa','subject':'Mudança da cobertura da água sobre a areia','evidence':'representative','focus':[.5,.5],
          'source_display':a['credit'],'cues':[{'at':.2,'label':'Ondas na costa'},{'at':obs['at'],'label':obs['label']}],
          'video_framing':{'modo':'fonte_integral','sha256_origem':h,'inspecao':raw['inspecao'],'motivo':'Preservar a extensão da espuma e a referência estável da praia, sem crop não revisado.'},'observacao_temporal_candidata':obs}
    asset={'id':'sea','local_source':str(src),'media_type':'video','expected_sha256':h,'width':1920,'height':1080,'duration_s':a['duration_s'],'page':a['page'],'credit':a['credit'],'license':a['license'],'rights_status':'REVIEW_PENDING'}
    plan={'formato':'filme_editorial','tipo':'PROVA_VISUAL_PRIVADA','publicar':False,'titulo':'Ondas na costa','duracao':span,'documentary_framing':'ADAPTIVE_REVIEW_V1','documentary_identity':A.IDENTITY,'media':{'sea':asset},'shots':[shot],'necessidades_direcao':[n]}
    write('plano.json',plan);write('source-review.json',{'publish':False,'source_review':FOLDER+'/contact.jpg','acquisition':a,'review':q,'selection':w,'observation':obs,'no_continuous_action_proof':True})
    F.preparar(plan,ROOT,Q.PUBLIC,fragmento_misto=True)
    props=read(ROOT/'props.json')
    assert props['shots'][0]['documentary_observed_label']['label']==obs['label']
    props['documentary_text_probe']=True
    write('props.json',props)
def finish():
    f=ROOT/'portrait.mp4';p=read(ROOT/'props.json');s=p['shots'][0];span=p['duracao'];o=s['documentary_observed_label']
    probes=read(ROOT/'text-probe.json')
    r=A.fiscalizar_cenas(p,read(ROOT/'identidade-documental.json'),probes,read(ROOT/'detail-probe.json'))
    write('aderencia-cenas.json',r);errors=[]
    if r['status']=='FAIL':errors.append('FISCAL')
    sections=[x for x in probes if x.get('role')=='section']
    if not any(x.get('text','').startswith('ONDAS NA COSTA') and x.get('fits') for x in sections) or not any(x.get('text','').startswith('RECUO DA ÁGUA') and x.get('fits') for x in sections):errors.append('OBSERVED_LABEL_NOT_MEASURED')
    v=next(x for x in json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(f)]))['streams'] if x['codec_type']=='video')
    if (v['width'],v['height'],int(v['nb_frames']))!=(720,1280,round(span*30)):errors.append('GEOMETRY')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(f),'-f','null','-'],check=True)
    sheet=Image.new('RGB',(810,502),'#111');d=ImageDraw.Draw(sheet)
    for i,t in enumerate((.3,o['at']+.25,span-.15)):
        im=frame(f,t);im.thumbnail((270,480));sheet.paste(im,(270*i,0));d.text((270*i+4,480),str(round(t,2))+'s',fill='white')
    sheet.save(ROOT/'contact.jpg',quality=90)
    write('qa.json',{'publish':False,'technical_gate':not errors,'errors':errors,'sha256':digest(f),'duration':span,'scope':'REAL_SAMPLED_ACTION_NO_VOICE','voice_alignment':'NOT_TESTED','editorial_approval':'PENDING','new_ai':0,'new_tts':0})
def deliver():
    from src.v3 import previa_telegram as T
    q=read(ROOT/'qa.json');f=ROOT/'portrait.mp4'
    assert q['sha256']==digest(f)
    chat,_=T.chat_autorizado();sent=T._caber(f)
    r=T._api('sendVideo',{'chat_id':chat,'caption':'CORINGA · E405 · Recuo da água: registro real · prova sem voz · '+('REVISÃO PENDENTE' if q['technical_gate'] else 'REPROVADA PELO FISCAL'),'supports_streaming':'true'},('video',sent))
    assert isinstance(r,dict) and r.get('message_id')
    write('delivery.json',{'publish':False,'message_id':r['message_id'],'sha256':q['sha256'],'sent_sha256':digest(sent),'technical_gate':q['technical_gate']})
if __name__=='__main__':{'prepare':prepare,'finish':finish,'deliver':deliver}[sys.argv[1]]()
