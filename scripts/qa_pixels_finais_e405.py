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
    times=[round(a+(b-a)*f,6) for f in (.15,.50,.85)]
    from src.v4.formatos.foco_postvoice_e407 import focus_sequence
    for focus in focus_sequence(s):
        # Sample the actual highlight at its measured word, not only generic
        # scene fractions which may miss a short explanatory gesture.
        anchor=a+focus['anchor']['at']
        mid=a+(focus['start_frame']+focus['end_frame']-1)/60
        if not a<=anchor<b or not a<=mid<b:raise ValueError('E407-FOCUS-PIXEL-TIME')
        times=sorted(set(times+[round(anchor,6),round(mid,6)]))
    mark=s.get('documentary_observed_focus')
    if mark:
        anchor=a+mark['anchor']['at']
        if not a<=anchor<b:raise ValueError('E407-OBSERVED-PIXEL-TIME')
        times=sorted(set(times+[round(anchor,6)]))
    return times
def extract(video,t):
    return subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(video),'-frames:v','1','-f','image2pipe','-vcodec','mjpeg','-q:v','3','pipe:1'],timeout=45)
def visual_metrics(jpeg,shot):
    """Decoded-pixel diagnostics; dark footage is NOT a reason for failure.
    Native clean-stage diagnostics exclude the reserved outer text lanes.
    They are evidence for review, never a proxy for artistic approval.
    """
    import cv2
    import numpy as np
    image=cv2.imdecode(np.frombuffer(jpeg,dtype=np.uint8),cv2.IMREAD_COLOR)
    if image is None or image.ndim!=3:raise ValueError('E406-ART-PIXEL-DECODE')
    h,w=image.shape[:2]
    image=cv2.resize(image,(270,480),interpolation=cv2.INTER_AREA)
    dark=image.max(axis=2)<=18
    out={'decoded_dimensions':[w,h],'near_black_fraction':round(float(dark.mean()),4)}
    proof=shot.get('animation_proof') or {}
    if shot.get('type')=='animation_clip' and proof.get('clean_layout')=='E402_EXPANDED_TAIWAN_PRIVATE' and str(proof.get('renderer','')).startswith(('native_e405_','external_e406_')):
        stage=image[114:336]
        mask=stage.max(axis=2)>38
        # Ignore tiny isolated pixels when describing the bounds of visible ink.
        rows=np.flatnonzero(mask.mean(axis=1)>=.025)
        cols=np.flatnonzero(mask.mean(axis=0)>=.025)
        out['native_stage']={'visible_ink_fraction':round(float(mask.mean()),4),
            'ink_width_fraction':round(float((cols[-1]-cols[0]+1)/mask.shape[1]),4) if len(cols) else 0.,
            'ink_height_fraction':round(float((rows[-1]-rows[0]+1)/mask.shape[0]),4) if len(rows) else 0.}
    return out

def editorial_context(props,plan,shot):
    """Supply the actual planned subject, narrative context and reuse history.
    Identical asset IDs only indicate reuse, not a repeated time interval.
    """
    shots=props['shots'];i=next(i for i,s in enumerate(shots) if s['id']==shot['id'])
    needs={n['id']:n for n in plan.get('necessidades_direcao',[])}
    def brief(s):
        n=needs.get(s['id'],{})
        spoken=[]
        for g in props.get('documentary_captions',[]):
            if g['start']<s['end'] and g['end']>s['start']:
                spoken.extend(w['w'] for w in g['words']
                              if w.get('s',g['start'])<s['end'] and w.get('e',g['end'])>s['start'])
        return {'id':s['id'],'kind':s['type'],'headline':s.get('headline'),
                'lead':s.get('lead'),'source_in_seconds':s.get('source_in_seconds'),
                'start':s['start'],'end':s['end'],'measured_caption_text':' '.join(spoken),
                'factual_ids':n.get('fatos',[]),'visual_obligation':n.get('mostrar')}
    asset=shot.get('asset')
    return {'documentary_title':plan.get('titulo'),'scene':brief(shot),
            'previous':brief(shots[i-1]) if i else None,'next':brief(shots[i+1]) if i+1<len(shots) else None,
            'same_asset_scenes':[brief(s) for s in shots if asset and s.get('asset')==asset and s['id']!=shot['id']],
            'native_renderer':(shot.get('animation_proof') or {}).get('renderer'),
            'explanatory_focus':shot.get('documentary_explanatory_focus'),
            'additional_foci':shot.get('documentary_additional_foci',[]),
            'observed_focus':shot.get('documentary_observed_focus'),
            'factual_role':next((n.get('papel_visual') for n in plan.get('necessidades_direcao',[]) if n['id']==shot['id']),None)}

