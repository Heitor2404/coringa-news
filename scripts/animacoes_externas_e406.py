"""E406: metered external explanatory animation intake, PRIVATE ONLY.
Use the existing E314 clean-clip bridge; no literal-footage approval, no
arbitrary crop, no native authorship claim. Short clips or an explicitly reviewed window of a longer source; no blind truncation.
"""
import hashlib,json,math,os,re,subprocess
from pathlib import Path
from urllib.parse import urlsplit
from src.v4.formatos import politica_animacao as PA,complemento_integral_e314 as E
from scripts.qa_pixels_finais_e405 import accounted_ask,extract,sha
from scripts.complemento_autonomo_e405 import obligations,technical,RULES,ART_REVIEW_VERSION,write

def licensed(c):
    if c.get('fonte')=='commons_vector':
        from scripts.e432_animar import candidate
        return c.get('mode') in (1,2) and c==candidate(c['mode'])
    if c.get('fonte')=='github_animation':
        from src.v4.formatos import github_animation_e423 as GH
        return GH.licensed(c)
    from src.v3.biblioteca import classificar_licenca
    page=urlsplit(c.get('pagina') or '')
    u=urlsplit(c.get('url') or '')
    lic=classificar_licenca(c)
    # BY-SA adaptation obligations are not yet implemented. No NC/ND,
    # uncertain author, restricted material, or guessed source URL.
    raw=str(c.get('licenca') or '').strip()
    author=c.get('autor_integral')
    if (c.get('natureza_preliminar')!='REPRESENTACAO_DECLARADA'
        or c.get('direitos')!='DECLARACAO_INDIVIDUAL_PENDENTE_AUDITORIA'
        or c.get('restricoes') or lic['uso_comercial']!='sim'
        or lic['licenca'] not in ('CC0','domínio público','CC BY')
        or not isinstance(author,str) or not author.strip() or len(author)>90
        or 'autor desconhecido' in author.casefold()
        or re.search(r'\b(unknown|anonymous|desconhecido)\b',author,re.I)
        or page.scheme!='https' or page.hostname!='commons.wikimedia.org' or not page.path.startswith('/wiki/File:')
        or u.scheme!='https' or u.hostname!='upload.wikimedia.org'
        or any(x.username or x.password or x.port not in (None,443) for x in (page,u))
        or not isinstance(c.get('source_id'),int) or c['source_id']<=0):
        return False
    if lic['licenca']=='CC BY':
        link=urlsplit(c.get('licenca_url') or '')
        if link.scheme!='https' or link.hostname!='creativecommons.org' or not re.fullmatch(r'/licenses/by/[1-4]\.0/?',link.path):
            return False
    return bool(raw)

def source_info(original):
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(original)],timeout=30))
    v=next(s for s in info['streams'] if s['codec_type']=='video')
    duration=float(v.get('duration') or info['format']['duration'])
    if not math.isfinite(duration) or duration<3:
        raise ValueError('E406-EXTERNAL-SOURCE-FORMAT')
    return duration,v

def choose_reviewed_window(original,n,u,ask,*,frame=extract):
    """One batched inspection, full-source timestamps, explicit selection or
    refusal. Sparse samples only nominate a window; the adapted clip still
    needs independent pixel and motion review before earning coverage."""
    duration,_=source_info(original)
    if duration<=8:
        return None
    count=min(5,max(2,math.ceil(duration/6)))
    length=6.
    starts=sorted({math.floor((duration-length)*i/(count-1)*30)/30 for i in range(count)})
    from src.v4.formatos.janelas_animacao_e425 import scan
    proposals=scan(original,duration)
    if proposals:starts=[x['start'] for x in proposals]
    windows=[];images=[]
    for i,start in enumerate(starts):
        times=[round(start+length*f,6) for f in (.12,.50,.88)]
        samples=[]
        for t in times:
            img=frame(original,t)
            if not isinstance(img,bytes) or not img.startswith(b'\xff\xd8'):
                raise ValueError('E407-EXTERNAL-WINDOW-DECODE')
            images.append(img);samples.append({'source_time':t,'sha256':hashlib.sha256(img).hexdigest()})
        windows.append({'id':i,'start':start,'duration':length,'samples':samples})
    prompt="""Selecione no máximo UMA janela de uma animação externa, a partir dos quadros originais em ordem (3 por janela). A janela precisa demonstrar a ação e relação da frase, com referente reconhecível, causa e efeito, sem depender de textos estrangeiros nem cortar etapas indispensáveis. Não selecione por tema ou aparência apenas. Se nenhuma demonstrar o fato, retorne window_id null. Não invente novos tempos. JSON exato {"window_id":0,"observation":"evidência visual concreta de pelo menos 40 caracteres"}. """
    response=ask(prompt+json.dumps({'need':n['mostrar'],'fact':u['text'],'windows':windows},ensure_ascii=False),images)
    if (not isinstance(response,dict) or set(response)!={'window_id','observation'}
        or not isinstance(response['observation'],str) or len(response['observation'].strip())<40
        or (response['window_id'] is not None and (type(response['window_id']) is not int or response['window_id'] not in range(len(windows))))):
        raise ValueError('E407-EXTERNAL-WINDOW-REVIEW-FORMAT')
    if response['window_id'] is None:
        raise ValueError('E407-EXTERNAL-NO-RELEVANT-WINDOW')
    return {'publish':False,'original_sha256':sha(original),'source_duration':duration,
            'need_id':n['id'],'fact':u['text'],'selected':windows[response['window_id']],
            'observation':response['observation'],'reviewed_windows':windows}

