"""E405 canonical private coverage intake. No new renderer or semantic bypass.
Map inputs are independently reviewed geography, not coordinates from a director.
Registered animation clips require a current independent gap review and exact action.
"""
import json,os,re,sys,math,subprocess
from pathlib import Path
from urllib.parse import urlsplit
from src.v4.formatos import politica_animacao as PA,complemento_integral_e314 as E

def review_scope(n,m,case_id):
    objective=(n.get('solicitacao_atlas') or {}).get('objetivo')
    if (n.get('necessidade')!='territorio' or objective not in ('localizacao','relevo')
        or m.get('case_id')!=case_id or m.get('need_id')!=n['id'] or m.get('fatos')!=n['fatos']
        or m.get('mostrar')!=n['mostrar'] or m.get('objective')!=objective
        or m.get('publish') is not False or m.get('origin') not in ('INSPECAO_ASSISTIDA_PRIVADA','COORDENADAS_DOCUMENTAIS_VERIFICADAS')
        or m.get('require_clean_editorial') is not True or m.get('restore') is not None
        or not re.fullmatch('[a-z0-9_]{1,40}',str(m.get('id','')))
        or not isinstance(m.get('scope'),str) or len(m['scope'])<25):
        raise ValueError('E405-ATLAS-ESCOPO')
    if m.get('origin')=='COORDENADAS_DOCUMENTAIS_VERIFICADAS':
        r=m.get('coordinate_receipt') or {}
        if objective!='localizacao' or r.get('schema')!='coringa.geo.coordinate.v1' or r.get('publish') is not False or r.get('fact') not in n['fatos'] or r.get('source')!=m.get('fonte_localizacao') or any(not re.fullmatch('[a-f0-9]{64}',str(r.get(k,''))) for k in ('original_sha256','text_sha256')):raise ValueError('E406-ATLAS-RECIBO')
    for key in ('fonte_localizacao','fonte_regiao'):
        u=urlsplit(m.get(key,''))
        if u.scheme!='https' or not u.hostname or u.username or u.password or u.port not in (None,443):
            raise ValueError('E405-ATLAS-FONTE')
    q=m['atlas'];o,s,l,b=q['roi'];x,y=q['lonlat']
    if not all(type(v) in (int,float) and math.isfinite(v) for v in (o,s,l,b,x,y)) or not -180<o<=x<=l<180 or not -84<s<=y<=b<84 or o>=l or s>=b:
        raise ValueError('E405-ATLAS-ROI')
    if not isinstance(q.get('label'),str) or not q['label'].strip() or not isinstance(m.get('title'),str) or not m['title'].strip():
        raise ValueError('E405-ATLAS-ROTULO')
    duration=m.get('duration_s')
    if type(duration) not in (int,float) or not 1.4<=duration<=8 or abs(duration*30-round(duration*30))>1e-6:
        raise ValueError('E405-ATLAS-TEMPO')
    if objective=='relevo':
        from src.v4.formatos import relevo_documental as RD
        RD.validate(m.get('elevation_review'),q['roi'])
    return m

