"""Pre-render editorial triage. Structural evidence, never an aesthetic verdict.
A normal photo, its camera zoom and text cues are not an explanatory event.
Keep laboratory replays possible; gate NEW narrated shorts in E254 before TTS.
"""
import math
from . import filme_editorial as F

def direcao_explicativa(shot,need,media):
    """Describe what still needs evidence; never grant a renderer or infer causality."""
    role=need.get('papel_visual','a_definir')
    kind=shot['type']
    detail=F.detalhe_fotografico(shot,media,media.get('expected_sha256')) if kind=='photo' else None
    if role=='detalhe':
        state='CANDIDATO_DESTAQUE_OBSERVADO' if detail else 'REVISAR_REGIAO_ESPECIFICA'
    elif role=='comparacao':
        state='REVISAR_PARES_E_CRITERIO_COMUM'
    elif role=='mecanismo':
        state='REVISAR_ETAPAS_E_RELACOES_FUNDAMENTADAS'
    elif role=='consequencia':
        state='REVISAR_CONSEQUENCIA_VISIVEL_SEM_INFERIR_CAUSA'
    elif role=='localizacao':
        state='REVISAR_VINCULO_GEOGRAFICO'
    elif role=='acao':
        state='REVISAR_ACAO_NOS_PIXELS_E_NO_TEMPO'
    elif role=='estrutura':
        state='REVISAR_ELEMENTOS_E_RELACAO_ESPACIAL'
    else:
        state='REVISAR_CONTRIBUICAO_A_NARRATIVA'
    return {'necessidade_id':shot['id'],'fatos':need.get('fatos',[]),'mostrar':need.get('mostrar'),
            'papel_visual':role,'estado':state,'tipo_atual':kind,
            'evidencia_visual':need.get('evidencia_visual'),
            'destaque_candidato':detail is not None,'aprovacao_editorial':False,
            'autoriza_animacao':False,'publicar':False}


def tarefas_ancoragem(plan,motion_candidates):
    """Route a factual visual obligation to existing review, not to a template.
    A task is not a verified region, nor permission to request paid vision.
    """
    shots={s['id']:s for s in plan['shots']};media=plan.get('media',{})
    out=[]
    for d in motion_candidates:
        if d.get('status')!='CHART_CANDIDATE':continue
        claim=d.get('claim') or {}
        if claim.get('shape') not in ('scalar','interval','area'):continue
        sid=d['need_id'];s=shots.get(sid,{})
        m=media.get(s.get('asset'),{})
        kind=s.get('type')
        action='REVISAR_REFERENTE_E_REGIOES_LIVRES' if kind in ('photo','video') else 'REVISAR_CAPACIDADE_NATIVA_SEM_SUBSTITUIR_EVIDENCIA'
        out.append({'id':sid,'fact_id':d.get('fact_id'),'kind':kind,'action':action,
                    'sha256':m.get('expected_sha256'),'source_in':s.get('source_in_seconds',0),
                    'duration_s':s.get('end',0)-s.get('start',0),
                    'required':['target','protected','overlay_safe_regions','crop_candidates','review_ref'],
                    'publish':False,'authorize_vision':False,'authorize_crop':False})
    return out