ART_REVIEW="""CRITÉRIO EDITORIAL DO MOTOR (não confundir passagem técnica com qualidade).
A marca e card precisam formar hierarquia legível, com o tema do documentário claro na abertura. Quando a legenda estiver oculta, reprove transcrição contínua na imagem. Preserve rótulos factuais em português e a evidência original. Não trate nomes de etapas internas como títulos editoriais. Preserve textos de atribuição realmente obrigatórios; não confunda uma fonte científica em inglês com uma boa composição em português.
A identidade visual não passa por existir uma marca: exija hierarquia clara, rótulos legíveis sem esconder a evidência, créditos discretos, transições que preservem continuidade e ocupação máxima compatível com a evidência. Se um plano horizontal precisa ser integral, não ordene cortar a informação; sinalize substituição por outro material adequado ou reflow real. Compare os planos adjacentes; não aprove uma sucessão de miniaturas, cartões ou recortes descontextualizados. Aproveitamento: observe o espaço visual efetivo dos referentes, não a caixa declarada do clipe. Reprove composição com faixas/áreas vazias evitáveis ou objeto pequeno sem justificativa factual. As métricas near_black_fraction e native_stage são sinais de diagnóstico, NÃO percentuais mínimos: cenas naturalmente escuras, rótulos e linhas finas podem ser legítimos. Não recomende corte que destrua informação ou atribuição.
Em um esquema explicativo, identifique o objeto/agente, o mecanismo/causa e a consequência reconhecíveis nos pixels. Formas abstratas, caixas, círculos ou partículas sem correspondência compreensível com a ação são FAIL em quality e semantic, ainda que se movam, tenham rótulos ou satisfaçam o limiar de movimento. Um desenho simples pode passar se explica inequivocamente o fato; não invente anatomia, escala, nem mecanismo. Uma trajetória geográfica deve usar referência espacial fundamentada, não dois retângulos genéricos.
Se houver foco explicativo, verifique CADA marca no instante da respectiva palavra, se preserva o mecanismo, não encobre a peça e acrescenta explicação distinta. Reprove marca decorativa ou alvo incorreto.
Compare a fala medida de cada plano com anterior e seguinte e com suas obrigações factuais. Reprove em semantic se a nova cena apenas repetir a mesma explicação com outro ângulo, sem uma etapa, relação ou observação nova; retomada de contexto ou continuidade do mesmo fato é legítima quando a nova imagem explica algo distinto. Não suponha duração de silêncio por ausência de legenda nem aprovação auditiva por amostras de pixels.\nEm filmagem, verifique se a ação realmente aparece; uma imagem representativa não prova uma ação específica. Miniaturas científicas e mosaicos só passam se os detalhes relevantes forem legíveis e explicados. Se o mesmo arquivo aparece em outros planos, procure ganho informativo concreto; intervalos diferentes não garantem variedade editorial.
Na observação identifique a evidência que sustenta o julgamento (objeto visível, ação e composição); não aceite elogio genérico ou apenas a existência de marca e legenda. Em caso de insuficiência visível, marque a regra FAIL. A revisão por amostras continua sem equivaler a homologação humana.
"""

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
                sample={'at':t,'sha256':hashlib.sha256(b).hexdigest()}
                if props.get('documentary_contract_version'):
                    sample['visual_metrics']=visual_metrics(b,s)
                samples.append(sample);imgs.append(b)
            spec.append({'id':s['id'],'kind':s['type'],'need':needs.get(s['id'],{}).get('mostrar') or s.get('headline') or s.get('subject'),
                         'samples':samples,'editorial_context':editorial_context(props,plan,s)})
        instruction="""Você é o fiscal interno de qualidade do Coringa Explica. Veja as imagens FINAIS realmente decodificadas, amostras por cena, na ordem informada (três padrão, mais o instante da palavra e centro do destaque quando houver foco explicativo). Não aprove por existir um arquivo. Avalie identidade Taiwan (marca CORINGA EXPLICA, textos editoriais legíveis, sem títulos duplicados/colisões), enquadramento (aproveitar espaço sem cortar informação, sem faixas vazias evitáveis), fidelidade à necessidade factual (não inventar ação nem aceitar imagens genéricas como prova específica), qualidade (sem quadros pretos, gráfico rudimentar, aparência de slide vazio, distorção ou animação incompreensível). Não exija movimento de uma foto, nem trate amostras como prova de continuidade. Se não puder verificar, marque FAIL. Cada regra deve ser PASS ou FAIL e explique evidência visível concreta. JSON {"scenes":[{"id":"id fornecido","identity":"PASS|FAIL","legibility":"PASS|FAIL","composition":"PASS|FAIL","semantic":"PASS|FAIL","quality":"PASS|FAIL","observation":"descrição concreta do que está visível e de qualquer falha"}]}. CENAS: """+json.dumps(spec,ensure_ascii=False)+'\n'+ART_REVIEW
        if props.get('documentary_hide_closed_captions') is True:
            instruction+='\nLEGENDAS OCULTAS. A fala medida serve apenas para conferir a imagem e o instante dos destaques. Reprove legendas contínuas sobrepostas e avisos de imagem ilustrativa.'
        answer=ask(instruction,imgs)
        data=answer.get('scenes') if isinstance(answer,dict) else None
        if not isinstance(data,list) or len(data)!=len(group) or any(not isinstance(x,dict) for x in data) or {x.get('id') for x in data}!={s['id'] for s in group}:raise ValueError('E405-PIXEL-RESPONSE')
        by={x['id']:x for x in data}
        for s in spec:
            x=by[s['id']]
            if any(x.get(k) not in ('PASS','FAIL') for k in RULES) or not isinstance(x.get('observation'),str) or len(x['observation'].strip())<25:raise ValueError('E405-PIXEL-RULES')
            rules={k:x[k] for k in RULES}
            observation=x['observation']
            if any(sample.get('visual_metrics',{}).get('near_black_fraction',0)>=.995 for sample in s['samples']):
                rules['quality']='FAIL'
                observation+=' | Fiscal determinístico: quadro amostrado praticamente preto, independente do parecer assistido.'
            rows.append({**s,'rules':rules,'observation':observation,'status':'PASS' if all(v=='PASS' for v in rules.values()) else 'FAIL'})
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
def accounted_ask(prompt,images,*,rota=None):
    from src import gemini,caixa
    from src.v4 import orcamento_visao as OV
    name=os.environ['CORINGA_AUTORIZACAO_VISAO']
    balance=OV.saldo(name)
    if caixa.faturamento('gemini')!='cota' or balance.get('politica')!='CONTABILIZACAO_SEM_COTA' or balance.get('reservas_nao_liquidadas'):raise ValueError('E405-PIXEL-RESOURCE')
    os.environ['CORINGA_VISAO_MAX_TENTATIVAS']=str(balance['max_operacoes_por_chamada'])
    ticket=OV.reservar(name,'geral');telemetry=[]
    try:out=gemini.json_visao(prompt,images,leve=True,telemetria=telemetry,**({'rota':rota} if rota is not None else {}))
    except Exception as exc:
        OV.liquidar(name,ticket['id'],operacoes=max(1,len(telemetry)),ok=False,motivo=type(exc).__name__);raise
    OV.liquidar(name,ticket['id'],operacoes=max(1,len(telemetry)),ok=True,tokens=sum((r.get('tokens') or {}).get('total_token_count') or 0 for r in telemetry))
    return out