def map_render(n,m,root,transport):
    from src.v4.formatos.direcao_visual_e422 import propagation_requirement,PROPAGATION_ERROR
    if propagation_requirement(n):raise ValueError(PROPAGATION_ERROR)
    # Exact registered geometry wins over a generic place marker.
    from src.v4.formatos.geometria_registrada_e426 import match
    if match(n,m):
        from scripts.restaurar_geometria_e436 import recover
        return recover(n,m,os.getenv('CORINGA_GEOMETRY_STORE','stage_atlas/e426'))
    # E413: country/ocean scale uses the registered offline locator route.
    from scripts.e413_consolidar import precisa_mapa_amplo,mapa_amplo
    from src.v4.formatos.escala_cartografica_e409 import aproximar
    perto=aproximar(m)
    if transport is not None and not precisa_mapa_amplo(perto):m=perto
    if precisa_mapa_amplo(m):
        from src.v4.formatos import ponte_mapa_atlas as B0
        r=mapa_amplo(n,m,root,None)
        d={'necessidade_id':n['id'],'fatos':n['fatos'],'mostrar':n['mostrar'],'origem':'CURADORIA_GEOGRAFICA_VERIFICADA','local_source':r['local_source'],'atlas_proof':r['atlas_proof'],'expected_sha256':B0.sha256(Path(r['local_source']))}
        if B0.validar_comprovante(d):raise ValueError('E405-ATLAS-COMPROVANTE')
        return d
    from scripts import qa_atlas_multiscale as G,qa_documentario_geografia_e219 as Geo,formatos_raster as R
    from src.v4.formatos import ponte_mapa_atlas as B
    dest=Path('stage_atlas/e405-integral')/m['case_id']/n['id'];dest.mkdir(parents=True,exist_ok=True)
    old=Geo.MAP;Geo.MAP=dest
    try:
        with R.transporte_documental(transport):
            acquired=G.adquirir_bases(m)
        ch,p,cam=G.resolver(m,acquired,m['duration_s'])
        from src.v4.formatos.escala_cartografica_e409 import validar_camera
        validar_camera(m,cam,acquired['metas'])
        Geo.write(dest/'planejamento.json',{'publish':False,'scope':m['scope'],'source':m['fonte_localizacao'],'region_source':m['fonte_regiao'],'camera':cam,'rasters':acquired['metas'],'review':m})
        clip,proof=Geo.mapclip(ch,m['duration_s'],plano_resolvido=p,documentary_layout=True)
    finally:Geo.MAP=old
    qproof=json.loads(proof.read_text())
    if qproof.get('editorial_title_baked') is not False:raise ValueError('E405-ATLAS-LAYOUT')
    if m.get('facility_detail'):
        qproof['facility_detail']={**m['facility_detail'],'camera_final_zoom':cam['zoom_fim']}
        proof.write_text(json.dumps(qproof,ensure_ascii=False,indent=2))
    if m.get('coordinate_receipt'):
        qproof['coordinate_receipt']=m['coordinate_receipt'];proof.write_text(json.dumps(qproof,ensure_ascii=False,indent=2))
    if m.get('objective')=='relevo':
        from src.v4.formatos import relevo_documental as RD
        qproof['relief_comparison']={**cam['relief_comparison'],'need_id':n['id'],'facts':n['fatos'],'show':n['mostrar']}
        RD.check(qproof,n)
        proof.write_text(json.dumps(qproof,ensure_ascii=False,indent=2))
    delivery={'necessidade_id':n['id'],'fatos':n['fatos'],'mostrar':n['mostrar'],'origem':'CURADORIA_GEOGRAFICA_VERIFICADA','local_source':str(clip),'atlas_proof':str(proof),'expected_sha256':B.sha256(clip)}
    if B.validar_comprovante(delivery):raise ValueError('E405-ATLAS-COMPROVANTE')
    return delivery