def diagnosticar(plan):
    shots=plan['shots'];media=plan.get('media',{})
    if not shots:raise ValueError('E306-SEM-CENAS')
    from . import imersao_documental_e328 as I
    needs={n['id']:n for n in plan.get('necessidades_direcao',[])}
    rows=[];explanation=[];total=0.;passive=0.;run=0.;longest=0.
    for shot in shots:
        a,b=shot['start'],shot['end'];span=b-a
        if not math.isfinite(span) or span<=0:raise ValueError('E306-TEMPO')
        m=media.get(shot.get('asset'),{});kind=shot['type']
        # Authored graphics and other renderers are candidates for explanation,
        # NOT proof of their semantic correctness; existing gates remain mandatory.
        static=kind=='photo' and m.get('original_graphic') is not True
        if static:passive+=span;run+=span;longest=max(run,longest)
        else:run=0.
        total+=span
        w,h=m.get('width'),m.get('height');potential=None;crop=None
        if type(w) is int and type(h) is int and min(w,h)>0 and kind in ('photo','video'):
            potential=I.fracao_integral(w,h)
            if static:crop=F.propor_recorte_foto(shot,m,(w,h))
        n=needs.get(shot['id']) or {}
        explanation.append(direcao_explicativa(shot,n,m))
        rows.append({'id':shot['id'],'start':a,'end':b,'kind':kind,
            'fatos':n.get('fatos',[]),'mostrar':n.get('mostrar'),'papel_visual':n.get('papel_visual','a_definir'),
            'evidencia_visual':n.get('evidencia_visual'),'preferencia_midia':n.get('preferencia_midia','adequada_ao_fato'),
            'passive_photo':static,'integral_canvas_fraction':potential,
            'observed_photo_crop_candidate':crop is not None,
            'observed_crop_candidate_fraction':I.potencial_recorte(shot,m,crop),
            'needs':['BUSCAR_ACAO_OU_DEMONSTRACAO_PERTINENTE','AVALIAR_IMERSAO_SEM_PERDA'] if static else ['VERIFICAR_O_QUE_OS_PIXELS_DEMONSTRAM']})
    immersion=I.diagnosticar(plan,rows)
    from .fiscal_progressao import revisar_ganho_semantico
    semantic_review=revisar_ganho_semantico(plan)
    all_passive=all(r['passive_photo'] for r in rows)
    issues=[]
    if all_passive:issues.append('SLIDESHOW_PASSIVO_INTEGRAL')
    if longest>8:issues.append('SEQUENCIA_FOTOGRAFICA_LONGA_REVISAR')
    if rows[0]['passive_photo']:issues.append('GANCHO_VISUAL_REVISAR')
    if semantic_review:issues.append('REVISAR_GANHO_SEMANTICO')
    pairs=plan.get('comparacoes_documentais') or []
    tasks=tarefas_replanejamento(rows)
    from .motion_direcao_e3884 import fila_plano,relacoes_plano
    motion_candidates=fila_plano(plan)
    return {'schema':'coringa.short.triage.v1','imersao_documental':immersion,'tarefas_replanejamento':tasks,'revisao_ganho_semantico':semantic_review,'direcao_explicativa':explanation,'motion_intake':plan.get('motion_intake'),'motion_candidates':motion_candidates,'motion_attachment_tasks':tarefas_ancoragem(plan,motion_candidates),'motion_relations':relacoes_plano(plan,motion_candidates),'comparacoes_documentais':pairs,'publicar':False,
        'pronto_para_analise_visual':not all_passive,'editorial_approval':False,
        'rendered_coverage_verified':False,'status':'REPLANEJAR' if all_passive else 'REVISAR',
        'duration_s':round(total,3),'passive_photo_s':round(passive,3),
        'longest_passive_s':round(longest,3),'issues':issues,'shots':rows,
        'remediation':'Priorizar filmagem pertinente, comparação real, mapa ou explicação visual vinculada ao fato; não adicionar movimento decorativo para cumprir quota.'}

def tarefas_replanejamento(rows):
    """Same factual obligations before and after the film preflight."""
    tasks=[{'necessidade_id':r['id'],'fatos':r['fatos'],'mostrar':r['mostrar'],
        'acao':'REVISAR_ALTERNATIVA_REAL_MAIS_EXPLICATIVA' if r['preferencia_midia']=='video_preferencial' else 'REAVALIAR_CONTRIBUICAO_VISUAL_SEM_ALTERAR_FATO',
        'preservar_evidencia_visual':r['evidencia_visual'],'publicar':False,'autoriza_animacao':False}
        for r in rows if r['passive_photo'] and r['fatos'] and r['mostrar']]
    return tasks


