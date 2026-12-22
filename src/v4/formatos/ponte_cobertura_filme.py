"""E254: bridge reviewed originals to the existing FilmeEditorial.
Private proof, not automatic editorial approval. Never stretch a reviewed window,
repeat an original or claim that a representative photo proves a specific event.
"""
import math,json,subprocess
from . import ponte_mapa_atlas as B, tempo_natural as T
from pathlib import Path
from src.v3.pacote_biblioteca import sha
_SIGS={};_CMP={}
from src.v4.formatos import filme_editorial as F

def origem_documental(c,a):
    """Keep acquisition receipts across the existing bridge, including V3 replay."""
    provider=c.get('fonte')
    source=c
    if provider=='biblioteca_v3':
        source=c.get('recibo_restaurado') or {}
        if (source.get('aquisicao') or {}).get('sha256')!=a.get('sha256') or source.get('pagina')!=c.get('pagina'):
            return None
        provider=source.get('fonte')
        source=source.get('recibos') or {}
    key={'nasa_svs':'recibo_svs','nasa':'recibo_nasa','nasa_video':'recibo_nasa','archive_video':'recibo_archive','usgs_pagina':'recibo_usgs','nps_gallery':'recibo_nps','figshare':'recibo_cientifico',
         'pexels_video':'recibo_stock','pixabay_video':'recibo_stock'}.get(provider)
    if key is None:return None
    receipt=source.get(key)
    if not isinstance(receipt,dict):return None
    return {'provedor':provider,'sha256_origem':a['sha256'],'url_adquirida':a.get('url_adquirida'),
            'bytes':a.get('bytes'),'recibo':receipt,'publicar':False,'direitos_aprovados':False}


def licenca_documental(c,a):
    lic={'CC0 1.0':'CC0','Public Domain':'Public domain'}.get(c.get('licenca'),c.get('licenca'))
    receipt=origem_documental(c,a)
    if receipt and receipt['provedor'] in ('nasa','nasa_video','nasa_svs','pexels_video','pixabay_video'):lic='REVIEW_PENDING'
    # E407: platform-licensed stock is admissible only with its own receipt.
    if c.get('fonte') in ('pexels_video','pixabay_video') or (c.get('recibo_restaurado') or {}).get('fonte') in ('pexels_video','pixabay_video'):
        if not receipt:return None
    asset={'license':lic,'page':c.get('pagina'),'credit':c.get('credito'),
           'expected_sha256':a.get('sha256'),'rights_status':'REVIEW_PENDING'}
    if receipt:asset['documentary_receipt']=receipt
    # New provider evidence must arrive with its own receipt. A named
    # license alone is insufficient for an unfamiliar documentary host.
    from urllib.parse import urlsplit
    host=urlsplit(str(c.get('pagina') or '')).hostname
    if c.get('fonte')=='nasa_svs' and not F.recibo_documental_valido(asset):return None
    if (c.get('fonte')=='figshare' or (c.get('recibo_restaurado') or {}).get('fonte')=='figshare' or host in ('images.nasa.gov','svs.gsfc.nasa.gov','archive.org','npgallery.nps.gov') or c.get('fonte')=='usgs_pagina' or (c.get('recibo_restaurado') or {}).get('fonte')=='usgs_pagina') and not F.recibo_documental_valido(asset):return None
    if lic not in F.LICENCAS and not (receipt and F.recibo_documental_valido(asset)):return None
    if not asset['page'] or not asset['credit']:return None
    return asset


def action_receipt(need,c,window):
    """Independent source-bound observation for distinct same-fact cuts.
    No literal repetition, unreviewed window or metadata-only assertion."""
    from . import direcao_eventos as DE
    import re
    d=c.get('decisao') or {};sha=(c.get('aquisicao') or {}).get('sha256')
    rid=d.get('revisao_id')
    if need.get('evidencia_visual')!='movimento' or d.get('estado')!='PERTINENTE_PRIVADO' or not rid or window.get('revisao_id')!=rid:return None
    for j in c.get('janelas',[]):
        pk=j.get('pacote') or {};q=pk.get('revisao_assistida') or {}
        if pk.get('revisao_id')!=rid or pk.get('sha256_origem')!=sha or pk.get('necessidade')!=need.get('mostrar') or pk.get('fato_id') not in need.get('fatos',[]) or pk.get('inicio_s')!=window.get('source_in_seconds') or q.get('necessidade_id')!=need.get('id') or q.get('sha256_origem')!=sha:continue
        try:
            raw=q['resposta_observada'];ob=DE.aceitar_observacao(pk,raw)
            pixels=[a['pixels_sha256'] for a in pk['amostras']]
            action=' '.join(str(raw.get('descricao_mudanca') or '').casefold().split())
            requested=' '.join(str(need.get('mostrar') or '').casefold().split())
            if ob['veredito']=='pertinente' and raw.get('mudanca_observada') is True and len(action)>=20 and requested and len(pixels)==3 and len(set(pixels))>=2 and all(re.fullmatch('[a-f0-9]{64}',x) for x in pixels):
                return {'review':rid,'request':requested,'action':action,'pixels':pixels}
        except (ValueError,KeyError,TypeError,AttributeError):continue
    return None


def distinct_action_receipts(a,b):
    if not a or not b:return False
    if any(a.get(k)==b.get(k) or not a.get(k) or not b.get(k) for k in ('review','request','action','pixels')):return False
    # Different hashes alone are insufficient (camera shake). Require different
    # action descriptions and no reused decoded samples.
    return not set(a['pixels'])&set(b['pixels'])


def enquadramento_da_janela_revisada(window, revisao_id, aquisicao, inicio, span):
    """Reuse only geometry bound to the selected review and original interval.
    Progression and framing are independent: an unchanged cut need not lose
    its observed ROI just because motion was also established. A shifted or
    extended cut needs a new observation; never invent or extrapolate one.
    """
    try:
        if not revisao_id or window.get('revisao_id') != revisao_id:
            return None
        origem=window.get('source_in_seconds')
        limite=window.get('duracao_s')
        if not all(type(v) in (int,float) and math.isfinite(v) for v in (origem,limite,inicio,span)):
            return None
        if origem<0 or span<=0 or abs(inicio-origem)>1e-6 or span>limite+1e-6:
            return None
        framing=window.get('video_framing')
        if not isinstance(framing,dict):
            return None
        trial={'type':'video','start':0,'end':span,'source_in_seconds':inicio,'video_zoom':1,'video_framing':framing}
        media={'expected_sha256':aquisicao['sha256']}
        dims=(aquisicao['width'],aquisicao['height'])
        modo=framing.get('modo')
        if modo=='fonte_integral':
            F.proteger_fonte_integral(trial,media,dims)
        elif modo=='roi_observada':
            F.resolver_roi_video_canonico(trial,media,dims)
        elif modo=='relacao_observada':
            F.resolver_relacao_video(trial,media,dims,adaptativo=True)
        else:
            return None
        return framing
    except (ValueError,TypeError,KeyError,AttributeError):
        return None


def amostras_necessarias(obs,need=None):
    """E407 (auditoria B): the reviewed samples a cut must still show.

    The intelligibility minimum is not the editorial length of the sample
    window. A shot may end after an EARLIER sample only when the review
    itself proves the evidence stays visible there: no observed change, the
    subject visible, every sampled point naming a located element, and the
    need does not ask for movement. A movement need, an observed change or
    any point without a located element keeps every sample (as before).
    Returns the number of leading samples required (>=1) or None = all."""
    if not isinstance(obs,dict) or (need or {}).get('evidencia_visual')=='movimento':return None
    if obs.get('mudanca_observada') is not False or obs.get('indices_mudanca') or obs.get('sujeito_visivel') is not True:return None
    pts=obs.get('pontos')
    if not isinstance(pts,list) or not pts:return None
    if any(not isinstance(x,dict) or not x.get('elementos') or not all(isinstance(e,dict) and e.get('bbox') for e in x['elementos']) for x in pts):return None
    return 1


def duracao_minima_revisada(c,window,cap,framing=None,need=None):
    """Keep the last REQUIRED reviewed sample inside the actual cut, not just
    inside the acquisition window. Without a matched review do not shorten it.
    E407: a static, fully located sample sequence (``amostras_necessarias``)
    only needs its first sample on screen, never below the 1.4 s floor.
    """
    from . import direcao_eventos as DE
    rid=window.get('revisao_id')
    if not rid:return cap if cap>=1.4 else None
    for row in c.get('janelas',[]):
        pk=row.get('pacote') or {}
        if pk.get('revisao_id')!=rid or pk.get('sha256_origem')!=(c.get('aquisicao') or {}).get('sha256') or pk.get('inicio_s')!=window.get('source_in_seconds'):continue
        try:
            obs=DE.aceitar_observacao(pk,pk['revisao_assistida']['resposta_observada'])
            if obs['veredito']!='pertinente':continue
            times=[a['at'] for a in pk['amostras']]
            n_req=amostras_necessarias(pk['revisao_assistida']['resposta_observada'],need)
            if n_req is not None and all(type(v) in (int,float) for v in times):
                times=sorted(times)[:n_req]
            elif framing:times.extend(pt['at'] for pt in framing.get('pontos',[]))
            if any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in times):continue
            # The final displayed frame must be at or after the last sample;
            # the end-exclusive timestamp is one frame beyond that frame.
            minimum=max(1.4,(math.ceil(max(times)*30-1e-6)+1)/30)
            return minimum if minimum<=cap+1e-6 else None
        except (ValueError,TypeError,KeyError,AttributeError):continue
    return cap if cap>=1.4 else None


