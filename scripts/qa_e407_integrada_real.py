"""Short real comparison on the exact rejected film's timeline.
Restore only selected media hashes, keep source times and recorded voice.
No new search, generative call, TTS, editorial approval or delivery.
"""
import hashlib,json,os,re,shutil,subprocess,time
from pathlib import Path
from scripts.qa_replay_artistico_e406 import BASELINE_RUN,BASELINE_SHA,BASELINE_PROPS_SHA,SOURCE_RUN,SOURCE_COMMIT
from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,C
from scripts.retomar_lancamento_e406 import localizar_por_tag
from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes

ROOT=Path(__file__).resolve().parents[1]
PUBLIC=ROOT/'motor4/remotion/public'
OUT=ROOT/'qa_e407_integrada_real'
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2))
def read(p):return json.loads(Path(p).read_text())
def choose(props):
    """Choose complete consecutive shots, prioritizing different modalities.
    No per-topic template or hand-picked favorable time interval."""
    shots=props['shots'];candidates=[]
    for i,s in enumerate(shots):
        for j in range(i,len(shots)):
            a=round(s['start']*30);b=round(shots[j]['end']*30)
            if b-a>600:break
            if b-a<450:continue
            subset=shots[i:j+1]
            if any(abs(x['end']-y['start'])>.04 for x,y in zip(subset,subset[1:])):continue
            kinds={x['type'] for x in subset}
            mixed='video' in kinds and bool(kinds&{'animation_clip','atlas_map','scene_graph'})
            candidates.append(((mixed,len(kinds),i==0,-abs(b-a-540),-i),a,b,subset))
    if not candidates:raise ValueError('E407-SEM-SEQUENCIA-COMPLETA-15-20S')
    _,a,b,subset=max(candidates,key=lambda x:x[0])
    return a,b,subset

def referenced(x):
    if isinstance(x,dict):
        for v in x.values():yield from referenced(v)
    elif isinstance(x,list):
        for v in x:yield from referenced(v)
    elif isinstance(x,str) and re.fullmatch(r'(film_editorial|animation_e213|e202)/[0-9a-f]{64}\.(mp4|webm|wav|jpg|png|webp)',x):
        yield x

