"""Three private editorial proofs from previously acquired sources, not episodes.
Use the existing E213/FilmeEditorial compositor with an ephemeral QA registry.
No persistent candidate promotion, external acquisition, voice or publication.
"""
import base64,hashlib,json,os,subprocess,sys
from pathlib import Path
from PIL import Image,ImageDraw,ImageChops,ImageStat
from scripts import qa_e4022_integrity as I,qa_clean_compositor_e4022 as Q
from src.v4.formatos import clean_animation_e402 as C,ponte_animacao_editorial as B,politica_animacao as PA
from src.v3 import previa_telegram as TG
ROOT=Path('qa_e4022')
# Source-specific review windows and copy are editorial data, not render templates.
CASES={
 'hidro_reversivel':{'folder':'e405-asset-followup-hidro-reversivel-46902494389-1','file':'original.ogv','sha':'abe45bf5693545e3fad70019dcba43496450e41ea71b818498937a30b625d610','window':[40.,48.],'dimensions':[1248,702],'duration':63.251156,'title':'Geração hidrelétrica','action':'Mostrar o percurso da água pelo conduto e pela turbina na geração convencional','credit':'Tennessee Valley Authority','page':'https://commons.wikimedia.org/wiki/File:Hydroelectric_dam_animation.ogv','rights':'DOMINIO_PUBLICO_REVISADO','license_note':'Domínio público declarado nos EUA; publicação não autorizada nesta prova.','inspection':'Quadros aos 33,5 e 43,0 s mostram tubulação e conjunto turbina-gerador em corte; água representada em azul. Proprietário aprovou a base visual. Não demonstra bombeamento reverso.','captions':['A água desce pelo conduto.','O fluxo aciona a turbina.']},
 'respiracao':{'folder':'e405-asset-first-respiracao-46898235381-1','file':'original.webm','sha':'3bb8ddb89628fd144f243e751acc2006d26425d20262433b45a268b8e33269c3','window':[534.,542.],'dimensions':[1920,1080],'duration':567.034,'title':'Trocas gasosas','action':'Identificar alvéolo e capilar na representação anatômica','credit':'Osmosis · CC BY-SA 4.0','page':'https://commons.wikimedia.org/wiki/File:Anatomy_of_the_respiratory_system.webm','rights':'CC_BY_SA_ADAPTACAO_REVISADA','license_note':'https://creativecommons.org/licenses/by-sa/4.0/ — recorte temporal, reenquadramento e legendas em português; derivado CC BY-SA 4.0. Não retirar atribuição.','inspection':'Quadro 538,68 s mostra vias aéreas, pulmões, alvéolo e capilar. Fundo branco aceito. Rótulos ingleses originais preservados; legenda traduz termos, não afirmar tradução raster completa.','captions':['Alveoli: alvéolos pulmonares.','Capillary: capilar sanguíneo.']},
 'estuario':{'folder':'e405-asset-followup-estuario-46902494389-1','file':'original.mp4','sha':'604c46b2664e0910bf02ab56109c248fa4592d2f7957aa9020c0142a1f9ddd0a','window':[.8,8.8],'dimensions':[640,480],'duration':16.4,'title':'Salinidade no estuário','action':'Mostrar variação de salinidade no modelo temporal do rio York','credit':'NOAA / NERRS · crédito individual pendente','page':'https://coast.noaa.gov/estuaries/curriculum/salinity-and-tides-in-york-river.html','rights':'PRIVATE_REFERENCE_PENDING','license_note':'Modelo educacional NOAA; direitos individuais pendentes. Prova privada apenas, não liberar produção.','inspection':'Sete amostras mostram mapa do rio York, escala de cores e três perfis transversais mudando ao longo das horas; resolução nativa limitada, preservar escala e topônimos. Não é medição universal ou ATLAS.','captions':['A salinidade varia com as marés.','As cores mostram a distribuição do sal.']}
}
def sha(p):return B.sha(p)
def write(name,data): (ROOT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2))
def prepare():
    cid=os.environ['MAP_CASE'];spec=CASES[cid]
    from scripts.portao_validacao_privada_e405 import ROOT as REPO_ROOT,BRANCH
    hold=json.loads((REPO_ROOT/'docs/arquitetura/PORTAO_CONSOLIDACAO_E405.json').read_text())
    if os.environ.get('GITHUB_REF')!='refs/heads/'+BRANCH or hold['production_hold'] is not True or hold['publication_allowed'] is not False or hold['private_validation']['authorized'] is not True or hold['private_validation']['paid_api_allowed'] is not False:raise ValueError('EXTERNAL-PROOF-SCOPE')
    assert Q.gh('api','repos/'+Q.COFRE,'--jq','.private and (.id == 1454059520)')=='true'
    from scripts.qa_e4024_mixed import acquire
    ROOT.mkdir(exist_ok=True)
    raw=acquire(spec['folder'],spec['file'],spec['sha'],ROOT/'source')
    review={'publish':False,'origin':'INSPECAO_ASSISTIDA_PRIVADA','decision':'EXPORTAR_CANDIDATO_PRIVADO','source_sha256':spec['sha'],'literal_identity':False,'preserve_full_source':True,'rights_review':spec['rights'],'action':spec['action'],'inspection':spec['inspection'],'source_credit':spec['credit'],'start_s':spec['window'][0],'end_s':spec['window'][1]}
    if spec['rights']=='PRIVATE_REFERENCE_PENDING':
        # NOAA is strictly a visual reference with no rights clearance. Reuse
        # the geometry planner without asserting a cleared legal classification.
        plan=C.external_reference_window_plan(review,spec['sha'],*spec['dimensions'],spec['duration'])
    else:plan=C.external_window_plan(review,spec['sha'],*spec['dimensions'],spec['duration'])
    # 720x1280 source stage, black only outside original pixels. Never replace a white background.
    clean=ROOT/'clean.mp4'
    subprocess.run(['ffmpeg','-v','error','-y','-ss',str(plan['source_window_s'][0]),'-i',str(raw),'-map','0:v:0','-an','-vf',plan['filter'],'-frames:v',str(plan['frames']),'-c:v','libx264','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(clean)],check=True,timeout=120)
    digest=sha(clean)
    # Inspect the decoded stage and reject intrusion into editorial lanes.
    frames=[I.frame(clean,t) for t in (.25,1,2,3,4,5,6,7,7.75)]
    for f in frames:
        if f.size!=(720,1280) or max(f.crop((0,0,720,300)).getextrema()[i][1] for i in range(3))>8 or max(f.crop((0,900,720,1280)).getextrema()[i][1] for i in range(3))>8:raise ValueError('EXTERNAL-STAGE-LANES')
    key='qa_external_'+digest[:20]
    entry={'status':'CANDIDATO','reference_run':int(os.environ['GITHUB_RUN_ID']),'reference_sha256':digest,'frames':plan['frames'],'fps':30,'dimensions':[720,1280],'clean_layout':'E402_REFERENCE_NATIVE_PRIVATE','credit':spec['credit'],'source':spec['page'],'allowed_actions':[spec['action']],'routing_actions':[],'source_rect_720':plan['source_rect']}
    if key in PA.POLICY['external_candidates']:raise ValueError('EXTERNAL-DUPLICATE')
    # Local ephemeral registry only; no source code or branch policy mutation.
    # Bound to exact rendered bytes; never added to production routing_actions.
    PA.POLICY['external_candidates'][key]=entry
    registry=Path('motor4/remotion/src/formatos/animation-policy.json')
    registry.write_text(json.dumps(PA.POLICY,ensure_ascii=False,indent=2))
    shot=B.preparar(key,clean,Q.PUBLIC,cid=cid,acao=spec['action'],lacuna='Prova editorial privada de fonte explicativa existente; sem cobertura de filme.',motivo_lacuna='IMPOSSIVEL_FILMAR',midia_adequada=False)
    shot['lead']=spec['title']
    props=B.inserir({'shots':[],'duracao':0.,'preview':True,'private_review_only':True},shot,0,Q.PUBLIC)
    props.update(documentary_captions=[{'start':i*4,'end':(i+1)*4,'words':[{'w':w,'hl':j==len(t.split())-1} for j,w in enumerate(t.split())]} for i,t in enumerate(spec['captions'])],documentary_caption_origin='TEMPOS_EDITORIAIS_QA_SEM_VOZ',documentary_text_probe=True)
    write('props.json',props);write('bridge.json',{'publish':False,'source':str(clean),'source_sha256':spec['sha'],'clean_sha256':digest,'window_plan':plan,'review':review,'registry_ephemeral':True,'rights_note':spec['license_note'],'source_page':spec['page'],'visual_approval':'PENDING','coverage_credit':False,'credits_placement':'POST_DESCRIPTION'})
def verify():
    b=json.loads((ROOT/'bridge.json').read_text());props=json.loads((ROOT/'props.json').read_text());rows=json.loads((ROOT/'text-probe.json').read_text())
    f=ROOT/'portrait.mp4';v=next(s for s in json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(f)]))['streams'] if s['codec_type']=='video')
    if (v['width'],v['height'],int(v['nb_frames']),v['r_frame_rate'])!=(720,1280,240,'30/1'):raise ValueError('EXTERNAL-PORTRAIT-TECH')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(f),'-f','null','-'],check=True)
    expected={' '.join(w['w'] for w in c['words']) for c in props['documentary_captions']}
    seen={x['text'] for x in rows if x['role']=='subtitle'}
    errs=[]
    if seen!=expected or 'section' not in {x['role'] for x in rows} or any(not x['fits'] or x['evidenceCollision'] for x in rows):errs.append('TEXT_FIT')
    if any(x['role']=='source' for x in rows):errs.append('UNEXPECTED_SOURCE_OVERLAY')
    sheet=Image.new('RGB',(810,1506),'black');draw=ImageDraw.Draw(sheet);diffs=[]
    for i,t in enumerate([.25,1,2,3,4,5,6,7,7.75]):
        a=I.frame(b['source'],t);c=I.frame(f,t)
        stage=(0,327,720,890)
        diffs.append(sum(ImageStat.Stat(ImageChops.difference(a.crop(stage),c.crop(stage))).mean)/3)
        c.thumbnail((270,480));x=i%3*270;y=i//3*502;sheet.paste(c,(x,y));draw.text((x+4,y+480),str(t)+'s',fill='white')
    if max(diffs)>8:errs.append('STAGE_DRIFT')
    board=ROOT/'portrait-contact.jpg';sheet.save(board,quality=88)
    write('contact-envelope.json',{'mime':'image/jpeg','base64':base64.b64encode(board.read_bytes()).decode()})
    write('qa.json',{'publish':False,'technical_gate':not errs,'errors':errs,'sha256':sha(f),'frames':240,'stage_diff':diffs,'visual_approval':'PENDING','coverage_credit':False,'no_voice':True,'source_rights':b['review']['rights_review']})
    if errs:raise ValueError(str(errs))