def diagnostico_direcao(case, tri, rows, chosen, issues, *, minimo_s=60):
    """One trace of actual E254 decisions, not a second selector.
    Expose where a verified clip is still missing and chapter timing constraints.
    Word counts are estimates only; real measured voice remains authoritative."""
    by_issue={}
    for issue in issues:by_issue.setdefault(issue['id'],[]).append(issue['motivo'])
    decisions=[];chapters=[]
    for idx,ch in enumerate(case['chapters']):
        ids=ch['needs']
        cap=sum(chosen[i]['cap'] for i in ids if i in chosen)
        minimum=sum(chosen[i]['min'] for i in ids if i in chosen)
        words=len((ch.get('speech') or '').split())
        chapters.append({'index':idx,'title':ch.get('title',''),'needs':ids,
            'covered':sum(i in chosen for i in ids),'missing':[i for i in ids if i not in chosen],
            'capacity_s':round(cap,3),'minimum_s':round(minimum,3),'speech_words':words,
            'speech_estimate_s':[round(words/3,2),round(words/2,2)] if words else None,
            'estimated_capacity_warning':bool(words and cap<words/3),
            'measured_voice':False})
        for i in ids:
            n=tri[i];x=chosen.get(i);kind=x['kind'] if x else None
            state=rows.get(i,{}).get('estado','SEM_COBERTURA')
            if x:action='PRESERVAR_CANDIDATO_PRIVADO'
            elif any(x.startswith('E447-ATLAS-PROPAGATION') or x.startswith('E448-TEMPORAL') for x in by_issue.get(i,[])):action='REQUIRE_SOURCE_BOUND_SPATIOTEMPORAL_ANIMATION'
            elif n.get('necessidade')=='territorio':action='VALIDAR_ATLAS'
            elif n.get('necessidade')=='lacuna_explicativa' and state=='LACUNA_PENDENTE':
                action='REVISAR_LACUNA_E_CATALOGO_E314'
            elif 'E409-AREA-DE-EVIDENCIA-INSUFICIENTE' in by_issue.get(i,[]):action='REUTILIZAR_ROI_REVISADA_OU_BUSCAR_REGISTRO_COM_ENQUADRAMENTO_VERTICAL'
            elif n.get('evidencia_visual')=='movimento':action='BUSCAR_ACAO_EXATA_EM_OUTRO_INTERVALO_OU_FONTE'
            else:action='REVISAR_REGISTRO_DO_FATO'
            item={'id':i,'facts':n.get('fatos',[]),'need':n.get('mostrar'),'route':kind,
                  'coverage_state':state,'next_action':action,'blockers':by_issue.get(i,[]),
                  'capacity_s':round(x['cap'],3) if x else 0,'visual_approval':'PENDING',
                  'publish':False}
            if kind=='animation_clip':
                item['renderer']='dados_e409:'+x['cena_dados']['cena']['id'] if x.get('cena_dados') else x['clip']['animation_proof'].get('renderer')
            if kind=='video':
                from . import amostragem_documental as AD
                item['continuity']=AD.continuidade_janela((x['candidate'].get('exploracao_temporal') or {}).get('varredura_local'),
                    x['window'].get('source_in_seconds'),x['cap'])
            decisions.append(item)
    capacity=sum(x['cap'] for x in chosen.values())
    # Group by original SHA to avoid charging a reused file twice. This is
    # selected capacity efficiency, not total network expenditure or playback.
    from src.v4.politica_aquisicao import efficiency
    originals={}
    for x in chosen.values():
        if x['kind'] not in ('video','photo'):continue
        c=x.get('candidate') or {};a=c.get('aquisicao') or {};h=a.get('sha256')
        if not h or not a.get('bytes'):continue
        rec=originals.setdefault(h,{'sha256':h,'source':c.get('fonte'),'bytes':a['bytes'],'seconds':0})
        rec['seconds']+=x['cap']
    efficiency_rows=[{**r,**efficiency(r['bytes'],r['seconds'])} for r in originals.values()]
    # Conditional scenario, not coverage: all unfilled obligations obtain a
    # conventional cut or a native explanatory clip. No authorization to
    # extend a shot, synthesize missing evidence, or promise film duration.
    estimates=[]
    for x in decisions:
        if x['route'] is not None:continue
        n=tri[x['id']]
        explanatory=n.get('necessidade') in ('territorio','lacuna_explicativa')
        estimates.append({'id':x['id'],'hypothetical_s':8.0 if explanatory else 3.8,
                          'assumption':'NATIVE_EXPLAINER_8S' if explanatory else 'ORDINARY_CUT_3_8S',
                          'verified':False})
    scenario=round(capacity+sum(x['hypothetical_s'] for x in estimates),3)
    planning={'verified_private_capacity_s':round(capacity,3),'unfilled_assumptions':estimates,
              'scenario_capacity_s':scenario,'scenario_deficit_s':round(max(0,minimo_s-scenario),3),
              'status':'PLAN_MORE_DISTINCT_EVIDENCE_OR_REVIEWED_PROGRESSION' if scenario<minimo_s else 'VERIFY_ALL_REMAINING_EVIDENCE',
              'authorizes_new_render':False,'not_a_hard_maximum':True}
    return {'schema':'coringa.director.coverage.private.v1','publish':False,'render_authorized':False,
            'visual_approval':'PENDING','decisions':decisions,'chapters':chapters,
            'verified_private_capacity_s':round(capacity,3),'minimum_film_s':minimo_s,
            'capacity_deficit_s':round(max(0,minimo_s-capacity),3),
            'missing_needs':sum(x['route'] is None for x in decisions),
            'duration_estimate_only':True,'planning_scenario':planning,'acquisition_efficiency':{'basis':'SELECTED_PRIVATE_CAPACITY_NOT_FINAL_RENDER','originals':efficiency_rows,'total':efficiency(sum(r['bytes'] for r in originals.values()),sum(r['seconds'] for r in originals.values()))}}


def revalidar_reserva(n,c):
    """A fallback must already have a review of this exact factual obligation.
    Do not promote an unreviewed search hit or transfer a review between needs."""
    from . import revisao_documental as R,direcao_eventos as DE,reuso_documental as RE
    from PIL import Image
    a=c.get('aquisicao') or {};d=c.get('decisao') or {};rid=d.get('revisao_id')
    if not rid or d.get('necessidade_id')!=n['id']:return False
    src=Path(c.get('local_source') or '.')
    if not src.is_file() or src.parts[:1]!=('stage_documental',) or sha(src)!=a.get('sha256'):return False
    if d.get('origem')=='DIRETOR_E405':
        # E405 director review: binding need|sha|window recomputed from the bytes.
        import hashlib
        w=c.get('selecao_janela');jan=None
        if c.get('tipo')=='video':
            if not w:return False
            jan=(w['source_in_seconds'],round(w['source_in_seconds']+w['duracao_s'],3))
            if jan[1]>float(a.get('duration_s') or 0)+.001:return False
        return rid=='rev-'+hashlib.sha256(f"{n['id']}|{a['sha256']}|{jan}".encode()).hexdigest()[:16]
    try:
        if c.get('tipo')=='foto':
            q=c['revisao']
            if q.get('mostrar')!=n['mostrar']:return False
            with Image.open(src) as im:
                if list(im.size)!=[a['width'],a['height']] or RE.reproduzir_amostra_foto(im,q) is None:return False
        elif c.get('tipo')=='video':
            w=c['selecao_janela']
            pk=next(x['pacote'] for x in c['janelas'] if x['pacote']['revisao_id']==rid)
            if pk.get('necessidade')!=n['mostrar'] or pk.get('fato_id')!=n['fatos'][0]:return False
            q=pk['revisao_assistida']
            recovered=DE.candidato_revisado(pk,{'expected_sha256':a['sha256'],'duration_s':a['duration_s'],'width':a['width'],'height':a['height']},fato_id=n['fatos'][0])
            if recovered['estado']!='CANDIDATO_PERTINENTE' or any(recovered.get(k)!=w.get(k) for k in ('revisao_id','source_in_seconds','duracao_s','video_framing')):return False
        else:return False
        fresh=R.decidir(n,c,q,tipo=c['tipo'])
        return fresh['estado']=='PERTINENTE_PRIVADO' and fresh['revisao_id']==rid and fresh.get('evidencia_direta_normalizada')==d.get('evidencia_direta_normalizada')
    except (KeyError,TypeError,ValueError,OSError,StopIteration,AttributeError):return False


def slot_base(n,i=None):
    """E406 shot slot -> its registered base need (identity, not a new claim)."""
    b=n.get('slot_de')
    if b is None:return n.get('id') if i is None else i
    if not isinstance(b,str) or not b or (i if i is not None else n.get('id'))==b:raise ValueError('E406-SLOT-BASE')
    return b