def main():
    root=Path(sys.argv[1]);video=root/'filme.mp4';props=root/'props.json';out=root/'qa-pixels-finais.json'
    qa=json.loads((root/'qa.json').read_text());p=json.loads(props.read_text());plan=json.loads((root/'plano.json').read_text())
    try:
        if qa.get('video_sha256')!=sha(video) or qa.get('props_sha256')!=sha(props):raise ValueError('E405-PIXEL-HASH')
        from scripts.amostras_finais_e429 import extract_many
        samples=extract_many(video,[t for s in p['shots'] for t in sample_times(s)])
        local=os.getenv('CORINGA_E426_LOCAL_DIR')
        if local:
            from scripts.revisao_render_e431 import local_review
            diagnostic=local_review(root,local,p,plan,samples)
            if diagnostic['flagged']:raise ValueError('E431_LOCAL_RECHECK')
        if os.getenv('CORINGA_E414_DEFER_PIXEL_REVIEW')=='1':
            r={'schema':SCHEMA,'publish':False,'status':'PENDING','human_approval':'PENDING','scenes':[]}
        else:r=assess(p,plan,video,accounted_ask,frame=lambda _,t:samples[t])
    except Exception as exc:r={'schema':SCHEMA,'publish':False,'status':'FAIL','reason':str(exc) if str(exc).startswith('E431_') else type(exc).__name__,'human_approval':'PENDING','scenes':[]}
    r.update(video_sha256=sha(video),props_sha256=sha(props))
    out.write_text(json.dumps(r,ensure_ascii=False,indent=2));qa.update(pixel_review_status=r['status'],pixel_review_sha256=sha(out))
    (root/'qa.json').write_text(json.dumps(qa,indent=2))
    if r['status']=='PENDING':return
    if r['status']!='PASS':raise SystemExit('E405: qualidade visual amostrada reprovada; entrega bloqueada')
    validate(r,p,sha(video),sha(props))
if __name__=='__main__':main()