def deliver():
    q=json.loads((ROOT/'qa.json').read_text());f=ROOT/'portrait.mp4';spec=CASES[os.environ['MAP_CASE']]
    if q['technical_gate'] is not True or q['sha256']!=sha(f):raise ValueError('EXTERNAL-DELIVERY-GATE')
    out=ROOT/'telegram'/'portrait.mp4';out.parent.mkdir(exist_ok=True)
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(f),'-f','lavfi','-i','anullsrc=channel_layout=stereo:sample_rate=48000','-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-shortest','-movflags','+faststart',str(out)],check=True)
    chat,_=TG.chat_autorizado()
    caption='Coringa Explica | '+spec['title']+' | prova visual privada sem voz. '+spec['credit']+' | '+spec['license_note']+' | '+spec['page']
    r=TG._api('sendVideo',{'chat_id':chat,'caption':caption,'supports_streaming':'true','width':720,'height':1280},('video',out),retry_ambiguous=False)
    if not isinstance(r,dict) or not r.get('message_id') or not r.get('video'):raise ValueError('EXTERNAL-TELEGRAM')
    write('delivery.json',{'publish':False,'message_id':r['message_id'],'original_sha256':sha(f),'sent_sha256':sha(out),'complete':True})
    print('EXTERNAL PROOF',os.environ['MAP_CASE'],r['message_id'],flush=True)
if __name__=='__main__':{'prepare':prepare,'verify':verify,'deliver':deliver}[sys.argv[1]]()