def _tentar(i,n,c,state,*,progressao):
    """Every final bridge gate for one reviewed candidate (P11 refactor).
    Returns (entry, reservation) or (None, issues). Reads, never mutates, the
    shared reservation state; the caller commits a selected reservation.
    """
    pages,hashes,video_ranges,video_pages=state['pages'],state['hashes'],state['video_ranges'],state['video_pages']
    a=c.get('aquisicao') or {};d=c['decisao']
    p=Path(c.get('local_source') or '.')
    direct=n.get('exigir_evidencia_direta') is True
    # E406: an additional shot slot of a registered need keeps the review
    # identity of its base need (reviews are never transferred between needs).
    base=slot_base(n,i);n0=n
    if base!=i:n={**n,'id':base}
    if d.get('necessidade_id')!=base or not d.get('revisao_id') or not direct or d.get('publicar') is not False or d.get('direitos_aprovados') is not False or not p.is_file() or p.parts[:1]!=('stage_documental',) or sha(p)!=a.get('sha256'):
        return None,[{'id':i,'motivo':'REVISAO_OU_BYTES_SEM_VINCULO'}]
    if d.get('representacao_documentada') is True:
        from . import revisao_documental as R
        if not R.permite_representacao(n) or c.get('tipo')!='foto' or R.decidir(n,c,c.get('revisao') or {},tipo='foto').get('representacao_documentada') is not True or R.decidir(n,c,c.get('revisao') or {},tipo='foto').get('estado')!='PERTINENTE_PRIVADO':
            return None,[{'id':i,'motivo':'REPRESENTACAO_SEM_REVISAO_VINCULADA'}]
    # E407: an explanatory gap (relation, comparison, mechanism) is never
    # filled by mere context footage of the subject (run 48460897199: a
    # grouse video "altitude 3000m" approved for an altitude comparison).
    if d.get('grau_evidencia')=='contexto' and n.get('necessidade')=='lacuna_explicativa':
        return None,[{'id':i,'motivo':'LACUNA_EXPLICATIVA_NAO_ACEITA_CONTEXTO'}]
    # E408: historic context receipts do not prove claim-specific contribution.
    # Direct evidence retains the established review contract; do not ban true
    # context for invisible processes, but require an explicit editorial review.
    if d.get('grau_evidencia')=='contexto':
        from src.v4.evidencia_contexto_e407 import contexto_admissivel
        review=c.get('revisao') or {}
        if c.get('tipo')=='video':
            review=next((j.get('pacote',{}).get('revisao_assistida',{}) for j in c.get('janelas',[])
                         if j.get('pacote',{}).get('revisao_id')==d.get('revisao_id')),review)
        response=review.get('resposta_observada') or review.get('resposta') or {}
        if contexto_admissivel(n,c,response) is None:
            return None,[{'id':i,'motivo':'E408-CONTEXTO-EDITORIAL-SEM-PROVA','revisao_id':d.get('revisao_id')}]
    rights=licenca_documental(c,a)
    if rights is None:
        return None,[{'id':i,'motivo':'PROCEDENCIA_PENDENTE_COMPATIBILIDADE_FILME'}]
    reused=c['pagina'] in pages or a['sha256'] in hashes
    if reused and (c.get('tipo')!='video' or video_pages.get(c['pagina'])!=a['sha256'] or a['sha256'] not in video_ranges):
        return None,[{'id':i,'motivo':'REPETICAO'}]
    kind='photo' if c['tipo']=='foto' else 'video' if c['tipo']=='video' else None
    if not kind or min(a['width'],a['height'])<(600 if kind=='photo' else F.MIN_VIDEO_COMPOSITION_PX):
        return None,[{'id':i,'motivo':'QUALIDADE_INSUFICIENTE'}]
    if kind=='photo' and n.get('evidencia_visual')=='movimento':
        return None,[{'id':i,'motivo':'FOTO_NAO_PROVA_MOVIMENTO'}]
    window=c.get('selecao_janela') or {}
    if kind=='video':
        from . import especificidade_movimento_e331 as M
        fb=M.feedback(n,a['sha256'],d['revisao_id'],window.get('source_in_seconds'))
        if fb:
            return None,[{'id':i,'motivo':'REVISAR_ACAO_ESPECIFICA','feedback':fb}]
        # Recheck explicitly declared correspondence when a historical
        # selection was assembled before this contract existed.
        q=next((x['pacote'].get('revisao_assistida',{}) for x in c.get('janelas',[])
            if x.get('pacote',{}).get('revisao_id')==d['revisao_id']),{})
        sp=M.avaliar(q.get('resposta_observada') or q.get('resposta') or {})
        if n.get('evidencia_visual')=='movimento' and d.get('grau_evidencia')!='contexto' and sp['estado'] in ('FORMATO_INVALIDO','REVISAR_ACAO_ESPECIFICA'):
            return None,[{'id':i,'motivo':'REVISAR_ACAO_ESPECIFICA'}]
    cap=3.8 if kind=='photo' else min(3.8,float(window.get('duracao_s') or 0))
    framing=None
    reviewed_window=window
    progression=None
    pgr=progressao.get(i) or {}
    if kind=='video' and pgr.get('necessidade_id')==i and pgr.get('revisao_id')==d.get('revisao_id'):
        # External observation packet may extend capacity only within the
        # actually reviewed original window, with the existing temporal gate.
        proposed=float(window.get('duracao_s') or 0)
        ini=window.get('source_in_seconds')
        if proposed>3.8 and ini is not None:
            trial={'type':'video','start':0,'end':proposed,'source_in_seconds':ini,'progressao_visual':pgr.get('progressao_visual')}
            if not T.validar_janela_origem(trial,a['duration_s']) and not T.validar_progressao_video(trial,proposed,{'expected_sha256':a['sha256']}):
                # Fixed long clip preserves its observed event timing.
                cap=math.floor(proposed*30+1e-6)/30
                if not T.validar_progressao_video(trial,cap,{'expected_sha256':a['sha256']}):
                    progression=pgr['progressao_visual']
                else:cap=min(3.8,proposed)
    if kind=='video' and progression is None:
        seq=T.progressao_amostrada(n,c,inicio=window.get('source_in_seconds'))
        if seq:
            trial={'type':'video','evidence':'representative','start':0,'end':seq['duracao_s'],'source_in_seconds':seq['inicio_s'],'progressao_visual':seq}
            if not T.validar_janela_origem(trial,a['duration_s']) and not T.validar_progressao_video(trial,seq['duracao_s'],{'expected_sha256':a['sha256']}):
                cap=seq['duracao_s'];progression=seq
                window={**window,'source_in_seconds':seq['inicio_s'],'duracao_s':cap}
    if kind=='video':
        cap=math.floor(cap*30+1e-6)/30
        framing=enquadramento_da_janela_revisada(reviewed_window,d.get('revisao_id'),a,window.get('source_in_seconds'),cap)
        minimum=cap if progression else duracao_minima_revisada(c,window,cap,framing,n)
    else:minimum=1.4
    if minimum is None or cap<1.4 or (kind=='video' and p.suffix.lower() not in ('.mp4','.webm')):
        return None,[{'id':i,'motivo':'JANELA_INSUFICIENTE'}]
    if kind=='video':
        ini=window.get('source_in_seconds')
        if not isinstance(ini,(int,float)) or not math.isfinite(ini) or ini<0 or ini+cap>a['duration_s']+.001:
            return None,[{'id':i,'motivo':'JANELA_FORA_ORIGEM'}]
        if n.get('evidencia_visual')=='movimento':
            from . import amostragem_documental as AD
            temporal=c.get('exploracao_temporal') or {}
            if not AD.janela_acao_admissivel(temporal,ini,cap):
                return None,[{'id':i,'motivo':'JANELA_ACAO_COM_CORTE','continuidade':AD.continuidade_janela(temporal.get('varredura_local'),ini,cap)}]
        ranges=video_ranges.get(a['sha256'],[])
        action=action_receipt(n,c,window)
        if any(max(ini,b)<min(ini+cap,e)-.001 or (set(n['fatos'])&set(facts) and not distinct_action_receipts(action,previous)) for b,e,facts,previous in ranges):
            return None,[{'id':i,'motivo':'JANELA_REPETIDA_OU_MESMO_FATO_SEM_ACAO_DISTINTA'}]
        reserva={'kind':kind,'page':c['pagina'],'sha':a['sha256'],'range':(ini,ini+cap,n['fatos'],action)}
    else:reserva={'kind':kind,'page':c['pagina'],'sha':a['sha256'],'range':None}
    return {'need':n0,'candidate':c,'kind':kind,'cap':cap,'min':minimum,'window':window,'progressao':progression,'framing':framing,'rights':rights,
            'grau_evidencia':'contexto' if d.get('grau_evidencia')=='contexto' else 'direta'},reserva



# E406: windows are review SAMPLES (~3.8 s), not the length of an action. Two or
# more independently approved windows of the same original that touch or
# overlap (gap <= GAP_CONTINUIDADE) show ONE continuous action: offer them as a
# single longer shot instead of rejecting the second as a repetition. Every
# component keeps its own revalidation; the local continuity scan must confirm
# there is no cut inside the merged span (checked by the caller).
GAP_CONTINUIDADE=0.5