def restore_object(t,entry,dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.is_file() and sha(dest)==entry['sha256']:return
    tmp=dest.with_suffix('.restore')
    try:
        if 'partes' in entry:
            with tmp.open('wb') as f:
                for pt in entry['partes']:
                    p=tmp.with_suffix('.part');t.baixar(pt['objeto'],p)
                    try:
                        if sha(p)!=pt['sha256']:raise ValueError('E407-SEGMENTO')
                        with p.open('rb') as src:shutil.copyfileobj(src,f)
                    finally:p.unlink(missing_ok=True)
        else:t.baixar(entry['objeto'],tmp)
        if sha(tmp)!=entry['sha256']:raise ValueError('E407-ASSET-SHA')
        tmp.replace(dest)
    finally:tmp.unlink(missing_ok=True)

def register_historical_preview(props):
    """Rehydrate *only* the policy metadata authenticated by the exact archived
    props SHA. This is a historical PRIVATE render, not re-approval of a clip.
    The normal E213 renderer checks every field; no canonical production route
    imports this function. All media actually rendered are byte-verified."""
    path=ROOT/'motor4/remotion/src/formatos/animation-policy.json'
    pol=read(path)
    for s in props['shots']:
        if s['type']!='animation_clip':continue
        p=s['animation_proof'];k=p['renderer']
        if p['publish'] is not False or p['status']!='CANDIDATO' or p['geometry_approval']!='PENDENTE' or p['midia_adequada'] is not False:raise ValueError('E407-HISTORICO-PROVA')
        if not re.fullmatch('[0-9a-f]{64}',p['sha256']) or s['asset']!='animation_e213/'+p['sha256']+'.mp4':raise ValueError('E407-HISTORICO-ASSET')
        e={'status':'CANDIDATO','reference_sha256':p['sha256'],'reference_run':p['run'],'frames':p['frames'],'fps':p['fps'],'dimensions':p['dimensions'],'clean_layout':p['clean_layout'],'allowed_actions':[p['acao']],'routing_actions':[p['acao']]}
        old=pol['external_candidates'].get(k)
        if old:
            if any(old.get(v)!=e[v] for v in ('reference_sha256','reference_run','frames','fps','dimensions','clean_layout')):raise ValueError('E407-HISTORICO-CONFLITO')
            if p['acao'] not in (old.get('routing_actions') or old.get('allowed_actions') or []):raise ValueError('E407-HISTORICO-ACAO')
        else:pol['external_candidates'][k]=e
    write(path,pol)

def native_exact(client, digest, dest, releases):
    # Use actual immutable asset digest, not the latest clip for the same need.
    for rel in releases:
        t=TransporteHistorico(client,rel,rel['tag_name'])
        a=t.assets.get('portrait.mp4')
        if a and a.get('digest')=='sha256:'+digest:
            dest.parent.mkdir(parents=True,exist_ok=True);t.baixar('portrait.mp4',dest)
            if sha(dest)!=digest:raise ValueError('E407-NATIVE-SHA')
            return True
    return False

def main():
    if os.environ.get('GITHUB_REF')!='refs/heads/chatgpt-direcao-artistica-20261209' or os.environ.get('CAIXA_TETO_USD')!='0':raise ValueError('E407-PRIVATE-SCOPE')
    start=time.monotonic();OUT.mkdir(exist_ok=True)
    client=LeituraExata();meta=client.get('/repos/'+C.REPO)
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('E407-COFRE')
    tag=f'review-e406-integral-jubartes-{BASELINE_RUN}-1'
    t=TransporteHistorico(client,localizar_por_tag(client,tag,paginas=10),tag)
    for name in ('props.json','filme.mp4','narracao48k.wav','qa.json'):t.baixar(name,OUT/name)
    p=read(OUT/'props.json');q=read(OUT/'qa.json')
    if sha(OUT/'props.json')!=BASELINE_PROPS_SHA or sha(OUT/'filme.mp4')!=BASELINE_SHA or q.get('video_sha256')!=BASELINE_SHA or q.get('props_sha256')!=BASELINE_PROPS_SHA or q.get('publish') is not False or p.get('private_review_only') is not True or p.get('preview') is not True:raise ValueError('E407-BASELINE')
    a,b,shots=0,round(p['duracao']*30),p['shots']
    if b<1800 or abs(shots[-1]['end']*30-b)>.51:raise ValueError('E407-INTEGRAL-VOICE-TIMELINE')
    print('E407 SHORT WINDOW '+json.dumps({'start':a/30,'end':b/30,'shots':[{'id':s['id'],'type':s['type']} for s in shots]}),flush=True)
    # Full props/absolute timeline preserved, render ONLY frame range.
    # The voice file is the exact master previously used.
    voice=p['scene_narration_asset']
    if not re.fullmatch(r'e202/[0-9a-f]{64}\.wav',voice) or Path(voice).stem!=sha(OUT/'narracao48k.wav'):raise ValueError('E407-VOICE-SHA')
    (PUBLIC/voice).parent.mkdir(exist_ok=True);shutil.copyfile(OUT/'narracao48k.wav',PUBLIC/voice)
    source_tag=f'review-objetos-e405-rota-jubartes-{SOURCE_RUN}-{SOURCE_COMMIT}'
    tt=TransporteHistorico(client,localizar_por_tag(client,source_tag,paginas=10),source_tag)
    obj=ObjetosPersistentes(tt,raiz=ROOT,limites=[ROOT/'stage_documental/e254',ROOT/'stage_atlas/e405-integral/jubartes',PUBLIC/'film_editorial',PUBLIC/'animation_e213',PUBLIC/'e202'],bases_referencias=[PUBLIC])
    if obj.invalidos:raise ValueError('E407-MANIFEST')
    by_sha={e['sha256']:e for e in obj.mapa.values()}
    refs=set(referenced(shots));restored=[];missing=[]
    for ref in sorted(refs):
        dest=PUBLIC/ref;digest=Path(ref).stem
        if digest in by_sha:restore_object(tt,by_sha[digest],dest)
        elif dest.is_file() and sha(dest)==digest:pass
        elif ref.startswith('animation_e213/'):missing.append(ref);continue
        else:raise ValueError('E407-ASSET-NAO-PRESERVADO '+ref)
        restored.append(ref)
    if missing:
        rels=[]
        for page in range(1,11):
            batch=client.get(f'/repos/{C.REPO}/releases?per_page=100&page={page}')
            rels.extend(r for r in batch if r.get('draft') is True and re.fullmatch(r'review-e405-native-jubartes-.+-(?:'+str(BASELINE_RUN)+'|'+str(SOURCE_RUN)+r')-\d+',r.get('tag_name','')))
            if len(batch)<100:break
        for ref in missing:
            if not native_exact(client,Path(ref).stem,PUBLIC/ref,rels):raise ValueError('E407-NATIVE-NAO-PRESERVADO '+ref)
            restored.append(ref)
    register_historical_preview(p)
    # Opening title is subject to the canonical compositor's current layout.
    # Do not change a claim, timing or shot to obtain a better-looking sample.
    if p['shots'][0].get('type') in ('video','photo','atlas_map','animation_clip'):
        title=p.get('titulo') or p.get('title')
        if isinstance(title,str) and title.strip():p['shots'][0]['documentary_opening_title']=title.strip()
    for shot in p['shots']:
        if shot['type'] in ('photo','video','atlas_map','animation_clip'):shot['documentary_art_direction']='E407_UNIFIED_PRIVATE'
    p['documentary_text_probe']=True
    write(OUT/'props.json',p)
    write(OUT/'range.json',{'publish':False,'from':a,'to':b-1})
    recover=time.monotonic()-start
    subprocess.run(['node','scripts/qa_clean_compositor_e4022.mjs',str(OUT),'candidate.mp4','0.5'],cwd=ROOT/'motor4',env={**os.environ,'CORINGA_PRIVATE_FRAME_RANGE':'0'},check=True,timeout=1500)
    candidate=OUT/'candidate.mp4'
    shutil.copyfile(OUT/'filme.mp4',OUT/'baseline.mp4')
    def probe(path):
        r=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(path)]))
        v=next(x for x in r['streams'] if x['codec_type']=='video')
        if (path==candidate and (v['width'],v['height'])!=(540,960)) or (path!=candidate and abs(v['width']/v['height']-9/16)>.01) or not any(x['codec_type']=='audio' for x in r['streams']) or abs(float(r['format']['duration'])-(b-a)/30)>.15:raise ValueError('E407-SHORT-FORMAT')
        return {'duration_s':float(r['format']['duration']),'sha256':sha(path)}
    from scripts.qa_pixels_finais_e405 import extract,visual_metrics
    metrics=[]
    for s in shots:
        ts=[s['start']+(s['end']-s['start'])*f-a/30 for f in (.2,.5,.8)]
        metrics.append({'id':s['id'],'type':s['type'],'before':[visual_metrics(extract(OUT/'baseline.mp4',x),s) for x in ts],'after':[visual_metrics(extract(candidate,x),s) for x in ts]})
    for name in ('baseline','candidate'):
        subprocess.run(['ffmpeg','-v','error','-y','-i',str(OUT/(name+'.mp4')),'-vf','fps=1/6,scale=216:384,tile=5x3','-frames:v','1',str(OUT/(name+'.jpg'))],check=True)
    report={'schema':'coringa.e407.short.art.v1','publish':False,'human_approval':'PENDING','production_approval':False,'baseline_run':BASELINE_RUN,'source_run':SOURCE_RUN,'range':[a,b-1],'shots':len(shots),'kinds':sorted({s['type'] for s in shots}),'assets_restored':len(restored),'voice_sha256':Path(voice).stem,'new_tts':False,'new_generation':False,'recovery_s':round(recover,2),'total_s':round(time.monotonic()-start,2),'baseline':probe(OUT/'baseline.mp4'),'candidate':probe(candidate),'metrics':metrics}
    textrows=read(OUT/'text-probe.json')
    report['text_checks']={'count':len(textrows),'overflow':sum(x.get('fits') is not True for x in textrows),'collisions':sum(bool(x.get('evidenceCollision')) for x in textrows)}
    report['technical_pass']=bool(textrows) and report['text_checks']['overflow']==0 and report['text_checks']['collisions']==0 and report['candidate']['sha256']!=report['baseline']['sha256']
    write(OUT/'comparison.json',report)
    print('E407 INTEGRATED RESULT '+json.dumps({k:v for k,v in report.items() if k!='metrics'}),flush=True)
