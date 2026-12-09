"""Real preserved-film comparison, private. No acquisition or TTS.
Baseline is the exact owner-rejected film; source is the checkpoint that
actually produced its preserved narration, not the replay's own run ID.
"""
import hashlib,json,subprocess
from collections import Counter
from pathlib import Path
from scripts.qa_pixels_finais_e405 import sha,extract,visual_metrics
from scripts.retomar_lancamento_e406 import localizar_por_tag
from scripts.qa_recuperar_cofre_e405 import TransporteHistorico

BASELINE_RUN=48272780955
BASELINE_SHA='e103f124c1ac5718289ac193f200dc5a52cb2e5f71b15ff8c8983c5a76672680'
BASELINE_PROPS_SHA='956b35e0688480c2e3de7423b8134be9fdcd3e5e464be19f27da3777743de54d'
SOURCE_RUN=48228643950
SOURCE_COMMIT='1a567a3b16a4'

def validar_pedido(doc):
    if (doc.get('case')!='jubartes' or doc.get('run_id')!=SOURCE_RUN or doc.get('commit')!=SOURCE_COMMIT
        or doc.get('publish') is not False or doc.get('id')!='e406-artistica-jubartes-48272780955'):
        raise ValueError('E406-ART-PEDIDO-EXATO')

def ler(p):return json.loads(Path(p).read_text())
def write(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2))

def pcm_sha(wav):
    h=hashlib.sha256()
    p=subprocess.Popen(['ffmpeg','-v','error','-xerror','-i',str(wav),'-map','0:a:0','-ar','48000','-ac','1','-f','s16le','-'],stdout=subprocess.PIPE)
    for chunk in iter(lambda:p.stdout.read(1<<20),b''):h.update(chunk)
    if p.wait()!=0:raise ValueError('E406-ART-PCM')
    return h.hexdigest()

def preparar_baseline(client,stage):
    stage=Path(stage)
    src=stage/'voz-preservada'/'narracao48k-raw.wav'
    if not src.is_file():raise ValueError('E406-ART-VOZ-PRESERVADA-AUSENTE')
    d=stage/'baseline-artistica';d.mkdir(exist_ok=True)
    tag=f'review-e406-integral-jubartes-{BASELINE_RUN}-1'
    t=TransporteHistorico(client,localizar_por_tag(client,tag,paginas=10),tag)
    for name in ('filme.mp4','props.json','qa.json','narracao48k.wav'):
        t.baixar(name,d/name)
    p=ler(d/'props.json');q=ler(d/'qa.json')
    if (sha(d/'filme.mp4')!=BASELINE_SHA or sha(d/'props.json')!=BASELINE_PROPS_SHA or q.get('video_sha256')!=BASELINE_SHA
        or q.get('props_sha256')!=BASELINE_PROPS_SHA or q.get('publish') is not False or p.get('private_review_only') is not True):
        raise ValueError('E406-ART-BASELINE-HASH')
    write(stage/'origem-replay-artistico.json',{'publish':False,'baseline_run':BASELINE_RUN,'source_run':SOURCE_RUN,'baseline_sha256':BASELINE_SHA,'baseline_props_sha256':BASELINE_PROPS_SHA,
        'raw_voice_pcm_sha256':pcm_sha(src),'baseline_master_pcm_sha256':pcm_sha(d/'narracao48k.wav'),'prior_human_review':'REJECTED'})

def confirmar_voz(stage):
    stage=Path(stage);r=ler(stage/'origem-replay-artistico.json');reuse=ler(stage/'voz-reaproveitamento-e406.json')
    if reuse.get('reaproveitada') is not True or pcm_sha(stage/'narracao48k-raw.wav')!=r['raw_voice_pcm_sha256']:
        raise ValueError('E406-ART-VOZ-ALTERADA')
    r['raw_voice_unchanged']=True
    r['master_audio_unchanged']=pcm_sha(stage/'narracao48k.wav')==r['baseline_master_pcm_sha256']
    # Same underlying utterance, no new voice or retiming. A different master
    # is disclosed, not mistaken for different spoken content.
    write(stage/'origem-replay-artistico.json',r)

def metricas(props,video):
    shots=props['shots'];assets=Counter(s.get('asset') for s in shots if s.get('type')=='video')
    rows=[]
    for s in shots:
        # Actual decoded sample at three different times per shot.
        ts=[s['start']+(s['end']-s['start'])*x for x in (.2,.5,.8)]
        m=[visual_metrics(extract(video,t),s) for t in ts]
        rows.append({'id':s['id'],'kind':s['type'],'asset':s.get('asset'),'span_s':round(s['end']-s['start'],3),'samples':m,
                     'animation_sha256':(s.get('animation_proof') or {}).get('sha256')})
    return {'duration_s':props['duracao'],'shots':len(shots),'video_originals':len(assets),'repeated_video_shots':sum(max(0,n-1) for n in assets.values()),
        'max_video_reuse':max(assets.values(),default=0),'rows':rows}

def comparar(stage):
    stage=Path(stage);d=stage/'baseline-artistica'
    if not (stage/'filme.mp4').is_file() or not (stage/'qa.json').is_file():raise ValueError('E406-ART-SEM-BINARIO')
    q=ler(stage/'qa.json');props=ler(stage/'props.json');prior=ler(d/'props.json')
    if q.get('video_sha256')!=sha(stage/'filme.mp4') or q.get('props_sha256')!=sha(stage/'props.json'):raise ValueError('E406-ART-CANDIDATO-HASH')
    if q.get('publish') is not False or props.get('private_review_only') is not True:raise ValueError('E406-ART-CANDIDATO-ESCOPO')
    before=metricas(prior,d/'filme.mp4');after=metricas(props,stage/'filme.mp4')
    prior_native={s.get('animation_sha256') for s in before['rows'] if s.get('animation_sha256')}
    retained=[s['id'] for s in after['rows'] if s.get('animation_sha256') in prior_native]
    r={'schema':'coringa.art.replay.comparison.v1','publish':False,'human_approval':'PENDING','baseline_run':BASELINE_RUN,
       'baseline_sha256':BASELINE_SHA,'candidate_sha256':q['video_sha256'],'voice':ler(stage/'origem-replay-artistico.json'),
       'before':before,'after':after,'unchanged_animations':retained,'final_pixel_review':q.get('pixel_review_status'),'candidate_changed':q['video_sha256']!=BASELINE_SHA,
       'interpretation':'Métricas de pixels e repetição são diagnóstico, não homologação artística.'}
    write(stage/'comparacao-artistica.json',r)
    if not r['candidate_changed']:raise ValueError('E406-ART-FILME-IDENTICO-AO-REPROVADO')
    print('E406 ART COMPARACAO '+json.dumps({'publish':False,'before':{k:v for k,v in before.items() if k!='rows'},'after':{k:v for k,v in after.items() if k!='rows'},'unchanged_animations':retained,'raw_voice_unchanged':r['voice']['raw_voice_unchanged'],'pixel_review':r['final_pixel_review'],'human_approval':'PENDING'}),flush=True)