def observacoes_janela(need,c,window):
    """Reviewed sample instants (relative to the window) and the observed
    change description of one approved window; None without a bound review."""
    from . import direcao_eventos as DE
    d=c.get('decisao') or {};sha=(c.get('aquisicao') or {}).get('sha256');rid=d.get('revisao_id')
    if d.get('estado')!='PERTINENTE_PRIVADO' or not rid or window.get('revisao_id')!=rid:return None
    for j in c.get('janelas',[]):
        pk=j.get('pacote') or {};q=pk.get('revisao_assistida') or {}
        if pk.get('revisao_id')!=rid or pk.get('sha256_origem')!=sha or pk.get('inicio_s')!=window.get('source_in_seconds'):continue
        try:
            raw=q['resposta_observada'];ob=DE.aceitar_observacao(pk,raw)
            acao=' '.join(str(raw.get('descricao_mudanca') or '').split())
            tempos=[float(a['at']) for a in pk['amostras']]
            if ob['veredito']=='pertinente' and len(acao)>=12 and tempos:return {'tempos':sorted(tempos),'acao':acao}
        except (ValueError,KeyError,TypeError,AttributeError):continue
    return None


def progressao_mesclada(need,componentes,inicio,duracao):
    """E406: the existing 'acao_observada' progression contract for a merged
    continuous shot, built ONLY from the components' own reviewed samples."""
    eventos=[];acoes=[]
    for o in componentes:
        w=o['reserva']['_w'];ob=observacoes_janela(need,o['candidato'],w)
        if ob is None:return None
        acoes.append(ob['acao'])
        for t in ob['tempos']:
            at=round(w['source_in_seconds']-inicio+t,3)
            if 0<=at<duracao and all(abs(at-e['at'])>1e-3 for e in eventos):
                eventos.append({'at':at,'fonte_s':round(inicio+at,3),'acao_visivel':ob['acao']})
    eventos.sort(key=lambda e:e['at'])
    sha=(componentes[0]['candidato'].get('aquisicao') or {}).get('sha256')
    return {'tipo':'acao_observada','sha256_origem':sha,'inspecao':' | '.join(dict.fromkeys(acoes)),'eventos':eventos,
            'origem':'JANELAS_REVISADAS_CONTIGUAS_E406','publicar':False}


def enquadramento_mesclado(componentes,inicio,duracao):
    """Preserve actual sampled geometry when joining reviewed continuous windows.
    No extrapolation across unreviewed source gaps, no fabricated ROI, and no
    cropping when even one component requires the whole source or lacks proof.
    The resulting projection must independently pass the existing solver.
    """
    try:
        if len(componentes)<2 or not math.isfinite(inicio) or duracao<=0:return None
        components=sorted(componentes,key=lambda o:o['reserva']['range'][0])
        a=components[0]['candidato']['aquisicao'];sha=a['sha256']
        points={};descriptions=[];end=inicio
        for o in components:
            c=o['candidato'];ac=c['aquisicao'];w=o['reserva']['_w'];b,e=o['reserva']['range'][:2]
            if ac['sha256']!=sha or (ac['width'],ac['height'])!=(a['width'],a['height']) or b>end+.001 or e<=b:return None
            if abs(b-w['source_in_seconds'])>1e-6:return None
            f=enquadramento_da_janela_revisada(w,c['decisao']['revisao_id'],ac,b,e-b)
            if not f or f.get('modo')!='relacao_observada':return None
            descriptions.append(f['inspecao']);end=max(end,e)
            for p in f['pontos']:
                t=round(p['fonte_s']-inicio,6)
                if not 0<=t<duracao:continue
                elements=points.setdefault(t,[])
                for item in p['elementos']:
                    if item not in elements:elements.append(item)
        if end+1e-6<inicio+duracao or not points or min(points)>.001:return None
        out=[]
        for t,items in sorted(points.items()):
            # At an identical source time, retain every independently located
            # element. Distinct names only disambiguate duplicate labels.
            out.append({'at':t,'fonte_s':round(inicio+t,6),'elementos':[{'nome':f"{k+1}: {x['nome']}",'bbox':x['bbox']} for k,x in enumerate(items)]})
        f={'modo':'relacao_observada','sha256_origem':sha,'inspecao':' | '.join(dict.fromkeys(descriptions)),'pontos':out}
        trial={'type':'video','start':0,'end':duracao,'source_in_seconds':inicio,'video_zoom':1,'video_framing':f}
        F.resolver_relacao_video(trial,{'expected_sha256':sha},(a['width'],a['height']),adaptativo=True)
        return f
    except (KeyError,TypeError,ValueError,AttributeError):return None


def mesclar_janelas_continuas(i,opcoes,admissivel=None):
    vids={}
    for o in opcoes:
        r=(o.get('reserva') or {}).get('range')
        if o.get('modalidade','video')=='video' and r and not o.get('componentes'):
            vids.setdefault(o['reserva']['sha'],[]).append(o)
    novas=[];k=0
    for sha,os_ in vids.items():
        os_=sorted(os_,key=lambda o:o['reserva']['range'][0])
        cadeia=[os_[0]]
        def fechar(c):
            nonlocal k
            if len(c)<2:return
            a=c[0]['reserva']['range'][0];b=max(x['reserva']['range'][1] for x in c)
            cap=math.floor((b-a)*30+1e-6)/30
            r0=c[0]['reserva']['range']
            m={**c[0],'chave':f'{i}#m{k}','cap':cap,'min':c[0]['min'],'primario':False,'componentes':[x['chave'] for x in c],
               'componentes_opcoes':c,'valida':all(x.get('valida',True) for x in c),
               'reserva':{**c[0]['reserva'],'range':(a,a+cap,*r0[2:]) if isinstance(r0,tuple) else [a,a+cap]}}
            if '_w' in c[0]['reserva']:
                m['reserva']['_w']={**c[0]['reserva']['_w'],'source_in_seconds':a,'duracao_s':cap}
            if 'entry' in c[0]:
                m['entry']={**c[0]['entry'],'cap':cap,'window':m['reserva']['_w']}
            if admissivel is None or admissivel(m):
                novas.append(m);k+=1
        for o in os_[1:]:
            if o['reserva']['range'][0]<=max(x['reserva']['range'][1] for x in cadeia)+GAP_CONTINUIDADE:cadeia.append(o)
            else:fechar(cadeia);cadeia=[o]
        fechar(cadeia)
    # longer continuous shots first: they carry more evidence per sentence
    return sorted(novas,key=lambda o:-o['cap'])+list(opcoes)

def _reservar(state,reserva):
    state['pages'].add(reserva['page']);state['hashes'].add(reserva['sha'])
    if reserva['range'] is not None:
        state['video_ranges'].setdefault(reserva['sha'],[]).append(reserva['range'])
        state['video_pages'][reserva['page']]=reserva['sha']


def _conflitam(x,y):
    """Same exclusivity rules as the final gate (REPETICAO / JANELA_REPETIDA)."""
    if x['kind']!='video' or y['kind']!='video':
        return x['sha']==y['sha'] or x['page']==y['page']
    if x['page']==y['page'] and x['sha']!=y['sha']:return True
    if x['sha']!=y['sha']:return False
    (b1,e1,f1,a1),(b2,e2,f2,a2)=x['range'],y['range']
    return max(b1,b2)<min(e1,e2)-.001 or bool(set(f1)&set(f2) and not distinct_action_receipts(a1,a2))



def _origem_e_inicio(x):
    """(sha da origem, segundo de início na origem) de um plano de vídeo escolhido; None para o resto."""
    if x.get('kind')!='video':return None
    c=x.get('candidate') or {};sha=(c.get('aquisicao') or {}).get('sha256') or (x.get('framing') or {}).get('sha256_origem')
    ini=(x.get('window') or {}).get('source_in_seconds')
    return (sha,float(ini)) if sha and isinstance(ini,(int,float)) else None


def cronologia_mesma_origem(ids,chosen):
    """E426: dentro do filme, janelas da MESMA origem só andam para a frente no tempo da origem.

    Run 50196261775: Tonga usou a mesma sequência de satélite em 1,5 s → 25,3 s → 13,0 s (a nuvem
    encolhe de volta); Tibete mostrou a mesma visualização com "2005" antes de "1993". Devolve os ids,
    em ordem de filme, que voltariam no tempo; o plano anterior da mesma origem fica.
    """
    ultimo={};fora=[]
    for i in ids:
        if i not in chosen:continue
        o=_origem_e_inicio(chosen[i])
        if o is None:continue
        sha,ini=o
        if sha in ultimo and ini<ultimo[sha]-.001:fora.append(i);continue
        ultimo[sha]=ini
    return fora


def planejar_global(ordem,elegiveis,*,max_nos=20000):
    """P11: choose one candidate per need maximizing (covered needs, capacity,
    preference) under exclusivity conflicts. elegiveis[i] is a preference-ordered
    list of (candidate_index, reservation, cap). Exact branch-and-bound within a
    node budget, greedy order as fallback. Pure ordering advice: the final gate
    still validates every candidate against the real reservations.
    """
    ids=[i for i in ordem if elegiveis.get(i)]
    best={'score':(-1,0.0,0),'pick':{}};nodes=[0]
    def dfs(k,pick,used,count,cap,pref):
        nodes[0]+=1
        if nodes[0]>max_nos:return
        score=(count,round(cap,6),-pref)
        if score>best['score']:best.update(score=score,pick=dict(pick))
        if k==len(ids) or count+(len(ids)-k)<best['score'][0]:return
        i=ids[k]
        for rank,(ci,res,cc) in enumerate(elegiveis[i]):
            if any(_conflitam(res,u) for u in used):continue
            pick[i]=ci;used.append(res)
            dfs(k+1,pick,used,count+1,cap+cc,pref+rank)
            used.pop();del pick[i]
        dfs(k+1,pick,used,count,cap,pref)
    dfs(0,{},[],0,0.0,0)
    return best['pick'],{'nos':nodes[0],'exato':nodes[0]<=max_nos,'necessidades_planejadas':len(ids),'cobertas_no_plano':best['score'][0]}


