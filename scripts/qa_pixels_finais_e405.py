"""Inspect actual decoded final-film samples, never a render manifest alone.
This is a sampled private quality gate, not continuous human approval.
"""
import hashlib,json,math,os,re,subprocess,sys
from pathlib import Path
SCHEMA='coringa.final.pixel_review.v1'
RULES=('identity','legibility','composition','semantic','quality')
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def sample_times(s):
    a,b=s['start'],s['end']
    if not all(type(x) in (int,float) and math.isfinite(x) for x in (a,b)) or b<=a:raise ValueError('E405-PIXEL-TIME')
    return [round(a+(b-a)*f,6) for f in (.15,.50,.85)]
def extract(video,t):
    return subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(video),'-frames:v','1','-f','image2pipe','-vcodec','mjpeg','-q:v','3','pipe:1'],timeout=45)
def assess(props,plan,video,ask,frame=extract):
    shots=props['shots'];needs={n['id']:n for n in plan.get('necessidades_direcao',[])}
    if not shots or len({s['id'] for s in shots})!=len(shots):raise ValueError('E405-PIXEL-IDS')
    rows=[]
    for start in range(0,len(shots),3):
        group=shots[start:start+3];imgs=[];spec=[]
        for s in group:
            times=sample_times(s);samples=[]
            for t in times:
                b=frame(video,t)
                if not isinstance(b,bytes) or not b.startswith(b'\xff\xd8'):raise ValueError('E405-PIXEL-DECODE')
                samples.append({'at':t,'sha256':hashlib.sha256(b).hexdigest()});imgs.append(b)
            spec.append({'id':s['id'],'kind':s['type'],'need':needs.get(s['id'],{}).get('mostrar') or s.get('headline') or s.get('subject'),
                         'samples':samples})
        instruction="""Você é o fiscal interno de qualidade do Coringa Explica. Veja as imagens FINAIS realmente decodificadas, três imagens consecutivas por cena, na ordem informada. Não aprove por existir um arquivo. Avalie identidade Taiwan (marca CORINGA EXPLICA, textos/legendas legíveis, sem títulos duplicados/colisões), enquadramento (aproveitar espaço sem cortar informação, sem faixas vazias evitáveis), fidelidade à necessidade factual (não inventar ação nem aceitar imagens genéricas como prova específica), qualidade (sem quadros pretos, gráfico rudimentar, aparência de slide vazio, distorção ou animação incompreensível). Não exija movimento de uma foto, nem trate amostras como prova de continuidade. Se não puder verificar, marque FAIL. Cada regra deve ser PASS ou FAIL e explique evidência visível concreta. JSON {"scenes":[{"id":"id fornecido","identity":"PASS|FAIL","legibility":"PASS|FAIL","composition":"PASS|FAIL","semantic":"PASS|FAIL","quality":"PASS|FAIL","observation":"descrição concreta do que está visível e de qualquer falha"}]}. CENAS: """+json.dumps(spec,ensure_ascii=False)
        answer=ask(instruction,imgs)
        data=answer.get('scenes') if isinstance(answer,dict) else None
        if not isinstance(data,list) or len(data)!=len(group) or any(not isinstance(x,dict) for x in data) or {x.get('id') for x in data}!={s['id'] for s in group}:raise ValueError('E405-PIXEL-RESPONSE')
        by={x['id']:x for x in data}
        for s in spec:
            x=by[s['id']]
            if any(x.get(k) not in ('PASS','FAIL') for k in RULES) or not isinstance(x.get('observation'),str) or len(x['observation'].strip())<25:raise ValueError('E405-PIXEL-RULES')
            rows.append({**s,'rules':{k:x[k] for k in RULES},'observation':x['observation'],'status':'PASS' if all(x[k]=='PASS' for k in RULES) else 'FAIL'})
    return {'schema':SCHEMA,'publish':False,'review_method':'ASSISTED_DECODED_FRAME_SAMPLES','continuous_pixel_review':False,'human_approval':'PENDING','scenes':rows,'status':'PASS' if all(r['status']=='PASS' for r in rows) else 'FAIL'}
def validate(report,props,video_sha,props_sha):
    if report.get('schema')!=SCHEMA or report.get('publish') is not False or report.get('video_sha256')!=video_sha or report.get('props_sha256')!=props_sha or report.get('status')!='PASS' or report.get('human_approval')!='PENDING' or report.get('continuous_pixel_review') is not False or report.get('review_method')!='ASSISTED_DECODED_FRAME_SAMPLES':raise ValueError('E405-PIXEL-REVIEW')
    rows=report.get('scenes') or [];shots=props['shots']
    if len(rows)!=len(shots) or [r.get('id') for r in rows]!=[s['id'] for s in shots]:raise ValueError('E405-PIXEL-IDS')
    for r,s in zip(rows,shots):
        if r.get('kind')!=s['type'] or r.get('status')!='PASS' or set(r.get('rules',{}))!=set(RULES) or any(r['rules'][k]!='PASS' for k in RULES) or len(str(r.get('observation') or '').strip())<25:raise ValueError('E405-PIXEL-REJECTED')
        samples=r.get('samples') or []
        if [x.get('at') for x in samples]!=sample_times(s) or any(not re.fullmatch('[a-f0-9]{64}',str(x.get('sha256') or '')) for x in samples):raise ValueError('E405-PIXEL-SAMPLES')
    return True
def accounted_ask(prompt,images):
    from src import gemini,caixa
    from src.v4 import orcamento_visao as OV
    name=os.environ['CORINGA_AUTORIZACAO_VISAO']
    balance=OV.saldo(name)
    if caixa.faturamento('gemini')!='cota' or balance.get('politica')!='CONTABILIZACAO_SEM_COTA' or balance.get('reservas_nao_liquidadas'):raise ValueError('E405-PIXEL-RESOURCE')
    os.environ['CORINGA_VISAO_MAX_TENTATIVAS']=str(balance['max_operacoes_por_chamada'])
    ticket=OV.reservar(name,'geral');telemetry=[]
    try:out=gemini.json_visao(prompt,images,leve=True,telemetria=telemetry)
    except Exception as exc:
        OV.liquidar(name,ticket['id'],operacoes=max(1,len(telemetry)),ok=False,motivo=type(exc).__name__);raise
    OV.liquidar(name,ticket['id'],operacoes=max(1,len(telemetry)),ok=True,tokens=sum((r.get('tokens') or {}).get('total_token_count') or 0 for r in telemetry))
    return out
def main():
    root=Path(sys.argv[1]);video=root/'filme.mp4';props=root/'props.json';out=root/'qa-pixels-finais.json'
    qa=json.loads((root/'qa.json').read_text());p=json.loads(props.read_text());plan=json.loads((root/'plano.json').read_text())
    try:
        if qa.get('video_sha256')!=sha(video) or qa.get('props_sha256')!=sha(props):raise ValueError('E405-PIXEL-HASH')
        r=assess(p,plan,video,accounted_ask)
    except Exception as exc:r={'schema':SCHEMA,'publish':False,'status':'FAIL','reason':type(exc).__name__,'human_approval':'PENDING','scenes':[]}
    r.update(video_sha256=sha(video),props_sha256=sha(props))
    out.write_text(json.dumps(r,ensure_ascii=False,indent=2));qa.update(pixel_review_status=r['status'],pixel_review_sha256=sha(out))
    (root/'qa.json').write_text(json.dumps(qa,indent=2))
    if r['status']!='PASS':raise SystemExit('E405: qualidade visual amostrada reprovada; entrega bloqueada')
    validate(r,p,sha(video),sha(props))
if __name__=='__main__':main()