def reserved_map(n,m,root,operation):
    from scripts.reserva_cofre_e404 import Store,run_reserved
    from src.v4 import reserva_aquisicao as R
    from src.v4.aquisicao_documental import Transporte
    scope=operation['authorization']['books']['acquisition']
    store=Store.connect(scope,os.environ['GH_TOKEN'])
    state,_=store.read()
    totals=R.totals(state)
    livre=state.get('politica')=='CONTABILIZACAO_SEM_COTA'
    if livre!=(os.getenv('CORINGA_SEM_COTA_DOCUMENTAL')=='1'):raise R.BudgetBlocked('E405-ATLAS-POLITICA')
    cap=None if livre else min(128_000_000,totals['available_bytes'])
    if totals['blocked'] or (not livre and cap<=65536):raise R.BudgetBlocked('E405-ATLAS-SALDO')
    attempt='e254-atlas-'+operation['case_id'].replace('_','-')+'-'+n['id'].replace('_','-')+'-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
    if os.getenv('CORINGA_E405_RECUPERACAO')=='r1':attempt+='-r1'
    R.ident(attempt)
    def work(t):
        if not livre:t.max_bytes=cap-65536
        return map_render(n,m,root,t)
    def factory(max_bytes):return Transporte(max_bytes=max_bytes,max_http=float('inf') if livre else 180,max_wait=30,max_elapsed=480)
    try:return run_reserved(store,attempt,cap,work,transport_factory=factory)
    finally:
        state,revision=store.read()
        dest=Path('stage_atlas/e405-integral')/m['case_id']/n['id'];dest.mkdir(parents=True,exist_ok=True)
        (dest/'reserva.json').write_text(json.dumps({'publish':False,'scope':scope,'attempt':attempt,'entry':state['attempts'].get(attempt),'ledger_commit':revision},indent=2))

def registered_sources(report,reviews,root,fetch):
    rows={r['necessidade_id']:r for r in report['cobertura']}
    sources={};audit=[]
    for n in report['triagem']:
        i=n['id'];row=rows[i]
        if n.get('necessidade')!='lacuna_explicativa' or row.get('estado')!='LACUNA_PENDENTE' or row.get('bloqueio_factual'):continue
        matches=[]
        for k,v in PA.POLICY['external_candidates'].items():
            try:PA.exigir_acao_canonica(k,n['mostrar'])
            except ValueError:continue
            if v.get('review_folder'):matches.append(k)
        rev=reviews.get(i)
        if not matches or not rev:
            audit.append({'id':i,'status':'SEM_ACAO_REGISTRADA' if not matches else 'SEM_REVISAO_ATUAL','matches':matches})
            continue
        # Validate current scope before any private asset download.
        if any(rev.get(k)!=v for k,v in {'necessidade_id':i,'acao':n['mostrar'],'fatos':n['fatos'],'lacuna':n['lacuna'],'midia_adequada':False,'publicar':False,'direitos_aprovados':False}.items()) or rev.get('origem') not in ('CURADORIA_HUMANA','INSPECAO_ASSISTIDA_PRIVADA') or not rev.get('revisao_id') or not isinstance(rev.get('justificativa'),str) or len(rev['justificativa'].strip())<20 or any(k in rev for k in ('renderer','local_source','sha256')):
            audit.append({'id':i,'status':'REVISAO_DIVERGENTE'});continue
        if rev.get('motivo_lacuna')=='BUSCA_SEM_REGISTRO_ADEQUADO':
            from src.v4.formatos import cobertura_documental as C
            ev=C.evidencia_lacuna(n,row)
            if not ev['revisoes_negativas'] or not ev['consultas_executadas']:
                audit.append({'id':i,'status':'SEM_BUSCA_REVISADA'});continue
        elif rev.get('motivo_lacuna')!='IMPOSSIVEL_FILMAR':
            audit.append({'id':i,'status':'MOTIVO_INVALIDO'});continue
        for k in matches:
            if k in sources:continue
            v=PA.POLICY['external_candidates'][k]
            try:sources[k]=str(fetch(v['review_folder'],'portrait.mp4',v['reference_sha256'],root/'complementos'/k))
            except (ValueError,RuntimeError,OSError,AssertionError,subprocess.SubprocessError) as exc:audit.append({'id':i,'status':'RESTAURACAO_FALHOU','renderer':k,'error':type(exc).__name__})
    return sources,audit