def variantes_janelas_revisadas(n,c):
    """Expose every independently approved window to the global planner.
    Metadata, unreviewed intervals and cross-need observations remain excluded.
    Primary selection keeps its existing validation path; each alternative
    is rebuilt from its own source-bound observation and revalidated.
    """
    if (c.get('decisao') or {}).get('estado')=='PERTINENTE_PRIVADO':yield c
    if c.get('tipo')!='video':return
    from . import direcao_eventos as DE,revisao_documental as R
    a=c.get('aquisicao') or {}
    seen={(c.get('decisao') or {}).get('revisao_id')} if (c.get('decisao') or {}).get('estado')=='PERTINENTE_PRIVADO' else set()
    for row in c.get('janelas') or []:
        pk=row.get('pacote') or {};q=pk.get('revisao_assistida') or {};d=row.get('decisao') or {}
        rid=pk.get('revisao_id')
        if not rid or rid in seen or d.get('estado')!='PERTINENTE_PRIVADO' or d.get('revisao_id')!=rid:continue
        if pk.get('necessidade')!=n['mostrar'] or pk.get('fato_id')!=n['fatos'][0] or pk.get('sha256_origem')!=a.get('sha256') or q.get('revisao_id')!=rid:continue
        try:
            fresh=R.decidir(n,c,q,tipo='video')
            if fresh['estado']!='PERTINENTE_PRIVADO' or fresh['revisao_id']!=rid:continue
            window=DE.candidato_revisado(pk,{'expected_sha256':a['sha256'],'duration_s':a['duration_s'],'width':a['width'],'height':a['height']},fato_id=n['fatos'][0])
            if window['estado']!='CANDIDATO_PERTINENTE':continue
        except (KeyError,TypeError,ValueError,AttributeError):continue
        seen.add(rid)
        yield {**c,'decisao':fresh,'selecao_janela':window,'alternativa_janela_revisada':True}


def ocupacao_cinematografica(entry):
    """E414: preenchimento médio do quadro 1080x1920 pela ÚNICA autoridade de tela
    (a mesma que o render usa). Capacidade geométrica, não aprovação visual."""
    a=entry['candidate']['aquisicao']
    if not all(type(v) in (int,float) and math.isfinite(v) and v>0 for v in (a['width'],a['height'])):return 0.
    from .tela_e414 import planejar
    return planejar(entry,rapido=True)['preenchimento_medio']


def necessidades_com_referentes(report,case):
    """Use the registered brief's referents in ALL phases of the same plan.
    Never derive a referent from the candidate or transfer its review.
    """
    from src.v4.evidencia_contexto_e407 import termos_referente
    registered={n['id']:termos_referente(n) for n in case.get('necessidades') or []
                if isinstance(n,dict) and n.get('id')}
    tri={}
    for n in report['triagem']:
        i=n['id'];terms=registered.get(slot_base(n,i))
        tri[i]={**n,'termos_referente':terms} if terms else n
    return tri