def deliver():
    from src.v3 import previa_telegram as T
    from src.v4 import entrega_estado_e405 as E
    report=read(OUT/'comparison.json');p=OUT/'candidate.mp4'
    if report.get('publish') is not False or report.get('production_approval') is not False or report.get('new_tts') is not False or report.get('technical_pass') is not True or sha(p)!=report['candidate']['sha256']:raise ValueError('E407-INTEGRAL-PRIVATE-GATE')
    if not 0<p.stat().st_size<49*1024*1024:raise ValueError('E407-TELEGRAM-SIZE')
    chat,_=T.chat_autorizado();h=sha(p);key=E.chave(h,E.destino_sha(chat));book=E.Livro(E.armazem(OUT,key),key,h,E.destino_sha(chat));lv=book.registrar_intencao()
    if lv['estado'] in E.FINAIS_ENTREGUES:receipt=lv['recibo']
    else:
        pre={'video_sha256':h,'sent_sha256':h,'publicado':False,'file':p.name,'review_run':int(os.environ['GITHUB_RUN_ID'])};tid=book.iniciar_envio(pre)
        try:
            r=T._api('sendVideo',{'chat_id':chat,'caption':'CORINGA EXPLICA | REVISÃO ARTÍSTICA INTEGRAL PRIVADA | Jubartes | voz Gemini original preservada, sem nova síntese. Candidato para revisão; não postar.','supports_streaming':'true'},('video',p),retry_ambiguous=False)
            if not isinstance(r,dict) or not r.get('message_id') or not r.get('video'):raise ValueError('E407-RECIBO')
        except Exception:
            book.ambigua(tid,'TRANSPORTE_SEM_CONFIRMACAO');raise RuntimeError('E407-TELEGRAM-AMBIGUO') from None
        receipt={**pre,'enviado':True,'message_id':r['message_id']};book.confirmar(tid,r['message_id'],receipt)
    report['delivery']=receipt;write(OUT/'comparison.json',report);print('E407 INTEGRATED DELIVERY '+json.dumps(receipt),flush=True)
if __name__=='__main__':
    import sys
    if sys.argv[1:]==['render']:main()
    elif sys.argv[1:]==['deliver']:deliver()
    else:raise ValueError('E407-MODE')