def direcao_integral(document, *, identity=None, chart_probes=None, context_probes=None):
    """No all-still documentary. No modality quotas or automatic approval.
    At preflight an unrendered chart cannot rescue an all-photo plan.
    At final review a chart needs temporal renderer evidence.
    """
    shots=document.get('shots') or []
    def finite(x):return type(x) in (int,float) and math.isfinite(x)
    duration=max([0.]+[float(x) for x in [document.get('duracao')]+[s.get('end') for s in shots] if finite(x)])
    candidates=[];still=[]
    routes={r.get('id'):r for r in (identity or {}).get('routes',[])}
    for s in shots:
        sid=s.get('id');kind=s.get('type')
        a,b=s.get('start'),s.get('end')
        if not finite(a) or not finite(b) or b<=a:continue
        r=routes.get(sid,{})
        if identity is None:
            m=(document.get('media') or {}).get(s.get('asset'),{})
            actual=(kind=='video' and m.get('media_type')=='video' and bool(m.get('expected_sha256')) or
                    kind=='atlas_map' and bool(m.get('atlas_proof')) or
                    kind=='animation_clip' and bool((s.get('animation_proof') or {}).get('sha256')))
        else:
            asset=s.get('asset') or ''
            actual=(kind=='video' and r.get('type')==kind and r.get('route') in ('TAIWAN_MEDIA','PROTECTED_SPECIALIZED_LANE') and asset.endswith(('.mp4','.webm')) or
                    kind=='atlas_map' and r.get('route')=='NATIVE_ATLAS' and s.get('documentary_atlas_taiwan') is True or
                    kind=='animation_clip' and r.get('route')=='CLEAN_ANIMATION' and bool((s.get('animation_proof') or {}).get('sha256')))
            if kind=='photo' and r.get('route')=='NATIVE_CHART_ALTERNATIVE':
                q=[p for p in (chart_probes or []) if p.get('shot')==sid]
                context=s.get('documentary_chart_context') or {}
                presentation=context.get('presentation') or {}
                cp=[p for p in (context_probes or []) if p.get('shot')==sid]
                # A retained real video is a dynamic candidate, not a new
                # source or proof of action. Static context + callout remains static.
                retained_video=(presentation.get('mode')=='OVER_MEDIA_ATTACHED' and context.get('kind')=='video'
                    and isinstance(context.get('sha256'),str) and len(context['sha256'])==64
                    and context.get('asset')=='film_editorial/'+context['sha256']+'.mp4'
                    and r.get('chart_context')==context and r.get('context_sha256')==context['sha256']
                    and bool(cp) and all(x.get('asset')==context['asset'] and x.get('kind')=='video' and x.get('opacity')==1 and finite(x.get('at')) and 0<=x['at']<b-a+.001 for x in cp)
                    and min(x['at'] for x in cp)<=.35 and max(x['at'] for x in cp)>=b-a-.12)

                actual=bool(s.get('graphic_original') is True and s.get('documentary_chart_trial') and (retained_video or not context.get('presentation')) and
                            any(finite(p.get('progress')) and p['progress']<.5 for p in q) and
                            any(finite(p.get('progress')) and p['progress']>=.99 for p in q))
        if actual:candidates.append({'id':sid,'kind':kind})
        else:still.append(sid)
    full=duration>=60-1e-6
    blocked=full and not candidates
    return {'schema':'coringa.direction.integral.v1','publish':False,'full_documentary':full,
            'duration_s':round(duration,3),'status':'FAIL' if blocked else 'PENDING' if full else 'NA',
            'reason':'SLIDESHOW_PASSIVO_INTEGRAL' if blocked else 'EDITORIAL_REVIEW_REQUIRED' if full else 'FRAGMENT_ONLY',
            'dynamic_candidates':candidates,'other_shots':still,'editorial_approval':False,'quota':None}