def preparar_cobertura(report,case,*,atlas=None,progressao=None,animacoes=None,complementos_revisados=None,minimo_s=60,orcamento_capitulos=None,metas_capitulos=None,auditoria=None,expansoes=None):
    if report.get('publish') is not False:raise ValueError('E254-PRIVADO')
    from src.v4.veto_semantico_e426 import para_planejamento
    report=para_planejamento(report)          # E426: prova reprovada não volta por cache, memória ou checkpoint antigo
    tri=necessidades_com_referentes(report,case)
    rows={r['necessidade_id']:r for r in report['cobertura']}
    if len(tri)!=len(report['triagem']) or len(rows)!=len(report['cobertura']) or not set(rows)<=set(tri):
        raise ValueError('E254-COBERTURA-IDS')
    chosen={};issues=[];pages=set();hashes=set();video_ranges={};video_pages={}
    pedidos_expansao={}
    atlas=atlas or {};progressao=progressao or {};animacoes=animacoes or {}
    decisoes_complemento=[];tentativas_registro=[]
    if complementos_revisados is not None and not isinstance(complementos_revisados,list):raise ValueError('E403-CANDIDATOS')
    ids=[i for ch in case['chapters'] for i in ch['needs']]
    if len(ids)!=len(set(ids)) or set(ids)!=set(tri):raise ValueError('E254-NECESSIDADES')
    state={'pages':pages,'hashes':hashes,'video_ranges':video_ranges,'video_pages':video_pages}
    lacunas_opcionais=[]
    capitulo_de={i:k for k,ch in enumerate(case['chapters']) for i in ch['needs']}
    afirmacao_de={i:(k,j) for k,ch in enumerate(case['chapters']) for j,cl in enumerate(ch.get('claims') or []) for i in cl.get('needs') or []}
    # Native resources (ATLAS / complements) are resolved first: they are
    # validated deliveries with their own proofs, and they reserve their hashes.
    pendentes=[]
    for i in ids:
        n=tri[i];r=rows.get(i) or {}
        if r.get('estado')=='DELEGAR_ATLAS' and n.get('necessidade')=='territorio':
            from . import geo_temporal_intake_e448 as GT
            from .direcao_visual_e422 import PROPAGATION_ERROR,PROPAGATION_ROUTE
            m=atlas.get(i) or {}
            if m.get('kind')==GT.KIND:
                try:
                    clip=GT.admit(n,r,case,m)
                    digest=clip['animation_proof']['sha256']
                    if digest in hashes:raise ValueError('E448-REPETICAO')
                    hashes.add(digest);span=clip['end']
                    chosen[i]={'need':n,'kind':'animation_clip','cap':span,'min':span,'clip':clip}
                except (ValueError,KeyError,TypeError,OSError,RuntimeError,subprocess.SubprocessError) as exc:
                    issues.append({'id':i,'motivo':'E448-TEMPORAL-NAO-VALIDADO','erro':str(exc)[:200],
                                   'proximo':PROPAGATION_ROUTE})
                continue
            if GT.needs_temporal(n,case):
                # No diagnostic, point marker or cached camera can satisfy a
                # temporal geographic obligation. Only a reviewed typed
                # package, admitted above, may allocate visual capacity.
                issues.append({'id':i,'motivo':PROPAGATION_ERROR,'required':'PROPAGATION',
                               'proximo':PROPAGATION_ROUTE});continue
            if m.get('necessidade_id')!=i or m.get('fatos')!=n['fatos'] or m.get('mostrar')!=n['mostrar'] or m.get('origem')!='CURADORIA_GEOGRAFICA_VERIFICADA':
                issues.append({'id':i,'motivo':'ATLAS_SEM_VINCULO_GEOGRAFICO'});continue
            errors=B.validar_comprovante(m)
            if errors:
                issues.append({'id':i,'motivo':'ATLAS_SEM_COMPROVANTE','erros':errors});continue
            proof=json.loads(Path(m['atlas_proof']).read_text(encoding='utf8'))
            if (n.get('solicitacao_atlas') or {}).get('objetivo')=='relevo':
                from . import relevo_documental as RD
                try:RD.check(proof,n)
                except (ValueError,TypeError,KeyError) as exc:
                    issues.append({'id':i,'motivo':'ATLAS_RELEVO_SEM_PROVA','erros':[str(exc)]});continue
            span=proof.get('duracao_s')
            if type(span) not in (int,float) or not math.isfinite(span) or not 1.4<=span<=8 or abs(span*30-round(span*30))>.1 or m['expected_sha256'] in hashes:
                issues.append({'id':i,'motivo':'ATLAS_TEMPO_OU_REPETICAO'});continue
            hashes.add(m['expected_sha256'])
            chosen[i]={'need':n,'kind':'atlas_map','cap':round(span*30)/30,'min':round(span*30)/30,'atlas':m}
            continue
        # E409: a registered data scene is rendered AFTER the joint sync with
        # the actual cut lengths (elastic within the J/L limit); never a
        # pre-rendered rigid clip that the solver cannot absorb.
        from . import cena_dados_e409 as CD
        if r.get('estado')=='LACUNA_PENDENTE' and n.get('cena_dados_e409'):
            op=CD.opcao(n,report)
            if op is not None:
                chosen[i]=op;continue
        if complementos_revisados is not None:
            from . import complemento_integral_e314 as E
            decision,clip=E.selecionar_registrado(n,r,complementos_revisados)
            decisoes_complemento.append({'id':i,**decision})
            if clip is not None:
                digest=clip['animation_proof']['sha256']
                if digest in hashes:
                    issues.append({'id':i,'motivo':'E314-REPETICAO'});continue
                hashes.add(digest);span=clip['end']
                chosen[i]={'need':n,'kind':'animation_clip','cap':span,'min':span,'clip':clip}
                continue
            if r.get('estado')=='LACUNA_PENDENTE' and i in animacoes:
                issues.append({'id':i,'motivo':'E403-ENTREGA-EXPLICITA-CONCORRENTE'});continue
        if r.get('estado')=='LACUNA_PENDENTE' and i in animacoes:
            from . import complemento_integral_e314 as E
            try:
                clip=E.entrega(n,r,animacoes[i],canonical=True);digest=clip['animation_proof']['sha256']
                if digest in hashes:raise ValueError('E314-REPETICAO')
                hashes.add(digest);span=clip['end']
                chosen[i]={'need':n,'kind':'animation_clip','cap':span,'min':span,'clip':clip}
                continue
            except (ValueError,KeyError,TypeError,OSError) as exc:
                issues.append({'id':i,'motivo':'COMPLEMENTO_NAO_VALIDADO','erro':str(exc)[:200]});continue
        pendentes.append(i)
    # P11 (3ª rodada): every reviewed candidate that passes the per-candidate
    # gates becomes an OPTION; the global planner (planejador_global_e405) is
    # the selection authority, with semantic repetition (P26) as a conflict.
    from src.v4 import planejador_global_e405 as PG,repeticao_semantica_e405 as RS
    ordered={};opcoes={};rejeicoes={};tentativas_cache={};vazio=lambda:{'pages':set(),'hashes':set(),'video_ranges':{},'video_pages':{}}
    for i in pendentes:
        n=tri[i];r=rows.get(i) or {};selected=r.get('selecionado')
        if r.get('estado')!='CANDIDATO_PRIVADO_REVISADO' or not selected:continue
        # A primary refusal cannot erase independently reviewed windows.
        # Every alternative still passes the source-bound canonical checks.
        # E409: receipts refused only by a superseded editorial policy are
        # re-decided offline with the current one (same receipt, no new call).
        from . import revisao_documental as R
        nb=n if slot_base(n,i)==i else {**n,'id':slot_base(n,i)}
        pool=[c for round_ in r['rodadas'] for c in (R.redecidir_por_politica(nb,x) for x in round_['pesquisa']['candidatos']) if (c.get('decisao') or {}).get('estado')=='PERTINENTE_PRIVADO' or (c.get('tipo')=='video' and any((j.get('decisao') or {}).get('estado')=='PERTINENTE_PRIVADO' for j in c.get('janelas') or []))]
        primary=[c for c in pool if [c.get('fonte'),c.get('source_id') or c.get('url')]==list(selected)]
        originals=list(reversed(primary))+[c for c in reversed(pool) if c not in primary]
        cands=[];seen=set()
        for original in originals:
            for c in variantes_janelas_revisadas(nb,original):
                key=((c.get('aquisicao') or {}).get('sha256'),c.get('pagina'),(c.get('decisao') or {}).get('revisao_id'),c.get('local_source'),c.get('fonte'),c.get('source_id') or c.get('url'))
                if key in seen:continue
                seen.add(key);cands.append(c)
        ordered[i]=cands
        for ci,c in enumerate(cands):
            # E406: a slot re-evaluates exactly the candidates of its base need;
            # the per-candidate trial is pure, so compute it once per call.
            ck=(slot_base(n,i),c.get('fonte'),c.get('source_id') or c.get('url'),(c.get('decisao') or {}).get('revisao_id'),json.dumps(c.get('selecao_janela') or {},sort_keys=True,default=str))
            try:
                if ck in tentativas_cache:entry,extra=tentativas_cache[ck]
                else:entry,extra=tentativas_cache.setdefault(ck,_tentar(i,n,c,vazio(),progressao=progressao))
                if entry is not None and entry['need'] is not n:entry={**entry,'need':n}
            except (KeyError,TypeError,ValueError,OSError,StopIteration,AttributeError) as exc:
                rejeicoes.setdefault(i,[]).append({'source_id':c.get('source_id'),'motivo':type(exc).__name__});continue
            if entry is None:
                rejeicoes.setdefault(i,[]).append({'source_id':c.get('source_id'),'sha256':(c.get('aquisicao') or {}).get('sha256'),'reasons':extra});continue
            if extra['sha'] in hashes:
                rejeicoes.setdefault(i,[]).append({'source_id':c.get('source_id'),'reasons':[{'id':i,'motivo':'REPETICAO'}]});continue
            # E415: um plano nunca atravessa o reinício/inversão do laço da fonte.
            from . import cronologia_e415 as CR
            curto=CR.limitar(entry)
            if curto is None:
                rejeicoes.setdefault(i,[]).append({'source_id':c.get('source_id'),'sha256':extra['sha'],'reasons':[{'id':i,'motivo':'E415-REINICIO-CRONOLOGICO'}]});continue
            entry=curto
            if case.get('editorial_asset_first') and case.get('cinema_visual_preselection',True):
                # E414: espaço vazio evitável dispara a expansão sozinho; enquanto o
                # master não existe, a câmera virtual resolve e o pedido fica na fila.
                from . import expansao_e413 as EX
                from . import tela_e414 as TE
                tela=TE.planejar(entry,rapido=True)
                if tela['vazio_evitavel'] and EX.elegivel(entry) and not entry.get('progressao') and (entry.get('framing') or {}).get('modo')!='fonte_integral' and EX.quadros(entry['cap'])<=EX.MAX_Q:
                    pronto=expansoes.buscar(extra['sha'],entry['window']['source_in_seconds'],entry['cap']) if expansoes is not None else None
                    if pronto:entry={**entry,'expansao':pronto}
                    else:pedidos_expansao[(extra['sha'],entry['window']['source_in_seconds'])]={**EX.pedido(entry,c['local_source'],(entry.get('rights') or {}).get('license') or c.get('licenca')),
                        'motivo':tela['modo'],'tela_vazia_s':round((1-tela['preenchimento_medio'])*entry['cap'],3)}
                occupation=ocupacao_cinematografica(entry)
                if occupation<.45:
                    rejeicoes.setdefault(i,[]).append({'source_id':c.get('source_id'),'sha256':extra['sha'],
                        'reasons':[{'id':i,'motivo':'E409-AREA-DE-EVIDENCIA-INSUFICIENTE','max_area':round(occupation,4),
                                    'acao':'REUTILIZAR_ALTERNATIVA_COM_ROI_OU_EXPLICACAO_VERIFICADA'}]});continue
                if tela['modo']=='APROXIMACAO' and not entry.get('expansao'):
                    entry={**entry,'min':min(entry['cap'],max(entry['min'],TE.MIN_APROX))}
            d=c.get('decisao') or {}
            q=d.get('qualidade_explicativa',d.get('relevancia'))
            # A slot never inherits the base need's primary status: its option
            # must be rebuilt and revalidated from its own source-bound review.
            opcoes.setdefault(i,[]).append({'chave':f'{i}#{ci}','reserva':{**extra,'_c':c,'_w':entry['window']},'cap':entry['cap'],'min':entry['min'],
                                            'qualidade':float(q) if isinstance(q,(int,float)) else .5,'modalidade':entry['kind'],'entry':entry,'candidato':c,'primario':ci==0 and [c.get('fonte'),c.get('source_id') or c.get('url')]==list(selected) and not c.get('alternativa_janela_revisada') and slot_base(n,i)==i})
    for i in list(opcoes):
        n=tri[i]
        def admissivel(m,n=n):
            from . import amostragem_documental as AD
            c=m['candidato'];temporal=c.get('exploracao_temporal') or {}
            if not temporal.get('varredura_local'):return False
            if n.get('progressao') or m['entry'].get('progressao'):return False
            if not AD.janela_acao_admissivel(temporal,m['reserva']['range'][0],m['cap']):return False
            # a shot longer than 3.8 s needs proven progression (existing film rule)
            prog=progressao_mesclada(n,m['componentes_opcoes'],m['reserva']['range'][0],m['cap'])
            trial={'type':'video','source_in_seconds':m['reserva']['range'][0],'progressao_visual':prog}
            if prog is None or T.validar_progressao_video(trial,m['cap'],{'expected_sha256':(c.get('aquisicao') or {}).get('sha256')}):return False
            # The cut must reach the second observed action: shorter, it would
            # be a single-action shot longer than 3.8 s (not proven progression).
            segunda=min(e['at'] for e in prog['eventos'] if e['acao_visivel']!=prog['eventos'][0]['acao_visivel'])
            m['min']=max(m['min'],math.ceil(segunda*30+1)/30)
            if m['min']>m['cap']:return False
            m['entry']={**m['entry'],'progressao':prog,'min':m['min'],'framing':enquadramento_mesclado(m['componentes_opcoes'],m['reserva']['range'][0],m['cap'])}
            from . import cronologia_e415 as CR
            curto=CR.limitar({**m['entry'],'cap':m['cap'],'min':m['min'],'window':m['reserva'].get('_w') or m['entry'].get('window')})
            if curto is None:return False
            if curto['cap']<m['cap']:m['cap']=curto['cap'];m['entry']={**m['entry'],'cronologia':curto['cronologia']}
            if case.get('editorial_asset_first') and case.get('cinema_visual_preselection',True) and ocupacao_cinematografica(m['entry'])<.45:return False
            return True
        opcoes[i]=mesclar_janelas_continuas(i,opcoes[i],admissivel)
    # E407: signatures and pairwise repetition verdicts depend only on the
    # bytes (sha), the window and the file; they are kept across the ~46
    # planner calls of one preflight (run 48473422499: 611 k lookups, 30 s).
    def _kassin(res):
        k=res.get('_kassin')
        if k is None:k=res['_kassin']=_kassin0(res)
        return k
    def _kassin0(res):
        return (res.get('sha'),str(res.get('range')),str((res.get('_c') or {}).get('local_source')),str((res.get('_w') or {}).get('source_in_seconds')),str((res.get('_w') or {}).get('duracao_s')))
    def assin(res):
        k=_kassin(res)
        if k not in _SIGS:_SIGS[k]=RS.assinatura(res['_c'],res['_w'])
        return _SIGS[k]
    def _rep(x,y):
        a,b=_kassin(x),_kassin(y)
        k=(a,b) if a<=b else (b,a)
        if k not in _CMP:_CMP[k]=bool(RS.comparar(assin(x),assin(y))['repeticao'])
        return _CMP[k]
    def conflito(x,y):
        if _conflitam(x,y):return True
        if x['sha']==y['sha'] and x['kind']=='video' and y['kind']=='video':
            return _rep(x,y) and not distinct_action_receipts(x['range'][3],y['range'][3])
        return _rep(x,y)
    def validar(i,o):
        # Records other than the originally selected one need a revalidated reservation.
        nb=tri[i] if slot_base(tri[i],i)==i else {**tri[i],'id':slot_base(tri[i],i)}
        if o.get('componentes_opcoes'):
            ok=all(x['primario'] or revalidar_reserva(nb,x['candidato']) for x in o['componentes_opcoes'])
            return (True,None) if ok else (False,'RESERVA_SEM_REVISAO_REVALIDADA')
        if o['primario'] or revalidar_reserva(nb,o['candidato']):return True,None
        return False,'RESERVA_SEM_REVISAO_REVALIDADA'
    if auditoria is not None:
        # E406: sanitized planning table (no URLs, no media): every validated
        # option, its revalidation and pairwise exclusivity, for an exact replay.
        tab={}
        for i,os_ in opcoes.items():
            tab[i]=[{'chave':o['chave'],'cap':o['cap'],'min':o['min'],'kind':o['modalidade'],'sha12':(o['reserva'].get('sha') or '')[:12],
                     'range':[round(x,3) for x in (o['reserva'].get('range') or [])[:2]] or None,'primario':o['primario'],
                     'valida':bool(validar(i,o)[0])} for o in os_]
        todos=[(i,o) for i,os_ in opcoes.items() for o in os_]
        pares=[[a['chave'],b['chave']] for k,(i,a) in enumerate(todos) for (j,b) in todos[k+1:] if i!=j and conflito(a['reserva'],b['reserva'])]
        auditoria.update(opcoes=tab,conflitos=pares,rejeicoes={i:[{k:v for k,v in r.items() if k!='source_id'} for r in rs] for i,rs in rejeicoes.items()},
                         nativos={i:{'kind':x['kind'],'cap':x['cap'],'min':x['min']} for i,x in chosen.items()},
                         base={i:(slot_base(tri[i],i)) for i in tri},pendentes=list(pendentes))
    # E407: needs bound to a CORE unit of the brief (title promise) win scarce
    # shared evidence before optional context (run 48489051704: a 15 s merged
    # shot for f1:2 consumed the only hook source of core f1:1).
    _pol=(case or {}).get('editorial_asset_first') or {}
    _core=set(_pol.get('core_units') or [])
    _unid={**(_pol.get('review_units') or {}),**(_pol.get('complement_units') or {})}
    def _nucleo(i):
        k=_unid.get(slot_base(tri[i],i))
        if not _core or k not in _core:return None
        return k+':apoio' if k in set(_pol.get('motion_units') or []) and tri[i].get('evidencia_visual')!='movimento' else k
    # E415: the sentence each option proves. A sentence already proven by a
    # validated native resource, or an action sentence offered only a still,
    # gains nothing here and cannot outrank another sentence's only picture.
    _opt={x['id']:x['unit'] for x in ((report.get('asset_first') or {}).get('options') or [])}
    _mot=set(_pol.get('motion_units') or [])
    def _unidade(i):
        b=slot_base(tri[i],i);return _opt.get(b) or _opt.get(i) or _unid.get(b)
    _provadas={_unidade(i) for i in chosen}
    def _unidade_nova(i):
        k=_unidade(i)
        return None if k is None or k in _provadas or (k in _mot and tri[i].get('evidencia_visual')!='movimento') else k
    needs_pg={i:{'unidade':_unidade_nova(i),'central':not tri[i].get('opcional'),'nucleo':_nucleo(i),'depende_de':[d for d in tri[i].get('depende_de') or [] if d in tri],'capitulo':capitulo_de.get(i),'afirmacao':afirmacao_de.get(i)} for i in pendentes}
    metas_restantes={k:max(0.0,v-sum(x['cap'] for i,x in chosen.items() if (afirmacao_de.get(i) if isinstance(k,tuple) else capitulo_de.get(i))==k)) for k,v in (metas_capitulos or {}).items()}
    escolha,global_audit=PG.resolver(needs_pg,opcoes,conflito,validar,minimo_s=max(0.0,minimo_s-sum(x['cap'] for x in chosen.values())),orcamento_capitulos=orcamento_capitulos,metas_capitulos=metas_restantes)
    global_audit['cobertas_no_plano']=len(escolha);global_audit['necessidades_planejadas']=len(opcoes)
    for i in pendentes:
        n=tri[i];r=rows.get(i) or {};selected=r.get('selecionado')
        attempts=[{'source_id':x.get('source_id'),'sha256':x.get('sha256'),'status':'REJECTED','reasons':x.get('reasons') or [{'id':i,'motivo':x.get('motivo')}]} for x in rejeicoes.get(i,[])]
        if i in escolha:
            o=escolha[i];entry,extra=_tentar(i,n,o['candidato'],state,progressao=progressao)
            if entry is not None and o.get('componentes'):
                # merged continuous shot: same first review, longer reviewed span
                rng=o['reserva']['range'];sha_m=extra['sha']
                if any(max(rng[0],b)<min(rng[1],e)-.001 for b,e,*_ in state['video_ranges'].get(sha_m,[])):
                    entry,extra=None,[{'id':i,'motivo':'JANELA_REPETIDA_OU_MESMO_FATO_SEM_ACAO_DISTINTA'}]
                else:
                    entry={**entry,'cap':o['cap'],'min':o['min'],'window':o['reserva']['_w'],'progressao':o['entry'].get('progressao'),'framing':o['entry'].get('framing')};extra={**extra,'range':rng}
            if entry is None:
                issues.append({'id':i,'motivo':'PLANO_GLOBAL_INCONSISTENTE','detalhe':extra});continue
            rota={k:o['entry'][k] for k in ('expansao',) if o['entry'].get(k)}
            if rota:entry={**entry,**rota,'min':max(entry['min'],o['min'])}
            _reservar(state,extra);chosen[i]=entry
            attempts.append({'source_id':o['candidato'].get('source_id'),'sha256':extra['sha'],'status':'SELECTED','reasons':[]})
            tentativas_registro.append({'id':i,'attempts':attempts,'fallback_used':not o['primario'],'global_plan':True,'publish':False})
            continue
        if r.get('estado')!='CANDIDATO_PRIVADO_REVISADO' or not selected:
            falta={'id':i,'motivo':r.get('estado','SEM_COBERTURA')}
        elif i not in ordered:falta={'id':i,'motivo':'SEM_CANDIDATO_VINCULADO'}
        else:
            # Precise diagnosis: replay the first remaining option against the
            # committed reservations, else the first per-candidate failure.
            falta=None
            for o in opcoes.get(i,[]):
                entry,extra=_tentar(i,n,o['candidato'],state,progressao=progressao)
                if entry is None:falta=extra[0];break
                if any(conflito(extra|{'_c':o['candidato'],'_w':entry['window']},u['reserva']) for j,u in escolha.items()):
                    falta={'id':i,'motivo':'REPETICAO_SEMANTICA'};break
            if falta is None:
                d=next((x for x in global_audit['diagnostico'] if x['id']==i),None)
                falta={'id':i,'motivo':(d or {}).get('motivo') or 'SEM_CANDIDATO_VINCULADO',**({'reprovacoes':d['reprovacoes']} if d and d.get('reprovacoes') else {})}
                if attempts and falta['motivo'] in ('SEM_OPCAO_VALIDADA','SEM_CANDIDATO_VINCULADO'):falta=attempts[0]['reasons'][0]
        tentativas_registro.append({'id':i,'attempts':attempts,'fallback_used':False,'global_plan':True,'publish':False})
        if tri[i].get('opcional'):lacunas_opcionais.append(falta)
        else:issues.append(falta)
    for i in cronologia_mesma_origem(ids,chosen):
        del chosen[i];(lacunas_opcionais if tri.get(i,{}).get('opcional') else issues).append({'id':i,'motivo':'E426-CRONOLOGIA-MESMA-ORIGEM'})
    capacity=sum(x['cap'] for x in chosen.values())
    if capacity<minimo_s:issues.append({'id':'filme','motivo':'CAPACIDADE_MENOR_MINIMO','segundos':capacity,'minimo_s':minimo_s})
    from . import especificidade_movimento_e331 as M
    return chosen,{'diagnostico_direcao':diagnostico_direcao(case,tri,rows,chosen,issues,minimo_s=minimo_s),'decisoes_complemento':decisoes_complemento,'pedidos_expansao':list(pedidos_expansao.values()),'tentativas_registro':tentativas_registro,'planejamento_global':global_audit,'lacunas_opcionais':lacunas_opcionais,'replanejamento_por_fato':M.fila([tri[i] for i in ids],issues),'pronto_para_tts':not issues,'total':len(ids),'cobertos':len(chosen),
                  'capacidade_s':round(capacity,3),'lacunas':issues,'publicar':False}