def source_rect(width,height):
    """Exact even-sized, undistorted source rectangle, top-aligned to the
    existing clean stage. The unused padded canvas is not evidence."""
    if min(width,height)<=0:raise ValueError('E407-EXTERNAL-DIMENSIONS')
    scale=min(1080/width,888/height)
    w=max(2,int(width*scale)//2*2);h=max(2,int(height*scale)//2*2)
    x=(1080-w)//2
    return [x,456,x+w,456+h]

def adapt(original,dest,*,minimum_px=600,window=None,focus_plan=None):
    duration,v=source_info(original)
    if min(v['width'],v['height'])<minimum_px:
        raise ValueError('E406-EXTERNAL-SOURCE-FORMAT')
    start=0.
    if window is not None:
        s=window.get('selected') or {};start=s.get('start');span=s.get('duration')
        if (window.get('publish') is not False or window.get('original_sha256')!=sha(original)
            or abs(window.get('source_duration',-1)-duration)>1e-6
            or type(start) not in (float,int) or type(span) not in (float,int)
            or not math.isfinite(start) or not math.isfinite(span) or start<0
            or not 3<=span<=8 or start+span>duration+1e-6):
            raise ValueError('E407-EXTERNAL-WINDOW-BINDING')
        duration=span
    elif duration>8:
        raise ValueError('E407-EXTERNAL-WINDOW-REQUIRED')
    frames=math.floor(duration*30+1e-6)
    x,y,r,b=rect=source_rect(v['width'],v['height'])
    vf=f'fps=30,scale={r-x}:{b-y}:flags=lanczos,pad=1080:1920:{x}:{y}:color=black,setsar=1,format=yuv420p'
    if focus_plan is not None:
        from src.v4.formatos.foco_explicativo_e407 import render
        render(original,dest,start,frames,rect,focus_plan,sha(original))
    else:
        subprocess.run(['ffmpeg','-v','error','-xerror','-y','-ss',str(start),'-i',str(original),'-map','0:v:0','-an','-sn','-dn','-vf',vf,'-frames:v',str(frames),'-c:v','libx264','-crf','18',str(dest)],check=True,timeout=180)
    q=technical(dest,frames)
    q['external_source_rect_1080']=rect
    if focus_plan is not None:q['focus_plan']=focus_plan
    return frames,q

def inspect(n,u,c,video,frames,ask):
    times=[(frames-1)/30*f for f in (.03,.16,.30,.46,.62,.78,.96)]
    images=[extract(video,t) for t in times]
    prompt="""Fiscal independente de uma ANIMAÇÃO EXPLICATIVA EXTERNA, não filmagem. Veja os quadros reais em sequência.
Reprove se não demonstra a afirmação e a ação completas, se falta a causa ou o efeito, se é apenas decorativa, se tem inglês ou rótulos ilegíveis, marca/legenda conflitante, área vazia evitável, geometria enganosa ou movimento insuficiente. Não aceite texto ou metadados como prova. Avalie perda de contexto durante o enquadramento vertical. A marca Taiwan será composta depois, sem legenda contínua. Não exija que a marca esteja incorporada ao clipe. A representação não pode ser confundida com registro literal nem sugerir fato, escala ou mecanismo não sustentado pela fonte factual. O material de origem deve ser pertinente à afirmação, não apenas ao tema. Responda exatamente JSON { "fact":"PASS|FAIL","action":"PASS|FAIL","labels":"PASS|FAIL","composition":"PASS|FAIL","quality":"PASS|FAIL","conceptual":"PASS|FAIL","observation":"descrição concreta dos objetos, movimento e relação demonstrada" }.\n"""+json.dumps({'need':n['mostrar'],'fact':u['text'],'factual_source':u['source'],'external_page':c['pagina']},ensure_ascii=False)
    prompt+="""
Decida também se um mecanismo complexo ganha clareza com foco numa peça durante a frase factual. Acrescente "focus":null se não houver benefício inequívoco, se houver corte de câmera, atribuição embutida que seria perdida, referente móvel sem região estável, ou se zoom prejudicar contexto. Caso contrário, "focus":{"anchor_phrase":["palavras","exatas","da","frase"],"anchor_word_index":1,"bbox":[0.1,0.3,0.2,0.4],"essential_bbox":[0.05,0.25,0.3,0.5],"mark":"pointer|ellipse","first_sample":0,"last_sample":3,"observation":"descrição da peça e região estável em todos os quadros consecutivos, de pelo menos 40 caracteres"}. Caixas normalizadas em relação ao quadro PORTRAIT inteiro recebido, incluindo margens; essential_bbox inclui todas as relações e atribuições que não podem ser cortadas. Índices 0–6 das amostras reais; mínimo três consecutivas. Seta aponta a peça, não inventa direção de fluxo. Não force foco em cenas simples. A frase de âncora deve ser trecho literal da afirmação. Se a mesma cena contém etapas distintas que realmente exigem atenção a peças diferentes, focus pode ser uma lista de até três objetos com o mesmo contrato, em ordem de fala. Cada peça deve ter sua própria âncora literal e região estável observada; não repetir a mesma peça ou sugerir setas de trajetória. Se não houver tempo para cada gesto ser lido, prefira um único foco.
"""
    a=ask(prompt,images)
    if not isinstance(a,dict) or set(a) not in (set(RULES)|{'observation'},set(RULES)|{'observation','focus'}) or any(a[k] not in ('PASS','FAIL') for k in RULES) or not isinstance(a['observation'],str) or len(a['observation'].strip())<40:
        raise ValueError('E406-EXTERNAL-REVIEW-FORMAT')
    samples=[{'time':t,'sha256':hashlib.sha256(im).hexdigest()} for t,im in zip(times,images)]
    from src.v4.formatos.foco_postvoice_e407 import validate_proposal,validate_proposals
    proposed=a.get('focus')
    focus=validate_proposals(proposed,samples) if isinstance(proposed,list) else validate_proposal(proposed,samples)
    return {'publish':False,'review_version':ART_REVIEW_VERSION,'sha256':sha(video),'need_id':n['id'],'fact':u['text'],'source':u['source'],'external_page':c['pagina'],'samples':samples,'focus':focus,'rules':{k:a[k] for k in RULES},'observation':a['observation'],'status':'PASS' if all(a[k]=='PASS' for k in RULES) else 'FAIL'}

def candidate_leads(limited,result,eligible,search,animation_leads,*,use_archive,archive_only=False):
    """Evaluate archived candidates before expensive external discovery.
    A rejected archive leaves the original metered fallback intact.
    The result dictionary is intentionally shared with the consuming loop.
    """
    if use_archive:
        from scripts.e432_animar import discover
        for i,(n,u) in eligible.items():
            if i in result:continue
            known=discover(n,u)
            if known:
                yield {'id':i,'status':'REVISAR_ACERVO_AUTENTICADO','candidatos':known}
        limited={**limited,'triagem':[n for n in limited['triagem'] if n['id'] not in result]}
        if not limited['triagem']:return
    if not archive_only:yield from animation_leads(limited,result,search)

def select(report,packets,root,t,*,search=None,ask=accounted_ask,adapter=adapt,reviewer=inspect,run=None,janela=None,vector_recover=None,archive_only=False):
    from scripts.entregas_integral_e405 import animation_leads,commons_animation_search
    from src.v4.politica_aquisicao import VIDEO_HARD_CAP
    if archive_only and vector_recover is None:raise ValueError('E440_ARCHIVE_ONLY_REQUIRES_RECOVERY')
    search_is_default=search is None and not archive_only
    search=search or (lambda q:commons_animation_search(q,transport=t))
    result=dict(packets);audit=[];entries={};used={p.get('sha256') for p in packets.values()}
    eligible={n['id']:(n,u) for n,u,_ in obligations(report,result)}
    if not eligible:return result,{'status':'SEM_LACUNAS','routes':[]}
    limited={**report,'triagem':[n for n in report['triagem'] if n['id'] in eligible]}
    leads=candidate_leads(limited,result,eligible,search,animation_leads,
                          use_archive=vector_recover is not None,archive_only=archive_only)
    cache={};github_rights_cache={};vector_cache={};routes={}
    rows={r['necessidade_id']:r for r in report['cobertura']}
    run=int(run or os.environ['GITHUB_RUN_ID'])
    for lead in leads:
        i=lead['id'];n,u=eligible[i]
        if i in result:continue
        if i not in routes:
            item={'id':i,'discovery':lead['status'],'candidates':[]}
            audit.append(item);routes[i]=item
        else:
            item=routes[i];item['fallback_discovery']=lead['status']
        from scripts.e432_animar import discover,adapt_vector
        candidates=lead['candidatos'] if vector_recover is not None else [*lead['candidatos'],*discover(n,u)]
        for c in candidates:
            vector=c.get('fonte')=='commons_vector'
            if not licensed(c):
                item['candidates'].append({'source_id':c.get('source_id'),'status':'DIREITOS_PENDENTES'});continue
            # Longer assets may yield a specifically inspected excerpt.
            try:dur=float(c.get('duracao_declarada') or 0)
            except (ValueError,TypeError):continue
            if dur and (not math.isfinite(dur) or dur<3):continue
            sid=c['source_id'];dest=Path(root)/'complementos-autonomos'/i
            dest.mkdir(parents=True,exist_ok=True)
            original_dir=Path(root)/'animacoes-externas'/str(sid);original_dir.mkdir(parents=True,exist_ok=True)
            original=original_dir/'original.video';receipt_file=original_dir/'receipt.json'
            record={'source_id':sid,'page':c['pagina'],'status':'PENDENTE'};item['candidates'].append(record)
            github=c.get('fonte')=='github_animation'
            rights=None
            archived=None
            try:
                if vector and vector_recover is not None:
                    if sid not in vector_cache:
                        vector_cache[sid]=vector_recover(c,original_dir)
                    archived=vector_cache[sid]
                    original,rendered,q=archived
                    transfer={'sha256':sha(original),'bytes':original.stat().st_size,
                              'origin':'PRIVATE_VECTOR_ARCHIVE'}
                    if transfer['sha256']!=c['sha256'] or sha(rendered)!=q['sha256']:
                        raise ValueError('E438_ARCHIVE_BINDING')
                    write(receipt_file,{'publish':False,'candidate':c,'transfer':transfer,
                         'rights_status':'PENDING_INDIVIDUAL_AUDIT','github_rights':None,
                         'archive_tag':'review-e437-vector-assets-50169036194-1'})
                    record['reuse']='PRIVATE_VECTOR_ARCHIVE'
                elif sid not in cache:
                    if original.is_file() and receipt_file.is_file():
                        old=json.loads(receipt_file.read_text())
                        if old.get('candidate')!=c or old.get('transfer',{}).get('sha256')!=sha(original):raise ValueError('E406-EXTERNAL-ORIGINAL-SCOPE')
                        transfer=old['transfer']
                    else:
                        if github:
                            from src.v4.formatos import github_animation_e423 as GH
                            rights=GH.verify_license(c,t);github_rights_cache[sid]=rights
                            transfer=t.get_file(c['url'],{'raw.githubusercontent.com'},min(VIDEO_HARD_CAP,c['github_asset']['size']),original)
                            GH.verify_file(c,original)
                        else:transfer=t.get_file(c['url'],{'upload.wikimedia.org'},VIDEO_HARD_CAP,original)
                        write(receipt_file,{'publish':False,'candidate':c,'transfer':transfer,'rights_status':'PENDING_INDIVIDUAL_AUDIT','github_rights':rights})
                    if transfer['sha256']!=sha(original):raise ValueError('E406-EXTERNAL-ORIGINAL-HASH')
                    cache[sid]=(original,transfer)
                if archived is None:original,transfer=cache[sid]
                if github:
                    from src.v4.formatos import github_animation_e423 as GH
                    GH.verify_file(c,original)
                    if sid not in github_rights_cache:github_rights_cache[sid]=GH.verify_license(c,t)
                    rights=github_rights_cache[sid]
                video=dest/'portrait.mp4'
                if vector:
                    if transfer['sha256']!=c['sha256']:raise ValueError('E432_ORIGINAL')
                    duration=5.6
                else:duration,_=source_info(original)
            except (ValueError,RuntimeError,OSError,KeyError,StopIteration,subprocess.SubprocessError,ImportError) as exc:
                record.update(status='ATIVO_INVALIDO_OU_INDISPONIVEL',reason=str(exc)[:180]);continue
            window=None
            if duration>8:
                try:window=(janela or choose_reviewed_window)(original,n,u,ask)
                except ValueError as exc:
                    # Only our explicit refusal/envelope may be treated as a
                    # candidate rejection. Provider failure must propagate.
                    if not str(exc).startswith('E407-EXTERNAL-'):raise
                    record.update(status='JANELA_NAO_APROVADA',reason=str(exc)[:180]);continue
                write(dest/f'external-window-{sid}.json',window)
            try:
                if archived is not None:
                    import shutil
                    shutil.copyfile(rendered,video)
                    frames=168
                elif vector:frames,q=adapt_vector(original,video,c)
                else:frames,q=adapter(original,video,window=window) if window is not None else adapter(original,video)
                if q.get('sha256')!=sha(video):raise ValueError('E406-EXTERNAL-ADAPT-HASH')
            except (ValueError,RuntimeError,OSError,KeyError,StopIteration,subprocess.SubprocessError,ImportError) as exc:
                record.update(status='ATIVO_INVALIDO_OU_INDISPONIVEL',reason=str(exc)[:180]);continue
            # Provider failure is not rejection and must propagate.
            r=reviewer(n,u,c,video,frames,ask)
            write(dest/f'external-review-{sid}.json',r)
            digest=sha(video)
            if (r.get('status')!='PASS' or r.get('publish') is not False or r.get('review_version')!=ART_REVIEW_VERSION or r.get('sha256')!=digest or r.get('need_id')!=i or r.get('fact')!=u['text'] or r.get('source')!=u['source'] or r.get('external_page')!=c['pagina'] or set(r.get('rules',{}))!=set(RULES) or any(v!='PASS' for v in r['rules'].values()) or len(str(r.get('observation') or '').strip())<40):
                record['status']='REVISAO_NAO_APROVADA';continue
            if digest in used:
                record['status']='REPETICAO';continue
            key='external_e406_'+digest[:24]
            entry={'status':'CANDIDATO','reference_sha256':digest,'reference_run':run,'frames':frames,'fps':30,'dimensions':[1080,1920],'clean_layout':'E402_EXPANDED_TAIWAN_PRIVATE','source':c['pagina'],'credit':'Ilustração · '+c['autor_integral']+' · '+c['licenca']+' · '+('GitHub' if github else 'Wikimedia Commons'),'allowed_actions':[n['mostrar']],'routing_actions':[n['mostrar']],
                   'external_origin':{'original_sha256':transfer['sha256'],'page':c['pagina'],'url':c['url'],'author':c['autor_integral'],'license':c['licenca'],'license_url':c.get('licenca_url'),'adaptation':'Enquadramento integral no palco Taiwan, áudio removido, 30 fps','rights_status':'PENDING_INDIVIDUAL_AUDIT'}}
            if vector:
                entry['external_origin']['adaptation']='Adaptação vertical de SVG com cores e percurso da água em movimento, sem textos da fonte. Esquema sem escala.'
                entry['clean_layout']='E402_REFERENCE_NATIVE_PRIVATE'
                entry['vector_receipt']=q['vector_receipt']
                from scripts.e432_animar import vector_binding
                vector_binding(entry)
            if github:entry['external_origin']['github_rights']=rights
            rect=q.get('external_source_rect_1080')
            if rect is not None:entry['external_source_rect_1080']=rect
            if window is not None:
                entry['external_origin'].update(source_window=window,adaptation='Trecho inspecionado, enquadramento integral no palco Taiwan, áudio removido, 30 fps')
            packet={'publicar':False,'direitos_aprovados':False,'origem':'INSPECAO_ASSISTIDA_PRIVADA','necessidade_id':i,'fatos':n['fatos'],'acao':n['mostrar'],'lacuna':n['lacuna'],'midia_adequada':False,'motivo_lacuna':'IMPOSSIVEL_FILMAR','revisao_id':hashlib.sha256(json.dumps(r,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),'justificativa':r['observation'],'renderer':key,'sha256':digest,'referencia':c['pagina'],'local_source':str(video),'art_review':r,'external_origin':entry['external_origin']}
            PA.POLICY['external_candidates'][key]=entry
            try:E.entrega(n,rows[i],packet,canonical=True)
            except (ValueError,RuntimeError,OSError,KeyError,TypeError) as exc:
                PA.POLICY['external_candidates'].pop(key,None);record.update(status='PONTE_RECUSOU',reason=str(exc)[:180]);continue
            entries[key]=entry;result[i]=packet;used.add(digest)
            write(dest/'proof.json',{'publish':False,'coverage_credit':'CANONICAL_BRIDGE_REQUIRED','entry':entry,'packet':packet,'technical':q,'visual_review':r,'original_receipt':str(receipt_file)})
            record['status']='CANDIDATO_PRIVADO_VERIFICADO';break
    # A bounded extra search is useful only for unresolved needs. Repository
    # licensing is NOT an individual asset receipt; leads remain outside E314.
    if search_is_default and any(i not in result for i in eligible):
        from src.v4.formatos import github_animation_e423 as GH
        n=next(n for i,(n,_) in eligible.items() if i not in result)
        queries=(n.get('pesquisa') or {}).get('consultas_en') or [n['sujeito']]
        try:github_leads=GH.repository_leads(queries[0],t)
        except (ValueError,RuntimeError,OSError,TypeError) as exc:github_leads=[{'status':'DISCOVERY_UNAVAILABLE','reason':type(exc).__name__}]
    else:github_leads=[]
    if entries:
        p=PA.ROOT/'motor4/remotion/src/formatos/animation-policy.json'
        base=json.loads(p.read_text());base['external_candidates'].update(entries);write(p,base)
    return result,{'status':'CONCLUIDO','routes':audit,'entries':list(entries),'github_repository_leads':github_leads,'publish':False}

def reserved(report,packets,root,op):
    from scripts.reserva_cofre_e404 import Store,run_reserved
    from src.v4 import reserva_aquisicao as R
    from src.v4.aquisicao_documental import Transporte
    from src.v4.verificacao_factual_e405 import restringir_relatorio
    root=Path(root)
    if not obligations(report,packets):return packets,{'status':'SEM_LACUNAS'}
    # This is a new acquisition in the normal authorized private run only.
    if (os.getenv('CORINGA_E405_CANONICAL')!='1' or os.getenv('CORINGA_SEM_COTA_DOCUMENTAL')!='1'
        or os.getenv('CAIXA_TETO_USD')!='0' or op.get('publish') is not False):
        raise ValueError('E406-EXTERNAL-AUTHORIZATION')
    verified=root/'verificacao-factual.json'
    if not verified.is_file():return packets,{'status':'SEM_VERIFICACAO_FACTUAL'}
    scoped,_,_=restringir_relatorio(report,json.loads(verified.read_text()))
    if not obligations(scoped,packets):return packets,{'status':'SEM_LACUNAS_VERIFICADAS'}
    scope=op['authorization']['books']['acquisition']
    store=Store.connect(scope,os.environ['GH_TOKEN'])
    state,_=store.read()
    if state.get('politica')!='CONTABILIZACAO_SEM_COTA' or R.totals(state)['blocked']:raise R.BudgetBlocked('E406-EXTERNAL-LEDGER')
    attempt='e254-animacao-'+op['case_id'].replace('_','-')+'-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
    if os.getenv('CORINGA_E405_RECUPERACAO')=='r1':attempt+='-r1'
    R.ident(attempt)
    def work(t):
        try:
            from scripts.e437_vector_bundle import recover
            return select(scoped,packets,root,t,vector_recover=recover)
        finally:write(root/'medicao-animacoes-externas.json',{'publish':False,'scope':scope,'attempt':attempt,'actual_bytes':t.bytes,'http':t.http})
    try:return run_reserved(store,attempt,None,work,transport_factory=lambda max_bytes:Transporte(max_http=float('inf'),max_bytes=max_bytes,max_wait=30,max_elapsed=480))
    finally:
        state,revision=store.read()
        write(root/'reserva-animacoes-externas.json',{'publish':False,'scope':scope,'attempt':attempt,'entry':state['attempts'].get(attempt),'ledger_commit':revision})