def reusar_registrados_autonomo(report,packets,root,fetch,*,review=None):
    """Use the existing clean, rights-bound E314 library before new geometry.
    The exact registered action is only a search filter; the current factual
    and artistic review of decoded pixels must pass independently.
    Never give credit to metadata or turn provider failure into a negative.
    """
    import hashlib
    from scripts.complemento_autonomo_e405 import obligations,review_pixels,accounted_ask
    from src.v4.formatos import ponte_animacao_editorial as B
    from src.v4.formatos import fiscal_progressao as FP
    review=review or (lambda n,u,p,f:review_pixels(n,u,p,f,accounted_ask))
    result=dict(packets);audit=[]
    used={p.get('sha256') for p in packets.values()}
    rows={r['necessidade_id']:r for r in report['cobertura']}
    for n,u,_ in obligations(report,result):
        i=n['id'];row=rows[i]
        for key,entry in sorted(PA.POLICY['external_candidates'].items()):
            if not entry.get('review_folder') or entry.get('reference_sha256') in used:
                continue
            try:PA.exigir_acao_canonica(key,n['mostrar'])
            except ValueError:continue
            dest=Path(root)/'complementos-registrados'/i/key
            dest.mkdir(parents=True,exist_ok=True)
            try:
                video=E.source_path(str(fetch(entry['review_folder'],'portrait.mp4',entry['reference_sha256'],dest)))
                proof=B.verificar(key,video)
                if proof.get('fps')!=30:raise ValueError('E406-REGISTRADO-FPS')
                motion=FP.diagnosticar_nativo(video,proof['duration_s'])
                if motion.get('status')=='REVISAR_CENA_QUASE_ESTATICA':raise ValueError('E406-REGISTRADO-QUASE-ESTATICO')
            except (ValueError,RuntimeError,OSError,KeyError,AssertionError,subprocess.SubprocessError) as exc:
                audit.append({'id':i,'renderer':key,'status':'ATIVO_INDISPONIVEL_OU_INVALIDO','reason':str(exc)[:180]})
                continue
            # This uses the existing accounted visual reviewer. A transient
            # provider error propagates, instead of falling through to generation.
            r=review(n,u,video,proof['frames'])
            (dest/'revisao-atual.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
            from scripts.complemento_autonomo_e405 import RULES,ART_REVIEW_VERSION
            if (r.get('status')!='PASS' or r.get('publish') is not False or
                r.get('review_version')!=ART_REVIEW_VERSION or r.get('sha256')!=proof['sha256'] or
                r.get('need_id')!=i or r.get('fact')!=u['text'] or r.get('source')!=u['source'] or
                set(r.get('rules',{}))!=set(RULES) or any(v!='PASS' for v in r['rules'].values()) or
                not isinstance(r.get('observation'),str) or len(r['observation'].strip())<40):
                audit.append({'id':i,'renderer':key,'status':'REVISAO_ARTISTICA_NAO_APROVADA'})
                continue
            packet={'publicar':False,'direitos_aprovados':False,'origem':'INSPECAO_ASSISTIDA_PRIVADA',
                    'necessidade_id':i,'fatos':n['fatos'],'acao':n['mostrar'],'lacuna':n['lacuna'],
                    'midia_adequada':False,'motivo_lacuna':'IMPOSSIVEL_FILMAR',
                    'revisao_id':hashlib.sha256(json.dumps(r,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
                    'justificativa':r['observation'],'renderer':key,'sha256':proof['sha256'],
                    'referencia':proof['source'],'local_source':str(video),'art_review':r}
            try:E.entrega(n,row,packet,canonical=True)
            except (ValueError,KeyError,TypeError,OSError,RuntimeError) as exc:
                audit.append({'id':i,'renderer':key,'status':'PONTE_RECUSOU','reason':str(exc)[:180]});continue
            result[i]=packet;used.add(proof['sha256'])
            audit.append({'id':i,'renderer':key,'status':'REUSO_REGISTRADO_VERIFICADO','sha256':proof['sha256']})
            break
    return result,audit


def animation_leads(report,packets,search):
    """Discover existing explanatory clips before requesting new geometry.
    This metadata lane is separate from literal footage and cannot earn coverage.
    One shared query cache per operation; a provider error stops this pass.
    """
    from src.v4.acervo_v4 import _candidato_documental
    from src.v3.biblioteca import classificar_licenca
    rows={r['necessidade_id']:r for r in report['cobertura']}
    cache={};blocked=False;audit=[]
    for n in report['triagem']:
        i=n['id']
        if n.get('necessidade')!='lacuna_explicativa' or rows[i]['estado']!='LACUNA_PENDENTE' or i in packets:continue
        q=n.get('pesquisa') or {}
        queries=list(dict.fromkeys(x.strip() for x in q.get('consultas_en',[]) if isinstance(x,str) and 2<=len(x.strip())<=120))
        if not queries:queries=[' '.join((n['sujeito'],n['mostrar']))[:120]]
        # Search terms are hypotheses, not semantic review. Two distinct initial
        # queries are a batch, not a cumulative quota or permission to synthesize.
        from src.v4.formatos.github_animation_e423 import discover
        leads={x['source_id']:x for x in discover(n)};attempted=[];error=None
        expanded=[]
        for base in queries[:2]:
            expanded.append(base if re.search(r'\banimation\b',base,re.I) else base+' animation')
            expanded.append(base+' simulation' if not re.search(r'\bsimulation\b',base,re.I) else base)
        for query in list(dict.fromkeys(expanded))[:4]:
            if query not in cache:
                if blocked:break
                try:cache[query]=search(query)
                except Exception as exc:
                    blocked=True;error=type(exc).__name__;break
            attempted.append(query)
            for raw in cache[query]:
                if not isinstance(raw,dict):continue
                label=' '.join(str(raw.get(k) or '') for k in ('titulo','descricao','descricao_integral','categories','source_title'))
                if not re.search(r'\b(animat(?:ion|ed|ing)|simulation|cgi|computer.generated|3d render(?:ing)?)\b',label,re.I):continue
                c=_candidato_documental(raw,'commons_video','video')
                if not c or c['direitos']!='DECLARACAO_INDIVIDUAL_PENDENTE_AUDITORIA' or not c.get('source_id'):continue
                lic=classificar_licenca(c)
                if lic['uso_comercial']!='sim' or not c['credito'] or 'autor desconhecido' in c['credito'].casefold() or c.get('restricoes'):continue
                u=urlsplit(c['url']);master=urlsplit(c.get('url_master') or c['url'])
                if any(x.scheme!='https' or x.hostname!='upload.wikimedia.org' or x.username or x.password or x.port not in (None,443) for x in (u,master)):continue
                if lic['licenca'] not in ('CC0','domínio público','CC BY'):continue
                leads[c['source_id']]={**c,'natureza_preliminar':'REPRESENTACAO_DECLARADA',
                    'estado':'PISTA_ANIMACAO_NAO_INSPECIONADA','revisao_direitos':lic,
                    'exige_revisao_adaptacao':True,'literal_identity':False,'autor_integral':raw.get('autor_integral')}
        status=('REVISAR_ANIMACAO_EXISTENTE' if leads else
                'BUSCA_INTERROMPIDA' if blocked else 'AMPLIAR_BUSCA_OU_REVISAR_ATIVO_EXISTENTE')
        audit.append({'id':i,'fatos':n['fatos'],'acao':n['mostrar'],'status':status,
            'consultas':attempted,'candidatos':list(leads.values()),'erro':error,
            'publicar':False,'credita_cobertura':False,'autoriza_geometria':False})
    return audit

def commons_animation_search(query,*,transport=None):
    from src import midia
    kw={'transport':transport} if transport is not None else {}
    from src.v4.formatos.animacoes_catalogo_e424 import titles
    exact=titles(query)
    selected=midia.candidatos_arquivo(query,estrito=True,preferir_vertical=True,explicativo=True,titulos=exact,**kw) if exact else []
    general=midia.candidatos_arquivo(query,estrito=True,preferir_vertical=True,explicativo=True,**kw)
    return list({r['source_id']:r for r in [*general,*selected]}.values())

def prepare(report,operation,root,*,map_producer,fetch,animation_search=None,geography_resolver=None,geo_temporal=None):
    case=report['case'];cid=case['id']
    if report.get('publish') is not False or operation.get('publish') is not False or operation.get('case_id')!=cid or operation.get('authorization',{}).get('mode')!='private_validation':
        raise ValueError('E405-ENTREGAS-ESCOPO')
    rows={r['necessidade_id']:r for r in report['cobertura']};needs={n['id']:n for n in report['triagem']}
    if len(rows)!=len(report['cobertura']) or len(needs)!=len(report['triagem']) or set(rows)!=set(needs):raise ValueError('E405-ENTREGAS-IDS')
    specs=case.get('atlas_reviews') or []
    if len({m['need_id'] for m in specs})!=len(specs) or any(m['need_id'] not in needs for m in specs):raise ValueError('E405-ATLAS-IDS')
    spec={m['need_id']:m for m in specs}
    from src.v4.formatos import geo_temporal_intake_e448 as GT
    geo_temporal=GT.load_envelopes(root,cid) if geo_temporal is None else geo_temporal
    if not isinstance(geo_temporal,dict) or any(i not in needs for i in geo_temporal):raise ValueError('E448-INDEX-NEEDS')
    atlas={};audit=[]
    for i,n in needs.items():
        if rows[i]['estado']!='DELEGAR_ATLAS' or rows[i].get('bloqueio_factual'):continue
        from src.v4.formatos.direcao_visual_e422 import propagation_requirement,PROPAGATION_ERROR,PROPAGATION_ROUTE
        if i in geo_temporal:
            try:
                shot=GT.admit(n,rows[i],case,geo_temporal[i])
                atlas[i]=geo_temporal[i]
                audit.append({'id':i,'status':'E448_TEMPORAL_PRIVATE_CANDIDATE','sha256':shot['animation_proof']['sha256'],
                              'coverage_credit':False,'visual_approval':'PENDING'})
            except (ValueError,KeyError,TypeError,OSError,RuntimeError,subprocess.SubprocessError) as exc:
                audit.append({'id':i,'status':'ATLAS_BLOQUEADO','reason':'E448-TEMPORAL-NAO-VALIDADO',
                              'error':str(exc)[:200],'next':PROPAGATION_ROUTE,'coverage_credit':False})
            continue
        if GT.needs_temporal(n,case):
            audit.append({'id':i,'status':'ATLAS_BLOQUEADO','reason':PROPAGATION_ERROR,
                          'required':'PROPAGATION','next':PROPAGATION_ROUTE,'coverage_credit':False})
            continue
        try:
            m=spec.get(i)
            if m is None and geography_resolver is not None:m=geography_resolver(n,case,root)
            if m is None:audit.append({'id':i,'status':'SEM_GEOGRAFIA_REVISADA'});continue
            m=review_scope(n,m,cid)
            from src.v4.formatos.escala_cartografica_e409 import detalhe
            m=detalhe(m)
            atlas[i]=map_producer(n,m,root,operation)
            audit.append({'id':i,'status':'COMPROVANTE_GERADO'})
        except (ValueError,RuntimeError,OSError,AssertionError,KeyError,TypeError,subprocess.SubprocessError) as exc:
            audit.append({'id':i,'status':'ATLAS_BLOQUEADO','reason':str(exc)[:200]})
    reviews=case.get('revisoes_complemento') or {}
    sources,ar=registered_sources(report,reviews,root,fetch)
    packets,decision=E.selecionar_registrados(report,reviews,sources)
    leads=animation_leads(report,packets,animation_search) if animation_search is not None else []
    return {'atlas':atlas,'complementos_revisados':list(packets.values())},{'publish':False,'descoberta_animacoes_prontas':leads,'case_id':cid,'atlas':audit,'restauracao_complementos':ar,'complementos':decision,'visual_approval':'PENDING','render_authorized':False}

def main():
    from scripts.operacao_integral_e405 import select
    from scripts.qa_e4024_mixed import acquire
    from scripts.qa_clean_compositor_e4022 import gh,COFRE
    root=Path(sys.argv[1]);target=root/'entregas_verificadas.json'
    previous=json.loads(target.read_text()) if os.getenv('CORINGA_E405_RECUPERACAO')=='r1' and target.is_file() else {}
    target.unlink(missing_ok=True)
    op=json.loads((root/'operacao.json').read_text());report=json.loads((root/'revisao.json').read_text())
    # Rebind exact registered spec and case, not arbitrary workflow input.
    chosen=select(op['case_id'],mode='private_validation')
    if op['spec_sha256']!=chosen['spec_sha256']:raise ValueError('E405-ENTREGAS-SPEC')
    from src.v4.formatos.asset_first_e405 import validar_derivacao
    original=next(c for c in json.loads(Path(chosen['spec']).read_text())['cases'] if c['id']==op['case_id'])
    validar_derivacao(original,report)
    # E406: merge the planner-derived explanatory obligations (re-derived and
    # checked against the brief; revisao.json itself stays unchanged).
    from src.v4.formatos import narrativa_evidencia_e406 as NE
    report=NE.aplicar_derivados(report,NE.ler_derivados(root))
    if gh('api','repos/'+COFRE,'--jq','.private and (.id == 1454059520)')!='true':raise ValueError('E405-ENTREGAS-COFRE')
    map_producer=reserved_map
    if (root/'retomada-integral.json').is_file():
        from scripts.retomar_integral_e405 import restore_map
        map_producer=restore_map
    preserved='--preservado' in sys.argv[2:]
    if preserved:
        from src.v4.formatos import ponte_mapa_atlas as B
        def map_producer(n,m,root,operation):
            p=Path('stage_atlas/e405-integral')/m['case_id']/n['id']
            clip=p/'mapa.mp4';proof=p/'comprovante_atlas.json';planning=p/'planejamento.json'
            if not (clip.is_file() and proof.is_file() and planning.is_file()) or json.loads(planning.read_text()).get('review')!=m:raise ValueError('E406-REPLAY-ATLAS-ESCOPO')
            prior={'necessidade_id':n['id'],'fatos':n['fatos'],'mostrar':n['mostrar'],'origem':'CURADORIA_GEOGRAFICA_VERIFICADA','local_source':str(clip),'atlas_proof':str(proof),'expected_sha256':B.sha256(clip)}
            if B.validar_comprovante(prior):raise ValueError('E406-REPLAY-ATLAS-AUSENTE')
            return prior
    if previous and not preserved:
        from src.v4.formatos import ponte_mapa_atlas as B
        original_producer=map_producer
        def map_producer(n,m,root,operation):
            prior=(previous.get('atlas') or {}).get(n['id'])
            if prior and not m.get('facility_detail') and prior.get('fatos')==n['fatos'] and prior.get('mostrar')==n['mostrar'] and prior.get('necessidade_id')==n['id'] and not B.validar_comprovante(prior):
                return prior
            return original_producer(n,m,root,operation)
    if not preserved:
        # E407: an ATLAS clip already rendered for the IDENTICAL reviewed
        # geography (restored from the resumed run) is reused after the same
        # proof validation; any change in the review renders it again.
        from src.v4.formatos import ponte_mapa_atlas as B
        fresh_producer=map_producer
        def map_producer(n,m,root,operation):
            p=Path('stage_atlas/e405-integral')/m['case_id']/n['id']
            clip=p/'mapa.mp4';proof=p/'comprovante_atlas.json';planning=p/'planejamento.json'
            try:
                if clip.is_file() and proof.is_file() and planning.is_file() and json.loads(planning.read_text()).get('review')==m:
                    prior={'necessidade_id':n['id'],'fatos':n['fatos'],'mostrar':n['mostrar'],'origem':'CURADORIA_GEOGRAFICA_VERIFICADA','local_source':str(clip),'atlas_proof':str(proof),'expected_sha256':B.sha256(clip)}
                    if not B.validar_comprovante(prior):
                        print('E407 ATLAS REUTILIZADO',n['id'],flush=True)
                        return prior
            except (ValueError,OSError):pass
            return fresh_producer(n,m,root,operation)
    geography_resolver=None
    if '--autonomo' in sys.argv[2:] and not preserved and not (root/'retomada-integral.json').is_file():
        from src.v4.formatos.geografia_documental_e406 import resolve
        vf=root/'verificacao-factual.json'
        if vf.is_file():
            verification=json.loads(vf.read_text())
            geography_resolver=lambda n,c,r:resolve(n,c,r,verification)
    from scripts.geo_temporal_handoff_e449 import prepare as temporal_handoff
    temporal_handoff(root,report)
    if (root/'geo-temporal-requests-e448.json').is_file():
        from scripts.geo_temporal_catalog_e448 import process_requests
        process_requests(root,report['case'],network=('--autonomo' in sys.argv[2:] and not preserved))
    deliveries,audit=prepare(report,op,root,map_producer=map_producer,fetch=acquire,animation_search=None if '--autonomo' in sys.argv[2:] else commons_animation_search,geography_resolver=geography_resolver)
    if '--autonomo' in sys.argv[2:]:
        from scripts.complemento_autonomo_e405 import produce,revalidar_arte_reutilizada
        packets={p['necessidade_id']:p for p in deliveries['complementos_revisados']}
        rows={r['necessidade_id']:r for r in report['cobertura']}
        needs={n['id']:n for n in report['triagem']}
        # E406: reviewed natives of the resumed run are reused, never regenerated.
        from src.v4 import reuso_nativos_e406 as NR
        reuso=NR.ler(root)
        reutilizados=NR.registrar(reuso) if reuso else []
        for p in [*reutilizados,*previous.get('complementos_revisados',[])]:
            if PA.quarantined(p.get('renderer'),p.get('sha256')):continue
            i=p.get('necessidade_id')
            if i in packets or i not in needs or rows[i].get('bloqueio_factual'):continue
            try:E.entrega(needs[i],rows[i],p,canonical=True)
            except (ValueError,KeyError,TypeError,OSError,RuntimeError):continue
            packets[i]=p;deliveries['complementos_revisados'].append(p)
        packets,art_audit=revalidar_arte_reutilizada(report,packets,root)
        audit['revisao_artistica_reuso']=art_audit
        packets,registered_audit=reusar_registrados_autonomo(report,packets,root,acquire)
        audit['reuso_registrado_autonomo']=registered_audit
        # Preserved-material comparison remains strictly without external
        # acquisition. Normal production uses the existing acquisition ledger.
        if '--preservado' not in sys.argv[2:]:
            from scripts.animacoes_externas_e406 import reserved
            packets,external_audit=reserved(report,packets,root,op)
            audit['animacoes_externas']=external_audit
        else:audit['animacoes_externas']={'status':'SEM_REDE_REPLAY'}
        deliveries['complementos_revisados']=list(packets.values())
        if PA.native_generation_allowed():
            added,native_audit=produce(report,packets,root)
            deliveries['complementos_revisados'].extend(added.values());audit['complementos_autonomos']=native_audit
        else:
            audit['complementos_autonomos']={'status':'E422_EXTERNAL_FIRST_NO_LEGACY_FALLBACK','publish':False}
    (root/'roteamento-entregas.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))
    target.write_text(json.dumps(deliveries,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