def credito_em_tela(credito):
    """Use the actual attribution suffix of the Commons catalogue format
    (title — author (license), Wikimedia Commons), never truncate the author
    or invent attribution. Full credit and source page remain in media.
    """
    if not isinstance(credito,str):return credito
    import html;credito=html.unescape(credito)      # catálogo entrega '&amp;' literal; o autor é o mesmo
    if credito.endswith((', Wikimedia Commons',', via Wikimedia Commons')) and ' — ' in credito:
        title,author=credito.rsplit(' — ',1)
        if title.strip() and author.strip():return author
    return credito


def _distribuir(ids,chosen,length,title):
    # Distribute actual measured time in whole frames; no speed change.
    caps=[math.floor(chosen[i]['cap']*30+1e-6) for i in ids]
    mins=[math.ceil(chosen[i].get('min',1.4)*30-1e-6) for i in ids]
    if not sum(mins)<=length<=sum(caps):raise ValueError('E254-TEMPO-CAPITULO '+title)
    frames=mins.copy()
    for _ in range(length-sum(frames)):
        j=min((j for j in range(len(ids)) if frames[j]<caps[j]),key=lambda j:frames[j])
        frames[j]+=1
    return frames


def plano(case,chosen,tempos,subdivisoes=None):
    shots=[];media={};start=0;maps=[];attachment_reviews={};cenas_pend=[]
    for idx,(ch,end) in enumerate(zip(case['chapters'],tempos,strict=True)):
        ids=ch['needs'];length=end-start
        groups=(subdivisoes or {}).get(idx)
        if groups:
            # P13: claim-level intervals measured from the narration.
            if [i for g,_ in groups for i in g]!=list(ids) or groups[-1][1]!=end:raise ValueError('E405-SUBDIVISAO-INVALIDA '+ch['title'])
            by={};g0=start
            for g,gend in groups:
                by.update(zip(g,_distribuir(g,chosen,gend-g0,ch['title'])));g0=gend
            frames=[by[i] for i in ids]
        else:frames=_distribuir(ids,chosen,length,ch['title'])
        for i,count in zip(ids,frames):
            x=chosen[i];n=x['need']
            if x['kind']=='animation_clip' and x.get('cena_dados'):
                n=x['need']
                shots.append({'id':i,'type':'animation_clip','start':start/30,'end':(start+count)/30,'subject':n['sujeito'],
                              'headline':n['mostrar'],'lead':'Esquema de dados','cues':[]})
                cenas_pend.append((len(shots)-1,x,count));start+=count;continue
            if x['kind']=='animation_clip':
                clip={**x['clip'],'start':start/30,'end':(start+count)/30}
                if count!=round(x['cap']*30):raise ValueError('E314-SEM-RETIMAR')
                shots.append(clip);start+=count;continue
            if x['kind']=='atlas_map':
                m=x['atlas'];span=count/30
                shots.append({'id':i,'type':'atlas_map','start':start/30,'end':(start+count)/30,
                    'headline':n['sujeito'],'lead':ch['title'] if i==ids[0] else '',
                    'cues':[{'at':min(1.1,span*.45),'label':n['sujeito']}]})
                maps.append((i,m));start+=count;continue
            c=x['candidate'];a=c['aquisicao'];mid='m-'+a['sha256'][:12]
            media[mid]={'id':mid,'local_source':c['local_source'],'expected_sha256':a['sha256'],
                        'width':a['width'],'height':a['height'],'duration_s':a['duration_s'],'media_type':x['kind'],
                        **x.get('rights',{'page':c['pagina'],'credit':c['credito'],'license':c['licenca'],'rights_status':'REVIEW_PENDING'})}
            span=count/30
            shot={'id':i,'type':x['kind'],'asset':mid,'start':start/30,'end':(start+count)/30,
                  'subject':n['sujeito'],'headline':n['sujeito'],'lead':ch['title'] if i==ids[0] else '',
                  'source_display':credito_em_tela(c['credito']),'evidence':'representative','focus':[.5,.5],
                  'cues':[{'at':min(1.1,span*.45),'label':n['sujeito']}]}
            if c.get('decisao',{}).get('visualizacao_de_dados') is True:shot['visualizacao_de_dados']=True
            if x['kind']=='photo':
                if c.get('decisao',{}).get('representacao_documentada') is True:
                    shot.update(lead='Ilustração científica',representacao_documentada=True)
                    media[mid]['representacao_documentada']=True
                shot['photo_framing']='integral'
                if n.get('papel_visual')=='detalhe':shot['documentary_detail_intent']=True
                # Opt-in private comparison; existing replay semantics remain unchanged.
                if case.get('avaliar_recorte_foto') is not False:
                    decision=c.get('decisao') or {}
                    roi=decision.get('evidencia_direta_normalizada') or decision.get('enquadramento_contextual_normalizado') or {}
                    if decision.get('revisao_id') and roi.get('escala_origem') in ('xy_0_1','xy_0_1000'):
                        shot['photo_roi_candidate']={**roi,'sha256':a['sha256'],'revisao_id':decision['revisao_id']}
                        from .superficie_divisivel_e409 import classificar as _sup
                        if _sup(n):shot['photo_roi_candidate'].update(superficie_divisivel=True,apresentacao_e410=True)
            else:
                shot.update(source_in_seconds=x['window']['source_in_seconds'],video_zoom=1,video_context_layout='cena_integral')
                from . import observacao_temporal_e315 as O
                observed=O.candidato(n,c,x['window'],span)
                if observed:shot['observacao_temporal_candidata']=observed
                if x.get('expansao'):
                    e=x['expansao'];shot['expansao_e413']={k:e[k] for k in ('path','sha256','source_sha256','start_s','duration_s','profile')}
            if case.get('tela_vertical') is not False:
                from .tela_e414 import planejar as _tela
                shot['tela_e414']=_tela(x,span=span)
            if x.get('framing') and (x['framing'].get('modo')=='fonte_integral' or all(p['at']<span for p in x['framing']['pontos'])):
                shot['video_framing']=x['framing']
                from .superficie_divisivel_e409 import classificar as _sup
                if x['kind']=='video' and _sup(n):shot['superficie_divisivel']=True  # E409 (Claude)
            if x.get('progressao'):
                pv=x['progressao']
                if pv.get('origem')=='JANELAS_REVISADAS_CONTIGUAS_E406':
                    # only the observed events inside the actual cut
                    pv={**pv,'eventos':[e for e in pv['eventos'] if e['at']<span]}
                shot['progressao_visual']=pv
            from .revisao_documental import extrair_ancoragem
            review=extrair_ancoragem(n,c,x.get('window'))
            if review and (x['kind']=='photo' or (review['source_in']==shot.get('source_in_seconds') and isinstance(review['reviewed_span'],(int,float)) and review['reviewed_span']>=span)):
                attachment_reviews[i]=review
            shots.append(shot);start+=count
    if cenas_pend:
        from . import cena_dados_e409 as CD
        shots=CD.renderizar_plano(shots,cenas_pend)
    result={'formato':'filme_editorial','tipo':'PROVA_VISUAL_PRIVADA','publicar':False,
            'titulo':case['tema'],'duracao':start/30,'media':media,'shots':shots,'documentary_framing':'ADAPTIVE_REVIEW_V1',
            'necessidades_direcao':[{'id':i,'fatos':chosen[i]['need']['fatos'],'mostrar':chosen[i]['need']['mostrar'],'papel_visual':chosen[i]['need'].get('papel_visual','a_definir'),'evidencia_visual':chosen[i]['need'].get('evidencia_visual'),'preferencia_midia':chosen[i]['need'].get('preferencia_midia','adequada_ao_fato'),**({'representacao_documentada':True} if chosen[i]['need'].get('representacao_documentada') is True else {})} for i in (s['id'] for s in shots)]}
    for i,m in maps:
        result=B.inserir_no_filme(result,i,Path(m['local_source']),Path(m['atlas_proof']),m.get('intencao','localizar'))
    from . import comparacao_documental_e311 as C
    result['comparacoes_documentais']=C.aplicar(case,chosen,result)
    from . import revelacao_documental_e327 as R327
    result['revelacoes_documentais']=R327.aplicar(case,chosen,result)
    if case.get('composicao_documental') in ('PRIVATE_V2','PRIVATE_V3','PRIVATE_V4'):result['composicao_documental']=case['composicao_documental']
    from .aderencia_motor_e405 import aplicar_plano_canonico
    aplicar_plano_canonico(result,case)
    if attachment_reviews:result['motion_observed_reviews']=attachment_reviews
    from .motion_intake_e3888 import integrar
    return integrar(case,result)
