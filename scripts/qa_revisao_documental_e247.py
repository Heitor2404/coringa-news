"""E247 private pilot, reuse E246 acquisition and E238-E244 video observations."""
import hashlib,sys,os,json
from pathlib import Path
from PIL import Image,ImageDraw
from scripts import qa_pesquisa_documental_e246 as Q
from scripts import qa_documentario_geografia_e219 as E
from src.v4.formatos import diretor_visual_e202 as D,direcao_eventos as DE,revisao_documental as R
from src.v3.biblioteca import restaurar_catalogo
from src.v4.aquisicao_documental import Transporte
from src.v4 import politica_aquisicao as PA
from src.v4 import evidencia_contexto_e407 as CTX

def CTX_STOCK(c):
    """E407: platform stock with its own valid receipt (context only)."""
    from src.v4 import fontes_stock_e407 as FS
    return c.get('fonte') in ('pexels_video','pixabay_video') and FS.recibo_valido(c)

def main():
    from scripts.orcamento_documental_e405 import executar
    return executar(sys.argv,_main)

def modo_contabilizacao_integral(integral,replay,env):
    # A private local-only semantic review is also subject to the same
    # accounting policy, not the historical numeric budget.
    return integral and env.get('CORINGA_E405_CANONICAL')=='1' and env.get('CORINGA_SEM_COTA_DOCUMENTAL')=='1' and not replay

def validar_brief_antes_da_rede(case):
    if case.get('editorial_asset_first'):
        from src.v4.formatos import asset_first_e405 as _AF,roteiro_elastico_e406 as _RL
        u=_AF.units(case);_AF.dependencias(case,u);_RL.validar(case)
    return True

def _main(t):
    spec=E.read(sys.argv[1]);out=Path(sys.argv[2]);caseid=sys.argv[3]
    if spec.get('publish') is not False:raise ValueError('PRIVATE_ONLY')
    case=next(c for c in spec['cases'] if c['id']==caseid)
    # E407: structural brief contracts are checked BEFORE any network or vision
    # (run 48448832832 lost 21 min of acquisition to a reserve-sentence error).
    validar_brief_antes_da_rede(case)
    out.mkdir(parents=True,exist_ok=True);assets=out/'originais';assets.mkdir(exist_ok=True)
    progressive='--progressiva' in sys.argv[4:]
    somente_acervo='--somente-acervo' in sys.argv[4:]
    replay='--replay-privado' in sys.argv[4:] or somente_acervo
    revisar_acervo='--revisar-acervo' in sys.argv[4:]
    preview_pending='--pretriagem-pendente' in sys.argv[4:]
    if preview_pending and (not progressive or replay or revisar_acervo):raise ValueError('E275-PRETRIAGEM-ESCOPO')
    preview_report=[]
    review_previews='--revisar-previas' in sys.argv[4:]
    if review_previews and not preview_pending:raise ValueError('E278.1-PRETRIAGEM')
    chain_previews='--encadear-previas' in sys.argv[4:]
    if chain_previews and not review_previews:raise ValueError('E279-REVISAO-PREVIAS')
    preview_observations=[];preview_review_status=[];preview_vision=0;chain_status=[];replanejamento=[]
    if revisar_acervo and (not progressive or replay):raise ValueError('E264-REVISAO-LOCAL')
    if replay and not progressive:raise ValueError('E259-PROGRESSIVA')
    tri=D.triagem_documental(case['necessidades'],case['fatos'],progressivo=progressive)
    if any(n['evidencia_visual']=='movimento' for n in tri):Q.verificar_dependencias_video()
    lib,rest=restaurar_catalogo(db=out/'biblioteca.sqlite3',armazem=out/'biblioteca')
    from src.v4.formatos import reuso_documental as RE
    raw_needs={n['id']:n for n in case['necessidades']}
    for n in tri:
        n['candidatos_historicos']=RE.historicos({**n,'candidatos_historicos':raw_needs[n['id']].get('candidatos_historicos') or []})
    from src.v3 import pacote_biblioteca as PB
    pack=os.getenv('CORINGA_PACOTE_PRIVADO')
    discovery=os.getenv('CORINGA_CHECKPOINTS_DESCOBERTOS')
    if discovery and progressive:
        packet=json.loads(Path(discovery).read_text())
        if packet.get('publicar') is not False or packet.get('direitos_aprovados') is not False:raise ValueError('E259-CHECKPOINT-PRIVADO')
        pack=os.pathsep.join(([pack] if pack else [])+packet['pacotes']) or None
    if replay and not pack and not somente_acervo:raise ValueError('E259-PACOTE')
    # E405 4ª rodada (Tarefa B): originals and completed reviews persisted
    # DURING a previous interrupted acquisition are restored (SHA-verified)
    # before anything else and enter through the existing package restore.
    from src.v4 import aquisicao_dirigida_e405 as AQ
    persist_aq=None;retomada_aq=None
    if progressive and not replay and '--integral' in sys.argv[4:] and os.getenv('CORINGA_E405_CANONICAL')=='1':
        transport_aq=AQ.transporte_de_ambiente()
        if transport_aq is not None:
            persist_aq=AQ.PersistenciaAquisicao(transport_aq,out,raiz=Path(os.getenv('CORINGA_E405_OBJETOS_RAIZ') or out),limites=[out],assincrono=True)
            retomada_aq=persist_aq.restaurar()
            if retomada_aq['pacotes']:
                pack=os.pathsep.join(([pack] if pack else [])+retomada_aq['pacotes'])
            print('E405 AQUISICAO RETOMADA',caseid,'pacotes',len(retomada_aq['pacotes']),'concluidas',len(retomada_aq['progresso']['concluidas']),flush=True)
    if pack:
        reports_restore=[]
        for directory in pack.split(os.pathsep):
            lib.fechar()
            lib,rest=PB.restaurar(directory,db=out/'biblioteca.sqlite3',armazem=out/'biblioteca',restaurar_analises_privadas=progressive)
            reports_restore.append(rest)
        if len(reports_restore)>1:
            rest={'pacotes':reports_restore,'originais_restaurados':sum(x['originais_restaurados'] for x in reports_restore),
                  'analises_restauradas':sum(x.get('analises_restauradas',0) for x in reports_restore),'direitos_aprovados':False}
    integral='--integral' in sys.argv[4:]
    qualidade='--qualidade' in sys.argv[4:]
    if integral or qualidade:
        for n in tri:
            n['exigir_evidencia_direta']=True
            n['exigir_legibilidade']=True
    if integral and not replay:
        for n in tri:n['preferir_imersao_vertical']=True
    # Transport is allocated by the shared budget wrapper before acquisition.
    adaptive='--adaptativa' in sys.argv[4:] or progressive
    multi='--multicenas' in sys.argv[4:]
    if multi and not adaptive:raise ValueError('E253-ADAPTATIVA')
    if integral and not multi:raise ValueError('E254-MULTICENAS')
    livre=modo_contabilizacao_integral(integral,replay,os.environ)
    budget=0 if replay or '--visao-zero' in sys.argv[4:] else float('inf') if livre else min(20,len(tri)+2) if integral else 4 if multi else 2
    if os.getenv('CORINGA_LIMITE_VISAO_DOCUMENTAL') is not None:
        limite=int(os.environ['CORINGA_LIMITE_VISAO_DOCUMENTAL'])
        if not 0<=limite<=budget:raise ValueError('E264-COTA-DOCUMENTAL')
        budget=limite
    if revisar_acervo and not livre:
        limite=int(os.getenv('CORINGA_LIMITE_REVISAO_LOCAL',str(budget)))
        if not 1<=limite<=budget:raise ValueError('E264-COTA-LOCAL')
        budget=limite
    if case.get('visao_esgotada') is True:
        budget = 0
    autorizacao=os.getenv('CORINGA_AUTORIZACAO_VISAO')
    if os.getenv('CORINGA_E405_CANONICAL')=='1' and not replay and not autorizacao:
        raise ValueError('E405-VISAO-LIVRO-OBRIGATORIO')
    if autorizacao and not replay and budget>0:
        from src.v4 import orcamento_visao as OV
        balance=OV.saldo(autorizacao);cap=balance['max_operacoes_por_chamada']
        if type(cap) is not int or cap<1:raise ValueError('E405-VISAO-TETO')
        os.environ['CORINGA_VISAO_MAX_TENTATIVAS']=str(cap)
        if livre:
            if balance.get('politica')!='CONTABILIZACAO_SEM_COTA':raise ValueError('E405-VISAO-POLITICA')
        else:budget=min(budget,max(0,balance['saldo_logico']),max(0,balance['saldo_operacoes']//cap))
    from src.v4.pretriagem_documental import reservar_encadeamento
    # An integral production uses the already validated preview path when
    # there is surplus for both observation and formal review. Explicit
    # preview-only modes and archive replay retain their original behavior.
    # Canonical accounting-only flow reviews authenticated original bytes once.
    # Do not force the old thumbnail+master double review for ordinary stills.
    auto_chain = integral and progressive and not livre and not (replay or revisar_acervo or preview_pending)
    chain_candidates=({n['id'] for n in tri if n['necessidade']=='registro' and n['evidencia_visual']=='estatica' and n.get('representacao_documentada') is not True} if budget>0 else set()) if livre else reservar_encadeamento(tri,budget)
    if auto_chain and budget>0 and chain_candidates:
        preview_pending = review_previews = chain_previews = True
    total_budget=budget
    reserved=chain_candidates if chain_previews else set()
    # The normal review path cannot spend the calls reserved for preview +
    # formal inspection. Cache-only processing for those needs stays enabled.
    budget-=2*len(reserved)
    from src.v4.pretriagem_documental import reserva_rede_encadeamento
    global_http,global_bytes=t.max_http,t.max_bytes
    hold_http,hold_bytes=(0,0) if livre else reserva_rede_encadeamento(global_http,global_bytes,len(reserved))
    t.max_http-=hold_http;t.max_bytes-=hold_bytes
    import time
    from collections import defaultdict as _dd
    tempos_e407=_dd(float)
    format_repairs=set();telemetry=[];calls=0;boards=[];results=[];acquired={};window_history={};saved_ids=set();cache_hits=0;reuse_ids=[];deferred_angles=[];checkpoint_rows=[];seen_bytes=set();reuses=0;aggregate=None;used_pages=set();used_sha=set();video_reservations={}
    from src.v4.descoberta_compartilhada_e405 import Discovery,editorial_diagnostic,seed_for
    discovery=Discovery(diretor=os.getenv('CORINGA_E405_CANONICAL')=='1') if livre and integral and progressive else None
    catalog_report=None
    provider_failures=0;provider_stopped=False
    # P09: provider stop decided by failure category, not by any "429" text.
    from src.v4 import provedores_e405 as PV
    provider_route=PV.Rota(max_consecutivas=3)
    def fresh_ok():
        return not livre or (not provider_stopped and (t.deadline is None or t.clock()<t.deadline))
    def ask(prompt,images):
        _t0=time.monotonic()
        try:return _ask(prompt,images)
        finally:tempos_e407['visao_s']+=time.monotonic()-_t0
    def _ask(prompt,images):
        nonlocal calls,provider_failures,provider_stopped
        if not fresh_ok():raise RuntimeError('E405-PARADA-PROVEDOR-OU-TEMPO')
        if livre:
            from src import caixa
            if caixa.faturamento('gemini')!='cota':raise RuntimeError('E405-PROVEDOR-NAO-GRATUITO')
        if calls>=budget:raise RuntimeError('E247-ORCAMENTO-VISAO')
        ticket=None
        if autorizacao:
            from src.v4 import orcamento_visao as OV
            try:ticket=OV.reservar(autorizacao,os.getenv('CORINGA_FINALIDADE_VISAO') or 'geral',limite_finalidade=int(os.environ['CORINGA_LIMITE_FINALIDADE_VISAO']) if os.getenv('CORINGA_LIMITE_FINALIDADE_VISAO') else None)
            except OV.SaldoEsgotado as e:
                if livre:provider_stopped=True
                raise RuntimeError('E247-ORCAMENTO-VISAO '+str(e)[:80])
        calls+=1
        from src import gemini
        rows=telemetry if progressive or ticket else []
        before=len(rows)
        try:
            out=gemini.json_visao(prompt,images,leve=True,telemetria=rows)
        except Exception as e:
            if livre:
                provider_failures+=1
                provider_route.falhou(e,etapa='visao')
                if not provider_route.ativa:provider_stopped=True
            if ticket:OV.liquidar(autorizacao,ticket['id'],operacoes=max(1,len(rows)-before),ok=False,motivo=type(e).__name__)
            raise
        provider_failures=0;provider_route.sucesso()
        if ticket:
            new_rows=rows[before:]
            OV.liquidar(autorizacao,ticket['id'],operacoes=max(1,len(new_rows)),ok=True,
                        tokens=sum(((r.get('tokens') or {}).get('total_token_count') or 0) for r in new_rows))
        return out
    from src.v4.formatos import ponte_cobertura_filme as PF,filme_editorial as FE,reserva_janelas_e313 as RJ
    story_order={nid:i for i,nid in enumerate(nid for ch in case.get('chapters',[]) for nid in ch['needs'])}
    def cache_documental(n):
        from src import gemini
        scope={'contrato':'E258.v1','sujeito':n.get('sujeito'),'mostrar':n['mostrar'],'fatos':n['fatos'],'id':n['id'],
            'evidencia':n['evidencia_visual'],'direta':n.get('exigir_evidencia_direta',False),
            'legibilidade':n.get('exigir_legibilidade',False),'modelos':list(gemini.MODELOS_LEVES)}
        if n.get('representacao_documentada') is True:scope['representacao_documentada']='E405.v1'
        return 'documental:'+hashlib.sha256(json.dumps(scope,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    def inspect(c,n,*,cache_only=False):
        nonlocal reuses,cache_hits
        c['revisao_adicional_possivel']=False
        if not fresh_ok():cache_only=True
        if cache_only and c.get('fonte')!='biblioteca_v3':return {'estado':'ORCAMENTO','motivo':'CACHE_ONLY_SEM_REDE'}
        if (replay or revisar_acervo) and c.get('fonte')!='biblioteca_v3':return {'estado':'ORCAMENTO','motivo':'REPLAY_SEM_REDE'}
        if calls>=budget and not (progressive and c.get('fonte')=='biblioteca_v3'):return {'estado':'ORCAMENTO','motivo':'VISAO_ESGOTADA'}
        if integral and c.get('tipo')!='video' and c.get('pagina') in used_pages:return {'estado':'INSUFICIENTE','motivo':'FONTE_JA_SELECIONADA_NO_FILME'}
        if not CTX_STOCK(c) and c.get('fonte') not in ('nasa','nasa_video','archive_video','usgs_pagina','nps_gallery','biblioteca_v3') and (c.get('direitos')!='DECLARACAO_INDIVIDUAL_PENDENTE_AUDITORIA' or not list(Q.variants(c))):
            return {'estado':'INSUFICIENTE','motivo':'PROCEDENCIA_OU_VARIANTE_PENDENTE'}
        try:
            if c.get('fonte')=='biblioteca_v3':
                meta,im,p=RE.amostra(lib,c,probe=E.probe,frame=E.frame);reuses+=1
            else:
                identity=(c.get('fonte'),c.get('source_id') or c.get('url'))
                if progressive and identity in acquired:
                    meta,im,p,receipt=acquired[identity];im=im.copy();c.update(receipt);reuses+=1
                else:
                    _t0=time.monotonic()
                    try:meta,im,p=Q.sample(c,assets,t,progressivo=progressive,min_video_px=FE.MIN_VIDEO_COMPOSITION_PX if integral else 360,necessidade=n)
                    finally:tempos_e407['download_s']+=time.monotonic()-_t0
                    if progressive:acquired[identity]=(meta,im.copy(),p,{k:c[k] for k in ('recibo_nasa','recibo_archive','recibo_cientifico','recibo_usgs','recibo_nps','licenca','credito') if k in c})
        except Exception as e:return {'estado':'FALHA_AQUISICAO','motivo':str(e)[:200],'categoria_falha':PV.classificar(e),'falha_tecnica':True}
        c['aquisicao']=meta
        from src.v3.pacote_biblioteca import sha as file_sha
        if file_sha(p)!=meta['sha256']:raise ValueError('E247-SHA')
        c['local_source']=str(p)
        if integral and c['tipo']=='video' and min(meta['width'],meta['height'])<FE.MIN_VIDEO_COMPOSITION_PX:
            return {'estado':'INSUFICIENTE','motivo':'QUALIDADE_INSUFICIENTE_PARA_COMPOSICAO',
                    'pixels':[meta['width'],meta['height']],'minimo':FE.MIN_VIDEO_COMPOSITION_PX}
        if integral and c.get('tipo')!='video' and meta['sha256'] in used_sha:return {'estado':'INSUFICIENTE','motivo':'BYTES_JA_SELECIONADOS_NO_FILME'}
        if adaptive and not progressive:
            key=(n['id'],meta['sha256'])
            if key in seen_bytes:return {'estado':'INSUFICIENTE','motivo':'BYTES_JA_INSPECIONADOS'}
            seen_bytes.add(key)
        m={'id':c.get('source_id') or meta['sha256'],'expected_sha256':meta['sha256'],
           'width':meta['width'],'height':meta['height'],'duration_s':meta['duration_s'],
           'local_source':str(p)}
        if c.get('tipo')=='video' or meta.get('duration_s'):
            # Declared metadata (title/description/shot list) feeds the local
            # temporal scan as ranking hints only; never as proof of the action.
            m['metadados_texto']='\n'.join(str(c.get(k) or '') for k in ('titulo','descricao','desc') if c.get(k))[:4000]
            m['termos_necessidade']=[n.get('mostrar') or '',*((n.get('pesquisa') or {}).get('consultas_en') or [])]
        cache_key=None;cached=None
        if progressive:
            cache_key=cache_documental(n)
            cached=lib.analise(meta['sha256'],cache_key)
            if c.get('fonte')=='biblioteca_v3':
                # Restore declared attribution from the original receipt, not commercial approval.
                recs=[json.loads(r[0]) for r in lib.con.execute("SELECT conteudo FROM analises WHERE sha256=? AND tipo LIKE 'documental:recibo:%'",(meta['sha256'],))]
                for rec in recs:
                    if rec.get('publicar') is False and rec.get('direitos_aprovados') is False and rec.get('pagina')==c.get('pagina') and (rec.get('aquisicao') or {}).get('sha256')==meta['sha256'] and rec.get('fonte')!='biblioteca_v3':
                        c['licenca']=rec.get('licenca_declarada') or c.get('licenca')
                        c['credito']=rec.get('credito_declarado') or c.get('credito')
                        c['recibo_restaurado']=rec;break
            if integral and PF.licenca_documental(c,meta) is None:
                return {'estado':'INSUFICIENTE','motivo':'PROCEDENCIA_PENDENTE_COMPATIBILIDADE_FILME'}
            saved=lib.ingerir(p,{'titulo':c['titulo'],'desc':c.get('descricao',''),
                'url':meta['url_adquirida'],'pagina':c.get('pagina'),'fonte':c['fonte'],
                'wh':[meta['width'],meta['height']],'licenca_prova':'Revisao privada; direitos pendentes'})
            saved_ids.add(saved['id'])
            c['biblioteca_id']=saved['id']
            if c.get('fonte')!='biblioteca_v3':lib.gravar_analise(meta['sha256'],'documental:recibo:'+hashlib.sha256(str(c.get('pagina') or c.get('source_id')).encode()).hexdigest(),
                {'publicar':False,'direitos_aprovados':False,'aquisicao':meta,
                 'fonte':c['fonte'],'pagina':c.get('pagina'),'licenca_declarada':c.get('licenca'),'credito_declarado':c.get('credito'),
                 'recibos':{k:c[k] for k in ('recibo_nasa','recibo_archive','recibo_cientifico','recibo_usgs','recibo_nps','recibo_stock') if k in c}},origem='E258')
        if c['tipo']=='foto':
            original=im.copy() if progressive else None
            restored_sample=RE.reproduzir_amostra_foto(im,(cached or {}).get('revisao') or {}) if progressive else None
            if restored_sample is not None:im=restored_sample
            else:im.thumbnail((1280,1280) if qualidade or integral else (960,960))
            try:
                negative=RE.negativa_observada(n,c,im)
                if negative:
                    c['observacao_negativa_reutilizada']=negative
                    boards.append((c,[im],n['id']+' INCOMPATIVEL NA AMOSTRA'))
                    return {'estado':'INSUFICIENTE','motivo':'INCOMPATIBILIDADE_NA_AMOSTRA_REVISADA','escopo':'APENAS_AMOSTRA_IDENTIFICADA','publicar':False}
                old=(cached or {}).get('revisao') or {}
                if cache_key and old.get('publicar') is False and old.get('sha256_origem')==meta['sha256'] and old.get('necessidade_id')==n['id'] and old.get('mostrar')==n['mostrar'] and old.get('px')==list(im.size) and old.get('pixels_sha256')==hashlib.sha256(im.convert('RGB').tobytes()).hexdigest():
                    try:
                        q=R.revisar_foto(m,im,n,lambda prompt,images:old['resposta'])
                        cache_hits+=1;c['revisao_reutilizada']=True;reuse_ids.append(q.get('revisao_id'))
                        # E407: a preserved review is reused as is; only a preserved NEGATIVE made
                        # before the true-context question is asked again (approvals are never repeated).
                        current=R.decidir(n,c,q,tipo='foto')
                        if (not cache_only and calls<budget and
                            (current.get('revisao_editorial_pendente') or
                             (CTX.aceita_contexto(n) and 'sujeito_visivel' not in (old.get('resposta') or {}) and current['estado']!='PERTINENTE_PRIVADO'))):
                            q=R.revisar_foto(m,im,n,ask);c['revisao_reutilizada']=False;c['revisao_contexto_e407']=True
                    except (ValueError,KeyError,TypeError):
                        if cache_only or calls>=budget:return {'estado':'ORCAMENTO','motivo':'ANALISE_COMPATIVEL_NAO_DISPONIVEL'}
                        q=R.revisar_foto(m,im,n,ask)
                elif cache_only or calls>=budget:
                    if somente_acervo and (c.get('pista_historica') or c.get('pista_aquisicao_mesmo_escopo')):
                        c['amostra_pendente']={'necessidade_id':n['id'],'sha256_origem':meta['sha256'],'px':list(im.size),'pixels_sha256':hashlib.sha256(im.convert('RGB').tobytes()).hexdigest(),'publicar':False}
                        boards.append((c,[im],n['id']+' PISTA LOCAL - SEM APROVACAO'))
                    return {'estado':'ORCAMENTO','motivo':'ANALISE_COMPATIVEL_NAO_DISPONIVEL'}
                else:q=R.revisar_foto(m,im,n,ask)
            except Exception as e:
                boards.append((c,[im],'FALHA_VISAO'));return {'estado':'FALHA_VISAO','motivo':type(e).__name__,'categoria_falha':PV.classificar(e),'falha_tecnica':True}
            c['revisao']=q;dec=R.decidir(n,c,q,tipo='foto')
            if progressive and not replay and dec.get('motivo')=='FORMATO_EVIDENCIA_DIRETA_INVALIDO':
                # Cache-only pass must defer a malformed observation, not mark
                # the media as a semantic negative. Allow one targeted retry
                # per need/file per execution, within the existing budget.
                repair_key=(n['id'],meta['sha256'])
                if cache_only:
                    c['revisao_adicional_possivel']=repair_key not in format_repairs
                elif calls<budget and repair_key not in format_repairs:
                    format_repairs.add(repair_key)
                    try:
                        second=R.revisar_foto(m,im,n,ask)
                        c['reparo_formato']={'anterior':q,'decisao_anterior':dec}
                        q=second;dec=R.decidir(n,c,q,tipo='foto');c['revisao']=q
                    except Exception as e:c['reparo_formato']={'falha':type(e).__name__}
                elif repair_key not in format_repairs:c['revisao_adicional_possivel']=True
            if progressive and not replay and dec.get('motivo')=='DETALHE_PEQUENO_NA_AMOSTRA' and not cache_only and calls<budget and original is not None and max(original.size)>max(im.size):
                refined=original.copy();refined.thumbnail((2560,2560))
                if refined.size!=im.size:
                    boards.append((c,[im],dec['motivo']))
                    try:
                        second=R.revisar_foto(m,refined,n,ask)
                        c['refinamento_foto']={'anterior':q,'decisao_anterior':dec,'modo':'IMAGEM_INTEIRA_MAIOR_RESOLUCAO'}
                        q=second;im=refined;dec=R.decidir(n,c,q,tipo='foto');c['revisao']=q
                    except Exception as e:c['refinamento_foto']={'falha':type(e).__name__}
            if cache_key:lib.gravar_analise(meta['sha256'],cache_key,{'publicar':False,'direitos_aprovados':False,'revisao':q,'decisao':dec,'escopo_pesquisa':{**RE.escopo(n),'consultas_en':(n.get('pesquisa') or {}).get('consultas_en') or []}},origem='E258')
            boards.append((c,[im],dec['motivo']))
            if integral and dec['estado']=='PERTINENTE_PRIVADO':
                used_sha.add(meta['sha256'])
                if c.get('pagina'):used_pages.add(c['pagina'])
            return dec
        if adaptive:
            from src.v4.formatos import amostragem_documental as AD
            key=(n['id'],meta['sha256'])
            history=window_history.setdefault(key,{'exploracao':None,'vistos':set(),'janelas':[]}) if progressive else {'exploracao':None,'vistos':set(),'janelas':[]}
            # E284: the SAME BYTES may come back from another source (library + Commons). Before a NEW call on a file whose
            # reviewed windows for this need are repeatedly negative (any session/source), defer it while other candidates
            # may still be explored; the last phase can still return to it. No call, no semantic negative.
            if progressive and not cache_only and calls<budget and n['evidencia_visual']=='movimento' and phase<1:
                negs=sum(1 for row in AD.consolidar_janelas((cached or {}).get('janelas',[]),history['janelas'])
                         if (row.get('decisao') or {}).get('motivo') in ('SEM_PERTINENCIA','MUDANCA_NAO_OBSERVADA','EVIDENCIA_DIRETA_NAO_LOCALIZADA','REVISAR_ACAO_ESPECIFICA'))
                if negs>=3:
                    c['negativas_revisadas']=negs;c['revisao_adicional_possivel']=True
                    deferred_angles.append({'necessidade_id':n['id'],'sha256':meta['sha256'],'negativas':negs,'fonte':c.get('fonte')})
                    return {'estado':'ORCAMENTO','motivo':'ADIADO_ANGULO_COM_NEGATIVAS_REVISADAS'}
            cached_starts=set();cached_exact={}
            if progressive:
                for old_row in (cached or {}).get('janelas',[]):
                    if not (cache_only or calls>=budget) and (old_row.get('decisao') or {}).get('estado')!='PERTINENTE_PRIVADO':continue
                    pk=old_row.get('pacote') or {};old_review=pk.get('revisao_assistida') or {}
                    start=pk.get('inicio_s')
                    if (type(start) in (int,float) and pk.get('sha256_origem')==meta['sha256']
                            and old_review.get('sha256_origem')==meta['sha256']
                            and old_review.get('necessidade_id')==n['id'] and old_review.get('publicar') is False
                            and isinstance(old_review.get('resposta_bruta'),dict)):
                        cached_starts.add(round(start,4));cached_exact.setdefault(round(start,4),[]).append(float(start))
            if progressive and (cache_only or calls >= budget) and not cached_starts:
                return {'estado': 'ORCAMENTO', 'motivo': 'ANALISE_COMPATIVEL_NAO_DISPONIVEL'}
            # Only exclude actual conflicting intervals in the integral edit.
            # Keep exploration/cached negatives intact; a rollback can reopen them.
            admissivel=(lambda w:RJ.janela_elegivel(n,meta['sha256'],c.get('pagina'),w,video_reservations)) if integral else None
            # Historical positives for other scopes only prioritize sampling.
            # The exact-scope cache remains separate and only it can avoid vision.
            sampling_starts=set(cached_starts);sampling_exact=dict(cached_exact)
            if not cache_only and calls<budget and c.get('pixel_observation_hint'):
                from src.v4.formatos.asset_first_e405 import observation_starts
                observed=observation_starts(c,n,meta)
                for a in observed:
                    k=round(a,4);sampling_starts.add(k);sampling_exact[k]=sorted(set(sampling_exact.get(k,[]))|{a})
                if observed:c['pistas_temporais_observadas']={'inicios_s':observed,'publicar':False,'nova_revisao_obrigatoria':True}
            for a in c.get('inicios_contiguos_e407') or []:
                # E407: contiguous neighbour of an approved window (same uncut shot).
                if isinstance(a,(int,float)) and 0<=a<meta['duration_s']:
                    k=round(a,4);sampling_starts.add(k);sampling_exact[k]=sorted(set(sampling_exact.get(k,[]))|{float(a)})
            if discovery is not None and not cache_only and calls<budget:
                hints=RE.inicios_memoria(lib,n,meta['sha256'])
                sampling_starts.update(hints)
                for k,values in hints.items():sampling_exact[k]=sorted(set(sampling_exact.get(k,[]))|set(values))
                if hints:c['pistas_temporais_memoria']={'inicios_s':sorted(hints),'publicar':False,'nova_revisao_obrigatoria':True}
            shared_scan=None
            if discovery is not None and history['exploracao'] is None:
                def _varrer():
                    _t0=time.monotonic()
                    try:return AD.varrer(m['local_source'],m['duration_s'],largura_origem=m['width'],altura_origem=m['height'])
                    finally:tempos_e407['varredura_s']+=time.monotonic()-_t0
                shared_scan=discovery.scan(meta['sha256'],_varrer)
                # A failed technical scan is recorded once, not repeatedly decoded.
                if shared_scan is None:m['varredura_local']=False
            _t0=time.monotonic()
            exploration,windows=AD.preparar_lote(m,n,E.frame,exploracao=history['exploracao'],excluir=history['vistos'],priorizar_cache=sampling_starts,inicios_exatos=sampling_exact,janela_elegivel=admissivel,**({'varredura_compartilhada':shared_scan} if shared_scan is not None else {}))
            tempos_e407['amostragem_janelas_s']+=time.monotonic()-_t0
            history['exploracao']=exploration
            c['exploracao_temporal']=exploration;c['janelas']=history['janelas']
            if not windows:return {'estado':'INSUFICIENTE' if history['vistos'] else 'FALHA_AQUISICAO','motivo':'SEM_JANELAS_NOVAS' if history['vistos'] else 'SEM_AMOSTRAS_DECODIFICADAS'}
            try:
                stored={}
                if cache_key:
                    for row in (cached or {}).get('janelas',[]):
                        pk=row.get('pacote') or {};q0=pk.get('revisao_assistida') or {}
                        if q0.get('publicar') is False and q0.get('sha256_origem')==meta['sha256'] and q0.get('necessidade_id')==n['id'] and isinstance(q0.get('resposta_bruta'),dict):
                            stored[pk.get('revisao_id')]=q0['resposta_bruta']
                entries={};fresh=[]
                for i,(pk,frames) in enumerate(windows):
                    # E407: a window reviewed before the true-context question keeps its
                    # approval (legacy identity); a preserved negative is asked again.
                    legado=DE.revisao_id_legado(pk) if pk.get('aceita_contexto') else None
                    if pk['revisao_id'] not in stored and legado in stored:
                        try:
                            q0=DE.revisar_janela_visao(pk,frames,lambda prompt,images:stored[legado],permitir_chamada=True,evidencia_visual=n['evidencia_visual'],exigir_evidencia_direta=n.get('exigir_evidencia_direta',False))
                            if R.decidir(n,c,{**q0,'sha256_origem':meta['sha256'],'necessidade_id':n['id']},tipo='video')['estado']=='PERTINENTE_PRIVADO':
                                entries[i]={'revisao':{**q0,'chamadas_logicas':0,'provedor':'reuso_privado'},'cache':True}
                                cache_hits+=1;reuse_ids.append(legado)
                                continue
                        except (ValueError,TypeError,KeyError,AttributeError):pass
                    if pk['revisao_id'] in stored:
                        try:
                            q0=DE.revisar_janela_visao(pk,frames,lambda prompt,images:stored[pk['revisao_id']],permitir_chamada=True,evidencia_visual=n['evidencia_visual'],exigir_evidencia_direta=n.get('exigir_evidencia_direta',False))
                            current=R.decidir(n,c,{**q0,'sha256_origem':meta['sha256'],'necessidade_id':n['id']},tipo='video')
                            if current.get('revisao_editorial_pendente') and not cache_only and calls<budget:
                                fresh.append((i,pk,frames))
                                continue
                            entries[i]={'revisao':{**q0,'chamadas_logicas':0,'provedor':'reuso_privado'},'cache':True}
                            cache_hits+=1;reuse_ids.append(pk['revisao_id'])
                            continue
                        except (ValueError,TypeError,KeyError,AttributeError):pass
                    fresh.append((i,pk,frames))
                if (cache_only or calls>=budget) and fresh:
                    c['janelas_cache_ausentes']=[pk['revisao_id'] for _,pk,_ in fresh]
                    fresh=[]
                if (cache_only or calls>=budget) and not entries:return {'estado':'ORCAMENTO','motivo':'ANALISE_COMPATIVEL_NAO_DISPONIVEL'}
                fresh_result=DE.revisar_janelas_lote([(pk,frames) for _,pk,frames in fresh],ask,evidencia_visual=n['evidencia_visual'],exigir_evidencia_direta=n.get('exigir_evidencia_direta',False)) if fresh else {'janelas':[],'chamadas_logicas':0,'imagens_enviadas':0}
                for (i,_,_),row in zip(fresh,fresh_result['janelas']):entries[i]=row
                batch={**fresh_result,'janelas':[entries.get(i,{'falha':'CACHE_AUSENTE_SEM_NOVA_IA'}) for i in range(len(windows))]}
            except Exception as e:
                for pack,frames in windows:boards.append((c,frames,'FALHA_VISAO_LOTE'))
                return {'estado':'FALHA_VISAO','motivo':type(e).__name__+':'+str(e)[:100],'categoria_falha':PV.classificar(e),'falha_tecnica':True}
            c['visao_lote']={'chamadas_logicas':batch['chamadas_logicas'],'imagens_enviadas':batch['imagens_enviadas']}
            eligible=[]
            for (pack,frames),row in zip(windows,batch['janelas']):
                if 'falha' in row:
                    c['janelas'].append({'pacote':pack,'falha':row['falha'],
                        **({'resposta_invalida':row['resposta_invalida']} if 'resposta_invalida' in row else {})})
                    boards.append((c,frames,'FALHA_FORMATO_VISAO'));continue
                history['vistos'].add(round(pack['inicio_s'],4))
                q={**row['revisao'],'sha256_origem':meta['sha256'],'necessidade_id':n['id']}
                dec=R.decidir(n,c,q,tipo='video');pack['revisao_assistida']=q
                c['janelas'].append({'pacote':pack,'decisao':dec})
                boards.append((c,frames,dec['motivo']))
                if dec['estado']=='PERTINENTE_PRIVADO':
                    selection=DE.candidato_revisado(pack,m,fato_id=n['fatos'][0])
                    if selection['estado']=='CANDIDATO_PERTINENTE':
                        eligible.append((pack,selection,dec))
            if cache_key:
                previous = AD.consolidar_janelas((cached or {}).get('janelas', []), history['janelas'])
                # Reviewed negatives of THIS file for THIS need (all sessions): an angle that repeatedly fails to show
                # the referent ranks after unexplored candidates (never excluded; absence is not proven).
                c['negativas_revisadas']=sum(1 for row in previous if (row.get('decisao') or {}).get('motivo') in
                    ('SEM_PERTINENCIA','MUDANCA_NAO_OBSERVADA','EVIDENCIA_DIRETA_NAO_LOCALIZADA'))
                lib.gravar_analise(meta['sha256'],cache_key,{'publicar':False,'direitos_aprovados':False,'janelas':previous,'exploracao':exploration,'escopo_pesquisa':{**RE.escopo(n),'consultas_en':(n.get('pesquisa') or {}).get('consultas_en') or []}},origem='E258')
            if eligible:
                ranked=DE.selecionar_revisados([{'pacote':p,'midia':m,'decisao':dec} for p,_,dec in eligible],fato_id=n['fatos'][0],preferir_legibilidade=bool(n.get('exigir_legibilidade')))
                if ranked:
                    k=ranked[0]['ordem']
                    selected=RJ.escolher(n,c,eligible,ranked,video_reservations,story_order,pages=used_pages,hashes=used_sha) if integral else None
                    if not integral or selected is not None:
                        if integral:k,reservation=selected;video_reservations[n['id']]=reservation
                        c['selecao_janela']=eligible[k][1]
                        if integral:
                            used_sha.add(meta['sha256'])
                            if c.get('pagina'):used_pages.add(c['pagina'])
                        # A positive sample is not the end of a long original:
                        # expose whether other events remain to the director.
                        c['revisao_adicional_possivel']=bool(progressive and AD.ha_janelas_promissoras(exploration,history['vistos'],priorizar_movimento=n.get('evidencia_visual')=='movimento',gratuitas=cached_starts))
                        # E407: the approved window's contiguous neighbours in the SAME uncut shot
                        # (already acquired bytes) are the cheapest extra capacity: one more review
                        # of the same file, then the planner merges contiguous approved windows.
                        if progressive:
                            sel=eligible[k][1];ini=sel['source_in_seconds'];dur=sel['duracao_s']
                            viz=[round(x,3) for x in (ini+dur,ini-dur) if 0<=x<=meta['duration_s']-dur-.05 and round(x,4) not in history['vistos']
                                 and AD.continuidade_janela((exploration or {}).get('varredura_local'),min(ini,x),dur*2)['estado'] in ('SEM_CORTE_DETECTADO','NAO_VERIFICADA')]
                            if viz:
                                c['inicios_contiguos_e407']=viz;c['revisao_adicional_possivel']=True
                        return eligible[k][2]
                    c['janelas_pertinentes_incompativeis_com_montagem']=True
            if progressive and AD.ha_janelas_promissoras(exploration,history['vistos'],priorizar_movimento=n.get('evidencia_visual')=='movimento',gratuitas=cached_starts) and any('revisao' in row for row in batch['janelas']):
                c['revisao_adicional_possivel']=True
            else:c['revisao_adicional_possivel']=False
            if all('falha' in r for r in batch['janelas']):
                return {'estado':'FALHA_VISAO','motivo':'TODAS_RESPOSTAS_INVALIDAS'}
            return {'estado':'INSUFICIENTE','motivo':'SEM_JANELA_PERTINENTE_NAS_AMOSTRAS'}
        span=min(3.8,meta['duration_s']-.15)
        from src.v4.formatos import amostragem_documental as AD
        scan=AD.varrer(p,meta['duration_s'],largura_origem=meta['width'],altura_origem=meta['height']) if n['evidencia_visual']=='movimento' else None
        if scan:
            c['exploracao_temporal']={'varredura_local':{k:v for k,v in scan.items() if k!='pares'}}
            c['exploracao_temporal']['varredura_local']['tempos_cortes']=[q['t'] for q in scan['pares'] if q.get('corte') or q.get('corte_inferido')]
        starts=E.windows(m,span,review_technical=True)
        a=starts[0][0] if starts else 0.
        # Short sources are sampled from their actual start, not a fixed 2s offset.
        if meta['duration_s']<9:a=0.
        positions=[a]
        other=max(0.,meta['duration_s']-span-.05)
        if meta['duration_s']<15 and other-a>.5:positions.append(other)
        elif len(starts)>1:positions.append(starts[1][0])
        c['janelas']=[]
        for a in (positions[:1] if adaptive else positions):
            if calls>=budget:break
            if n['evidencia_visual']=='movimento' and not AD.janela_acao_admissivel(c.get('exploracao_temporal'),a,span):continue
            frames=[E.frame(p,a+span*f,width=min(960,meta['width'])) for f in (0,.5,.9)]
            pack=DE.pacote_observacao(m,a,span,frames,fato_id=n['fatos'][0],necessidade=n['mostrar'],fracoes=(0,.5,.9),aceita_contexto=CTX.aceita_contexto(n),plataforma=(n.get('ponto_de_vista') or {}).get('plataforma'))
            pack['diagnostico_tecnico']=DE.diagnosticar_janela(frames)
            try:q=DE.revisar_janela_visao(pack,frames,ask,permitir_chamada=True,evidencia_visual=n['evidencia_visual'],exigir_evidencia_direta=n.get('exigir_evidencia_direta',False))
            except Exception as e:
                boards.append((c,frames,'FALHA_VISAO'));c['janelas'].append({'pacote':pack,'falha':type(e).__name__});continue
            q={**q,'sha256_origem':meta['sha256'],'necessidade_id':n['id']}
            dec=R.decidir(n,c,q,tipo='video')
            pack['revisao_assistida']=q
            c['janelas'].append({'pacote':pack,'decisao':dec})
            boards.append((c,frames,dec['motivo']))
            if dec['estado']=='PERTINENTE_PRIVADO':
                selection=DE.candidato_revisado(pack,m,fato_id=n['fatos'][0])
                if integral:
                    reservation=RJ.propor(n,c,selection,dec)
                    if not RJ.compativel(reservation,video_reservations,pages=used_pages,hashes=used_sha):continue
                    video_reservations[n['id']]=reservation
                c['selecao_janela']=selection
                if integral:
                    used_sha.add(meta['sha256'])
                    if c.get('pagina'):used_pages.add(c['pagina'])
                return dec
        return {'estado':'INSUFICIENTE','motivo':'SEM_JANELA_PERTINENTE_NO_ORCAMENTO'}
    # P16: each completed inspection refreshes its private checkpoint atomically,
    # so an exception or a killed runner never loses already verified work.
    from src.v4.checkpoint_incremental_e405 import Checkpoints
    checkpoints=Checkpoints(lib,out,remoto=persist_aq) if progressive and not replay else None
    _inspect_base=inspect
    def inspect(c,n,*,cache_only=False):
        try:
            decisao=_inspect_base(c,n,cache_only=cache_only)
            if discovery is not None:
                discovery.registrar_revisao_documental(n,c,decisao)
            return decisao
        finally:
            if checkpoints is not None and c.get('biblioteca_id') in saved_ids:
                checkpoints.atualizar(c['biblioteca_id'])
    asset_first_result=None;relatorio_diretor=None
    # E405 4ª rodada (Tarefa A): in the canonical integral mode the editorial
    # director is the ONLY controller of acquisition. The asset-first wave
    # loop and the legacy progressive scheduler stay for historical/benchmark
    # modes and are never run together with the director on one production.
    canonico_dirigido=livre and progressive and integral and discovery is not None and os.getenv('CORINGA_E405_CANONICAL')=='1' and not (replay or revisar_acervo or preview_pending)
    try:
        if canonico_dirigido:
            narrativa=observar=complemento=None
            verificadas=None;fatos_verificados=None
            if case.get('editorial_asset_first'):
                from src.v4.formatos import asset_first_e405 as AF
                AF.bind_director_scope(case,tri)
                # §737 B1: every voiceable sentence without a registered need gets one
                # (restricted to verified units when a previous verification exists).
                verificadas=None
                vf_prev=os.getenv('CORINGA_E405_VERIFICACAO_ANTERIOR')
                if vf_prev and Path(vf_prev).is_file():
                    from src.v4 import verificacao_factual_e405 as VF
                    vf_data=json.loads(Path(vf_prev).read_text())
                    verificadas=set(VF.unidades_sustentadas(vf_data))
                    from src.v4 import contratos_editoriais_e405 as CE
                    fatos_verificados={a['id'] for a in vf_data['afirmacoes'] if CE.sustentavel(a)}
                # §737 C3: dynamic needs created by an interrupted session come back
                # with their stable ids, so its journaled reviews are not repeated.
                if retomada_aq and 'estado-necessidades-dinamicas.json' in retomada_aq['estado']:
                    st=retomada_aq['estado']['estado-necessidades-dinamicas.json']
                    pol=case['editorial_asset_first']
                    # E407: a restored dynamic need is valid only while its sentence
                    # still exists verbatim in the current brief (run 48484241192:
                    # a stale 'dyn-f2-2' from the previous f2 wording blocked delivery).
                    _u=AF.units(case)
                    def _viva(n):
                        k=(n.get('proposta_dinamica') or {}).get('unidade')
                        return k is None or (k in _u and _u[k]['text'] in str(n.get('mostrar','')) and n.get('fatos')==[_u[k]['fact']])
                    _vivas=[n for n in st.get('necessidades') or [] if _viva(n)]
                    _ids={n['id'] for n in _vivas}
                    for k in ('review_units','complement_units'):pol.setdefault(k,{}).update({i:v for i,v in (st.get(k) or {}).items() if i in _ids})
                    AF._anexar(case,tri,[n for n in _vivas if n['id'] not in {x['id'] for x in tri}])
                AF.necessidades_dinamicas(case,tri,verificadas=verificadas)
                # §737 A1: the narrative selector reports its gaps to THIS director.
                # E406: the feedback also sees reusable reviewed natives and derived obligations.
                from src.v4.formatos import narrativa_evidencia_e406 as NE
                narrativa=lambda snap:NE.lacunas_narrativas_com_complementos(case,tri,snap['cobertura'],out,minimum=60)
                observar=lambda n,c,cobertas:AF.propostas_por_observacao(case,tri,n,c,cobertas=cobertas,registrar=False,verificadas=verificadas)
                complemento=lambda n:AF.necessidade_explicativa(case,tri,n)
            from src.v4 import acervo_v4 as A
            from src.v4.formatos import cobertura_documental as C
            phase=1;reports=[];attempted_by={};subject_done=set();indice_pretriagem={}
            def restore_search_state(st):
                for k,v in (st.get('cache') or []):discovery.cache[tuple(k)]=v
                for nid,keys in (st.get('tentadas') or {}).items():attempted_by.setdefault(nid,set()).update(tuple(k) for k in keys)
                subject_done.update(st.get('assuntos') or [])
                # E407: preview verdicts indexed by (page, subject scope), reused across runs.
                for row in st.get('pretriagem_e407') or []:
                    if isinstance(row,list) and len(row)==3 and row[2] in ('sim','nao','incerto'):indice_pretriagem[(row[0],row[1])]=row[2]
                # leads are metadata, never evidence; restored so a skipped (already
                # attempted) query does not lose what it found
                for c in st.get('pool') or []:discovery.add(c)
                # E406: yield learned in earlier runs keeps steering the source
                # order (an unproductive source is deprioritized, never banned).
                for fonte,nats in (st.get('rendimento') or {}).items():
                    for nat,m in (nats or {}).items():
                        if isinstance(m,dict):discovery.rendimento.registrar(fonte,nat,**{k:v for k,v in m.items() if k in discovery.rendimento.CAMPOS and isinstance(v,(int,float))})
            if retomada_aq and 'estado-descoberta.json' in retomada_aq['estado']:
                restore_search_state(retomada_aq['estado']['estado-descoberta.json'])
            # E407: one universal topic portfolio per documentary (ChatGPT contract),
            # all licences, cached across runs; references and metrics, never evidence.
            universal_cache=out/'descoberta-universal-e407-cache.json'
            if retomada_aq and 'estado-descoberta.json' in retomada_aq['estado']:
                prev=retomada_aq['estado']['estado-descoberta.json'].get('descoberta_universal_e407')
                if isinstance(prev,dict) and prev.get('schema')=='coringa.discovery.universal.v1':
                    universal_cache.write_text(json.dumps(prev,ensure_ascii=False))
            if os.getenv('CORINGA_E407_DESCOBERTA')=='1' and case.get('editorial_asset_first'):
                try:
                    from src.v4 import descoberta_universal_rotas_e407 as DU
                    # Every declared subject (run 48448832832: only the first, long
                    # phrase was searched -> 11 leads, 0 Commons). Cached per query.
                    assuntos=list(dict.fromkeys(case['editorial_asset_first'].get('subject_queries') or [case.get('tema')]))[:4]
                    assunto=assuntos[0]
                    t0u=t.clock() if hasattr(t,'clock') else 0
                    leads_u,resumo_u=DU.descobrir_varios(assuntos,t,universal_cache)
                    resumo_u['segundos']=round((t.clock() if hasattr(t,'clock') else 0)-t0u,2)
                    (out/'descoberta-universal-e407.json').write_text(json.dumps({**resumo_u,'leads':leads_u[:300]},ensure_ascii=False))
                    print('E407 DESCOBERTA UNIVERSAL '+json.dumps(resumo_u,ensure_ascii=False)[:1500],flush=True)
                    # E407: open-licence still images/vectors found by the universal portfolio
                    # enter the canonical pool through the EXISTING Commons resolver (file API,
                    # individual licence/author, preview variant); review and rights unchanged.
                    if discovery is not None:
                        from src import acervo as _AC
                        from src.v4.acervo_v4 import _candidato_documental as _CD
                        titulos=[]
                        for x in leads_u:
                            if x.get('provider')=='commons' and x.get('kind') in ('image','vector') and '/wiki/File:' in x['page']:
                                titulos.append('File:'+__import__('urllib.parse',fromlist=['x']).unquote(x['page'].split('/wiki/File:',1)[1]).replace('_',' '))
                        semeados=0
                        if titulos:
                            try:
                                for item in _AC._commons_infos(list(dict.fromkeys(titulos))[:40],'Commons',preview_width=1600,estrito=True,vector=True):
                                    c=_CD(item,'commons','foto')
                                    if c:
                                        c['consulta_origem']=assunto;c['origem_descoberta']='PORTFOLIO_UNIVERSAL_E407'
                                        semeados+=int(discovery.add(c))
                            except Exception as exc:
                                print('E407 SEMEADURA COMMONS FALHOU '+type(exc).__name__,flush=True)
                        print('E407 SEMEADURA POOL CANONICO '+json.dumps({'titulos_commons':len(titulos),'candidatos_novos':semeados}),flush=True)
                except Exception as exc:
                    print('E407 DESCOBERTA UNIVERSAL FALHOU '+type(exc).__name__+':'+str(exc)[:200],flush=True)
            def search_state():
                return {'schema':'coringa.e405.descoberta_retomavel.v1','publicar':False,
                        'cache':[[list(k),v] for k,v in discovery.cache.items()],
                        'tentadas':{nid:sorted(list(k) for k in keys) for nid,keys in attempted_by.items()},
                        'assuntos':sorted(subject_done),'pool':list(discovery.pool.values()),'rendimento':discovery.rendimento.resumo(),
                        'pretriagem_e407':[[p,e,v] for (p,e),v in sorted(indice_pretriagem.items())],
                        **({'descoberta_universal_e407':json.loads(universal_cache.read_text())} if universal_cache.is_file() else {})}
            def dynamic_state():
                pol=case.get('editorial_asset_first') or {}
                dyn=[n for n in tri if n.get('proposta_dinamica')]
                ids={n['id'] for n in dyn}
                return {'schema':'coringa.e405.necessidades_dinamicas.v1','publicar':False,'necessidades':dyn,
                        'review_units':{k:v for k,v in (pol.get('review_units') or {}).items() if k in ids},
                        'complement_units':{k:v for k,v in (pol.get('complement_units') or {}).items() if k in ids}}
            if persist_aq is not None:
                def _salvar_estados():
                    persist_aq.estado('estado-descoberta.json',search_state())
                    if case.get('editorial_asset_first'):persist_aq.estado('estado-necessidades-dinamicas.json',dynamic_state())
                persist_aq.antes_descarregar=_salvar_estados
            def d_local(n):
                return RE.candidatos(lib,n,limite=None)
            def d_local_por_sha(h,lead):
                d=lib.por_sha(h)
                if not d or d.get('ia') or d.get('uso_comercial')=='nao':return None
                p=lib.caminho(h,d['ext'])
                if not p.is_file():return None
                return {'fonte':'biblioteca_v3','source_id':d['id'],'tipo':lead.get('tipo') or d['tipo'],'titulo':d['titulo'],'descricao':d['descricao'],
                        'url':d['url_original'],'pagina':d['url_pagina'],'credito':d['atribuicao'],'licenca':d['licenca'],
                        'direitos':'QUARENTENA_REVISAO_PRIVADA','sha_catalogo':h,'natureza_preliminar':'NATUREZA_PENDENTE_INSPECAO','publicar':False,
                        'pista_aquisicao_mesmo_escopo':True,'origem_retomada':list(AQ.identidade(lead))}
            def d_referencias(n):
                out_refs=[]
                for key,provider,resolver in (('referencias_video_commons','commons_video_referencia',A.referencias_video_commons),('referencias_commons','commons_referencia',A.referencias_commons_documentadas),('referencias_fotos_commons','commons_foto_referencia',A.referencias_fotos_commons)):
                    if not n.get(key):continue
                    kind='video' if key=='referencias_video_commons' else 'foto';query=' | '.join(n[key])
                    # E407: the cached metadata is bound to the resolver version
                    # (run 48516168262 reused a stale 480p-only variant list).
                    query=query+' #resolvedor='+getattr(A,'VERSAO_RESOLVEDOR_COMMONS','1')
                    refs=discovery.get(kind,provider,query)
                    if refs is None:
                        try:refs=resolver(n);state='OK' if refs else 'SEM_NOVOS_CANDIDATOS'
                        except (ValueError,RuntimeError,OSError):refs=[];state='FALHA'
                        discovery.record(kind,provider,query,refs,error=state=='FALHA')
                        discovery.yield_result(provider,len(refs))
                    else:state='CACHE_METADADOS'
                    for c in refs:discovery.add(c,n['id'])
                    reports.append({'id':n['id'],'buscas':[{'fonte':provider,'consulta':' | '.join(n[key]),'estado':state,'novos':len(refs),'retidos':len(refs)}],'candidatos':[],'publicar':False})
                    out_refs.extend(refs)
                return out_refs
            def d_pool(n):
                return discovery.candidates(n,video_only=n.get('evidencia_visual')=='movimento')
            def d_catalogos():
                nonlocal catalog_report
                from src import midia
                if fresh_ok():
                    row=discovery.discover_category(case,lambda query:midia.candidatos_arquivo(query,estrito=True,preferir_vertical=True,discovery_pool=True),A._candidato_documental)
                    if row:reports.append({'id':'catalogo-compartilhado','buscas':[row],'candidatos':[],'publicar':False})
                if catalog_report is not None or not fresh_ok():return
                from src.v4.fontes_catalogos_e405 import discover as discover_catalogs,acquisition_leads
                queries=list(dict.fromkeys(q for item in tri for q in (item.get('pesquisa') or {}).get('consultas_en',[])))
                catalog_report=discover_catalogs(queries,t)
                Q.write(out/'catalogos-especializados-e405.json',catalog_report)
                for c in acquisition_leads(catalog_report):discovery.add(c)
            def d_assunto(n):
                seed=seed_for(discovery,n,tri)
                if not seed:
                    seed=next((q for q in (case.get('editorial_asset_first') or {}).get('subject_queries',[]) if q not in subject_done),None)
                if not seed or seed in subject_done:return [],[]
                subject_done.add(seed)
                broad={**n,'pesquisa':{**n['pesquisa'],'consultas_en':[seed],'consultas':[],'consultas_precisas':[]}}
                r=A.pesquisar_cobertura(broad,biblioteca=None,somente_video=n.get('evidencia_visual')=='movimento',max_buscas=2,max_candidatos=64,
                    progressivo=True,buscas_vistas=attempted_by.setdefault(n['id'],set()),discovery=discovery)
                r['origem']='BUSCA_COMPARTILHADA_POR_ASSUNTO';r['seed']=seed;reports.append(r)
                return r['candidatos'],r['buscas']
            def d_buscar(n,*,somente_video=False):
                r=A.pesquisar_cobertura(n,biblioteca=lib,somente_video=somente_video,max_buscas=2,max_candidatos=64,progressivo=True,
                    buscas_vistas=attempted_by.setdefault(n['id'],set()),discovery=discovery)
                reports.append(r)
                return r['candidatos'],r['buscas']
            def d_cache_disponivel(c,n):
                h=c.get('sha_catalogo')
                if c.get('fonte')!='biblioteca_v3' or not h:return False
                rec=lib.analise(h,cache_documental(n)) or {}
                return bool(rec.get('janelas') if c.get('tipo')=='video' else rec.get('revisao'))
            def d_inspect(c,n):
                # The global planner is the selection authority: do not let a
                # greedy reservation of the inspector pre-empt a later, more
                # central claim (same contract as the asset-first wrapper).
                old=(used_pages.copy(),used_sha.copy(),video_reservations.copy())
                used_pages.clear();used_sha.clear();video_reservations.clear()
                try:return inspect(c,n,cache_only=not fresh_ok() or calls>=budget)
                finally:
                    used_pages.clear();used_pages.update(old[0]);used_sha.clear();used_sha.update(old[1]);video_reservations.clear();video_reservations.update(old[2])
            def d_pretriar(n,cands):
                # E407: provider previews only; one accounted vision call per batch.
                if os.getenv('CORINGA_E407_PRETRIAGEM')!='1' or not fresh_ok() or calls>=budget:return {},0
                from src.v4 import pretriagem_e407 as PT
                from urllib.parse import urlsplit as _us
                def baixar(url):
                    if _us(url).hostname not in PT.HOSTS_PREVIA:raise ValueError('E407-PREVIA-HOST')
                    return t.get(url,set(PT.HOSTS_PREVIA),PT.MAX_BYTES_PREVIA)
                def local(c):
                    # Original already in the private library: frames decoded locally, no network.
                    d=lib.obter(c.get('source_id'))
                    if not d or d['sha256']!=c.get('sha_catalogo'):return None
                    p=lib.caminho(d['sha256'],d['ext'])
                    if not p.is_file():return None
                    import io as _io
                    if c.get('tipo')=='video':
                        _,_,dur=E.probe(p)
                        ims=[E.frame(p,dur*f,width=240) for f in (.2,.5,.8)]
                        strip=Image.new('RGB',(sum(i.width for i in ims),max(i.height for i in ims)))
                        x=0
                        for i in ims:strip.paste(i.convert('RGB'),(x,0));x+=i.width
                    else:
                        with Image.open(p) as im:strip=im.convert('RGB');strip.thumbnail((480,480))
                    b=_io.BytesIO();strip.save(b,format='JPEG',quality=80);return b.getvalue()
                return PT.triar(n,cands,baixar=baixar,chamar=ask,indice=indice_pretriagem,local=local)
            amb=AQ.Ambiente(local=d_local,inspecionar=d_inspect,pretriar=d_pretriar,planejar=lambda rev:PF.preparar_cobertura(rev,case,minimo_s=0,metas_capitulos=director_aq.metas_temporais()),
                pode_continuar=lambda:fresh_ok() and calls<budget,buscar=d_buscar,referencias=d_referencias,pool=d_pool,
                catalogos=d_catalogos,assunto=d_assunto,local_por_sha=d_local_por_sha,rendimento=discovery.rendimento,
                relogio=getattr(t,'clock',None),medidor=lambda:{'http':t.http,'bytes':t.bytes,'visao':calls},
                narrativa=narrativa,observar=observar,complemento=complemento,cache_disponivel=d_cache_disponivel,planejador_puro=True)
            director_aq=AQ.DiretorAquisicao(case,tri,amb,persistencia=persist_aq,progresso=(retomada_aq or {}).get('progresso'))
            if verificadas is not None:
                m=AF.registered_scope(case,tri)
                for n in tri:
                    k=m.get(n['id'])
                    if (k is not None and k not in verificadas) or (k is None and not set(n['fatos'])<=fatos_verificados):
                        director_aq.S[n['id']]['bloqueio_factual']=True
            lacunas_prev=out/('lacunas-recuperacao-entrada.json' if os.getenv('CORINGA_E405_RECUPERACAO') else 'lacunas-recuperacao-e405.json')
            if lacunas_prev.is_file():
                director_aq.semear_lacunas(json.loads(lacunas_prev.read_text()))
            relatorio_diretor=director_aq.executar()
            results=relatorio_diretor['cobertura']
            for n,row in zip(tri,results):row['encaminhamento']=C.encaminhar(n,row)
            total_search=discovery.report()['provider_calls']
            aggregate={'cobertura':results,'total':len(results),'resumo':{k:sum(x['estado']==k for x in results) for k in ('CANDIDATO_PRIVADO_REVISADO','LACUNA_PENDENTE','DELEGAR_ATLAS')},
                       'consumo':{'visao':calls,'http':t.http,'bytes':t.bytes,'buscas':total_search},'publicar':False,'pronto_para_render':False,'autoridade':'DIRETOR_E405'}
            from scripts.relatorio_documental_e405 import write_standard
            write_standard(out/'diretor-aquisicao-e405.json',relatorio_diretor)
            if case.get('editorial_asset_first'):
                portfolio=AF.director_portfolio(case,tri,results)
                asset_first_result={'case':case,'triagem':tri,'cobertura':results,'publish':False,'asset_first':portfolio}
                Q.write(out/'asset-first-discovery.json',portfolio)
        elif livre and progressive and integral and not (replay or revisar_acervo or preview_pending) and case.get('editorial_asset_first'):
            from src.v4.formatos import asset_first_e405 as AF
            from src.v4 import acervo_v4 as A
            phase=1;reports=[];attempted=set();category_attempted=set()
            def af_search(n):
                nonlocal catalog_report
                from src.v4.fontes_catalogos_e405 import discover as discover_catalogs,acquisition_leads,audit_marine_downloads
                from src import midia
                if catalog_report is None:
                    queries=list(dict.fromkeys(q for item in tri for q in (item.get('pesquisa') or {}).get('consultas_en',[])))
                    catalog_report=discover_catalogs(queries,t)
                    catalog_report['individual_download_audit']=audit_marine_downloads(catalog_report,case['editorial_asset_first']['subject_queries'],t)
                    Q.write(out/'catalogos-especializados-e405.json',catalog_report)
                    for c in acquisition_leads(catalog_report):discovery.add(c)
                for query in AF.category_queries(case,discovery.pool.values()):
                    if query in category_attempted:continue
                    category_attempted.add(query);row={'fonte':'commons_video_categoria','consulta':query,'tipo':'video','publicar':False}
                    try:
                        raw=midia.candidatos_arquivo(query,estrito=True,preferir_vertical=True,discovery_pool=True)
                        discovery.record('video','commons_video_categoria',query,raw)
                        count=0
                        for item in raw:
                            c=A._candidato_documental(item,'commons_video','video')
                            if c:
                                c['consulta_origem']=query;count+=int(discovery.add(c))
                        discovery.yield_result('commons_video_categoria',count)
                        row.update(estado='OK',novos=count)
                    except Exception as exc:
                        discovery.record('video','commons_video_categoria',query,[],error=True);row.update(estado='FALHA',tipo_erro=type(exc).__name__)
                    reports.append({'id':n['id'],'buscas':[row],'candidatos':[],'publicar':False})
                r=A.pesquisar_cobertura(n,biblioteca=None,max_buscas=4,max_candidatos=64,progressivo=True,buscas_vistas=attempted,discovery=discovery)
                reports.append({'id':n['id'],'buscas':r['buscas'],'candidatos':[],'publicar':False})
                return list(discovery.pool.values())
            observation_failures=set();nonlocal_hits=[]
            def gemini_models():
                from src import gemini
                return list(gemini.MODELOS_LEVES)
            def af_observe(c,prompt):
                import io
                from src.v3.pacote_biblioteca import sha as file_sha
                if c.get('tipo')!='video':raise ValueError('E405-OBS-TIPO')
                if not CTX_STOCK(c) and c.get('fonte') not in ('nasa','nasa_video','archive_video','usgs_pagina','nps_gallery','biblioteca_v3') and (c.get('direitos')!='DECLARACAO_INDIVIDUAL_PENDENTE_AUDITORIA' or not list(Q.variants(c))):raise ValueError('E405-OBS-PROCEDENCIA')
                identity=(c.get('fonte'),c.get('source_id') or c.get('url'))
                if identity in observation_failures:raise ValueError('E405-OBS-AQUISICAO-JA-FALHOU')
                try:
                    if c.get('fonte')=='biblioteca_v3':
                        meta,im,p=RE.amostra(lib,c,probe=E.probe,frame=E.frame)
                    elif identity in acquired:
                        meta,im,p,receipt=acquired[identity];c.update(receipt)
                    else:
                        meta,im,p=Q.sample(c,assets,t,progressivo=True,min_video_px=FE.MIN_VIDEO_COMPOSITION_PX)
                        receipt={k:c[k] for k in ('recibo_nasa','recibo_archive','recibo_cientifico','recibo_usgs','recibo_nps','licenca','credito') if k in c}
                        acquired[identity]=(meta,im.copy(),p,receipt)
                    if file_sha(p)!=meta['sha256'] or min(meta['width'],meta['height'])<FE.MIN_VIDEO_COMPOSITION_PX:raise ValueError('E405-OBS-BYTES-OU-QUALIDADE')
                except Exception as exc:
                    # P15: only a non-transient failure marks the file for the session.
                    if not PV.transitoria(exc):observation_failures.add(identity)
                    raise
                if c.get('fonte')!='biblioteca_v3' and PF.licenca_documental(c,meta) is not None:
                    saved=lib.ingerir(p,{'titulo':c['titulo'],'desc':c.get('descricao',''),'url':meta['url_adquirida'],'pagina':c.get('pagina'),'fonte':c['fonte'],'wh':[meta['width'],meta['height']],'licenca_prova':'Revisao privada; direitos pendentes'})
                    saved_ids.add(saved['id'])
                    lib.gravar_analise(meta['sha256'],'documental:recibo:'+hashlib.sha256(str(c.get('pagina') or c.get('source_id')).encode()).hexdigest(),{'publicar':False,'direitos_aprovados':False,'aquisicao':meta,'fonte':c['fonte'],'pagina':c.get('pagina'),'licenca_declarada':c.get('licenca'),'credito_declarado':c.get('credito'),'recibos':{k:c[k] for k in ('recibo_nasa','recibo_archive','recibo_cientifico','recibo_usgs','recibo_nps','recibo_stock') if k in c}},origem='E258')
                dur=meta['duration_s'];images=[];span=min(3.8,dur-.15)
                end=max(0,dur-span-.05)
                starts=sorted(set(end*f for f in (.08,.5,.92)))
                # Each three-frame group matches the exact canonical window
                # duration and sampling fractions, never unrelated frames.
                for a in starts:
                    for fraction in (0,.5,.9):
                        frame=E.frame(p,a+span*fraction,width=min(768,meta['width'])).convert('RGB')
                        buf=io.BytesIO();frame.save(buf,format='JPEG',quality=85);images.append(buf.getvalue())
                # P05: persistent observation memory keyed by stable elements (file SHA,
                # exact windows and fractions, contract, models, registered factual
                # scope = the prompt built from the brief). A hint, never an approval.
                from src.v4.memoria_observacoes_e405 import chave as obs_key,registro as obs_record,reutilizavel
                key=obs_key(meta['sha256'],starts,span,(0,.5,.9),prompt,gemini_models())
                old=lib.analise(meta['sha256'],key)
                if reutilizavel(old,meta['sha256'],starts,dur):
                    nonlocal_hits.append(meta['sha256'])
                    return {'response':old['response'],'sha256':meta['sha256'],'starts_s':starts,'duration_s':dur}
                response=ask(prompt,images)
                lib.gravar_analise(meta['sha256'],key,obs_record(meta['sha256'],starts,span,dur,prompt,gemini_models(),response),origem='E405-P05')
                return {'response':response,'sha256':meta['sha256'],'starts_s':starts,'duration_s':dur}
            def af_inspect(c,n):
                if (c.get('fonte'),c.get('source_id') or c.get('url')) in observation_failures:return {'estado':'FALHA_AQUISICAO','motivo':'E405-OBS-AQUISICAO-JA-FALHOU'}
                # Portfolio alternatives are not yet selected cuts. Do not
                # reserve a source against a later, more central claim.
                old=(used_pages.copy(),used_sha.copy(),video_reservations.copy())
                used_pages.clear();used_sha.clear();video_reservations.clear()
                try:return inspect(c,n)
                finally:
                    used_pages.clear();used_pages.update(old[0]);used_sha.clear();used_sha.update(old[1]);video_reservations.clear();video_reservations.update(old[2])
            asset_first_result=AF.run(case,tri,local=lambda n:RE.candidatos(lib,n,limite=None),search=af_search,reference=A.referencias_video_commons,propose=ask,inspect=af_inspect,observe=af_observe,prepare=PF.preparar_cobertura,can_continue=lambda:fresh_ok() and calls<budget,register_order=lambda i,order:story_order.update({i:order}))
            tri=asset_first_result['triagem'];results=asset_first_result['cobertura']
            from src.v4.formatos import cobertura_documental as C
            for n,row in zip(tri,results):row['encaminhamento']=C.encaminhar(n,row)
            aggregate={'cobertura':results,'total':len(results),'resumo':{k:sum(x['estado']==k for x in results) for k in ('CANDIDATO_PRIVADO_REVISADO','LACUNA_PENDENTE','DELEGAR_ATLAS')},'consumo':{'visao':calls,'http':t.http,'bytes':t.bytes,'buscas':discovery.report()['provider_calls']},'publicar':False,'pronto_para_render':False}
            Q.write(out/'asset-first-discovery.json',asset_first_result['asset_first'])
        elif progressive:
            from src.v4 import acervo_v4 as A
            reports=[];states={};results_by_id={};total_search=0;local_checked=set();pages_checked=set();related_checked=set();reference_checked=set()
            curated=case.get('paginas_oficiais_curadas') or []
            if not isinstance(curated,list) or any(not isinstance(x,dict) or x.get('necessidade_id') not in {n['id'] for n in tri} for x in curated):raise ValueError('E263-CURADORIA')
            search_limit=float('inf') if livre else 32 if integral else 16
            post_preview=False
            def search_progress(n,limit,attempted,*,somente_video=False):
                nonlocal total_search
                if n['id'] not in local_checked:
                    local_checked.add(n['id'])
                    local=RE.candidatos(lib,n,limite=None) if discovery is not None else RE.candidatos(lib,n)
                    if revisar_acervo:local=[c for c in local if c.get('pista_historica') or c.get('pista_memoria_semantica') or c.get('pista_aquisicao_mesmo_escopo')]
                    if local:
                        r={'id':n['id'],'buscas':[],'candidatos':local,'biblioteca':[],'publicar':False,'pronto_para_render':False}
                        reports.append(r);return r
                if phase<0:return {'id':n['id'],'buscas':[],'candidatos':[],'biblioteca':[]}
                if livre and not (replay or revisar_acervo) and fresh_ok() and total_search<phase_limit:
                    routes=[('referencias_video_commons','commons_video_referencia',A.referencias_video_commons)]
                    if not somente_video:routes.append(('referencias_commons','commons_referencia',A.referencias_commons_documentadas))
                    for key,provider,resolver in routes:
                        if not n.get(key) or (n['id'],key) in reference_checked:continue
                        reference_checked.add((n['id'],key))
                        try:
                            refs=resolver(n)
                            state='OK' if refs else 'SEM_NOVOS_CANDIDATOS'
                        except (ValueError,RuntimeError,OSError):
                            refs=[];state='FALHA'
                        total_search+=1
                        rr={'id':n['id'],'buscas':[{'fonte':provider,'consulta':' | '.join(n[key]),'estado':state,'novos':len(refs),'retidos':len(refs)}],'candidatos':refs,'biblioteca':[],'publicar':False,'pronto_para_render':False}
                        if discovery is not None:
                            discovery.record('video' if key=='referencias_video_commons' else 'foto',provider,' | '.join(n[key]),refs,error=state=='FALHA')
                            discovery.yield_result(provider,len(refs))
                            for c in refs:discovery.add(c,n['id'])
                        reports.append(rr);return rr
                if discovery is not None and fresh_ok():
                    # Catalogues are explored once before per-need origin searches.
                    # Rights and action reviews remain in the canonical inspector.
                    nonlocal catalog_report
                    if catalog_report is None and not (replay or revisar_acervo) and (not preview_pending or post_preview):
                        from src.v4.fontes_catalogos_e405 import discover as discover_catalogs,acquisition_leads
                        queries=list(dict.fromkeys(q for item in tri for q in (item.get('pesquisa') or {}).get('consultas_en',[])))
                        catalog_report=discover_catalogs(queries,t)
                        Q.write(out/'catalogos-especializados-e405.json',catalog_report)
                        for c in acquisition_leads(catalog_report):discovery.add(c)
                    shared=discovery.candidates(n,video_only=somente_video)
                    if shared:
                        rr={'id':n['id'],'buscas':[],'candidatos':shared,'biblioteca':[],'origem':'POOL_DOCUMENTARIO_PENDENTE_REVISAO','publicar':False,'pronto_para_render':False}
                        reports.append(rr);return rr
                if integral and not (replay or revisar_acervo) and (not preview_pending or post_preview) and calls<budget and (phase,n['id']) not in related_checked:
                    from src.v4.formatos import fonte_relacionada_e317 as FR
                    related_checked.add((phase,n['id']))
                    related=FR.pista(n,case,tri,results_by_id,acquired,story_order,estado=states[n['id']])
                    if related:
                        rr={'id':n['id'],'buscas':[],'candidatos':[related],'biblioteca':[],'origem':'FONTE_RELACIONADA_PENDENTE_NOVA_REVISAO','publicar':False,'pronto_para_render':False}
                        reports.append(rr);return rr
                if not replay and not revisar_acervo and n['id'] not in pages_checked:
                    pages_checked.add(n['id'])
                    pages=[Q.candidato_pagina_usgs(x,n) for x in curated if x['necessidade_id']==n['id']]
                    if pages:
                        rr={'id':n['id'],'buscas':[],'candidatos':pages,'biblioteca':[],'origem':'PAGINAS_CURADAS_PENDENTES','publicar':False,'pronto_para_render':False}
                        reports.append(rr);return rr
                if replay or revisar_acervo or not fresh_ok() or total_search>=phase_limit:return {'id':n['id'],'buscas':[],'candidatos':[],'biblioteca':[]}
                # The no-vision preview run never acquires a master. Keep normal
                # resolution variants for any run that can inspect full media.
                preview_routes=preview_pending and not post_preview and (budget==0 or n['id'] in reserved) and not somente_video
                if discovery is not None and not preview_routes:
                    seed=seed_for(discovery,n,tri)
                    if seed:
                        # Use the existing transport, progress scheduler and
                        # factual inspector. Only the discovery query is broader.
                        broad={**n,'pesquisa':{**n['pesquisa'],'consultas_en':[seed],'consultas':[],'consultas_precisas':[]}}
                        rr=A.pesquisar_cobertura(broad,biblioteca=None,somente_video=somente_video,
                            max_buscas=min(2,limit,search_limit-total_search,phase_limit-total_search),max_candidatos=64,
                            progressivo=True,buscas_vistas=attempted,discovery=discovery)
                        rr['origem']='BUSCA_COMPARTILHADA_POR_ASSUNTO';rr['seed']=seed
                        total_search+=len(rr['buscas']);reports.append(rr)
                        if rr['buscas'] or rr['candidatos']:return rr
                r=A.pesquisar_cobertura(n,biblioteca=lib,pretriagem=preview_routes,somente_video=somente_video,max_buscas=min(limit,search_limit-total_search,phase_limit-total_search),max_candidatos=64,progressivo=True,buscas_vistas=attempted,**({'discovery':discovery} if discovery is not None else {}))
                total_search+=len(r['buscas']);reports.append(r);return r
            # First pass: one logical review for each obligation if available.
            # Second pass: pool all unused budget across unresolved obligations.
            # Restored cache is inspected across all obligations before fresh vision or remote discovery.
            # The same queue resumes cache misses; they are not semantic negatives.
            phases=((-1,0) if pack else (0,)) if livre and budget>0 else ((-1,0,1) if pack and not replay and not revisar_acervo else (0,1))
            for phase in phases:
                for index,n in enumerate(tri):
                    nid=n['id'];old=results_by_id.get(nid)
                    if old and old['estado']!='LACUNA_PENDENTE':continue
                    st=states.setdefault(nid,{})
                    start=calls
                    remaining=sum(x['necessidade']!='territorio' for x in tri[index:])
                    phase_limit=total_search if phase<0 else search_limit if phase else total_search+(4 if livre else (search_limit-total_search)//max(1,remaining))
                    if phase>=0:
                        R.reabrir_pendentes(st,novo_estagio=livre and phase==0 and bool(pack))
                    def inspect_progress(c,n):
                        cache_only=replay or phase<0 or nid in reserved or calls>=budget or (phase==0 and calls!=start)
                        d=inspect(c,n,cache_only=cache_only)
                        if c.get('revisao_adicional_possivel') or (phase<=0 and not replay and calls<budget and d.get('estado')=='ORCAMENTO' and c.get('fonte')=='biblioteca_v3'):
                            if c not in st.setdefault('rever',[]):st['rever'].append(c)
                        return d
                    row=R.cobertura_progressiva(n,search_progress,inspect_progress,
                        pode_buscar=lambda:(nid not in local_checked) or (fresh_ok() and phase>=0 and not replay and not revisar_acervo and (nid not in pages_checked or total_search<phase_limit or (integral and not preview_pending and calls<budget and n.get('papel_visual')=='consequencia' and (phase,nid) not in related_checked))),
                        pode_inspecionar=lambda:replay or (fresh_ok() and nid not in reserved and phase>=0 and calls<budget and (phase==1 or calls==start)),
                        max_buscas=search_limit,max_tentativas=float('inf') if livre else 24,parar_sem_progresso=livre,estado=st,
                        pode_reusar=lambda c:c.get('fonte')=='biblioteca_v3',priorizar_novos=phase==1 and n['evidencia_visual']=='movimento')
                    results_by_id[nid]=row
            budget=total_budget
            t.max_http,t.max_bytes=global_http,global_bytes
            results=[{**results_by_id[n['id']],'necessidade_id':n['id'],'fatos':n['fatos']} for n in tri]
            from src.v4.formatos import cobertura_documental as C
            for n,row in zip(tri,results):row['encaminhamento']=C.encaminhar(n,row)
            if preview_pending:
                from src.v4.pretriagem_documental import pendencias_do_fluxo,coletar_fila
                queues=pendencias_do_fluxo(tri,results,states)
                old_http,old_bytes=t.max_http,t.max_bytes
                if chain_previews:
                    queues=[q for q in queues if q[0]['id'] in reserved]
                    # Keep one transfer per reserved need for the selected
                    # final asset. Unused reservation is returned below.
                    final_http=len(queues) if livre else min(len(queues),max(0,old_http-t.http)//2)
                    final_bytes=26_000_000*len(queues) if livre else min(26_000_000*len(queues),max(0,old_bytes-t.bytes)//2)
                else:final_http=final_bytes=0
                t.max_http=min(old_http-final_http,t.http+(max(12,3*len(queues)) if livre else 12))
                t.max_bytes=min(old_bytes-final_bytes,t.bytes+(max(9_000_000,3_000_000*len(queues)) if livre else 9_000_000))
                def preview_board(n,c,v,im,digest,index):
                    name='pretriagem-'+hashlib.sha256(n['id'].encode()).hexdigest()[:12]+'-'+str(index)+'.jpg'
                    im.thumbnail((960,720));im.save(out/name,quality=90)
                    return {'necessidade_id':n['id'],'mostrar':n['mostrar'],'pagina':c['pagina'],'source_id':c.get('source_id'),'consulta_origem':c.get('consulta_origem'),'preview_url':v['url'],'preview_sha256':digest,'folha':name,'estado':'PRETRIAGEM_PENDENTE','publicar':False}
                try:preview_report=coletar_fila(queues,t,preview_board)
                finally:t.max_http,t.max_bytes=old_http,old_bytes
                if review_previews:
                    from src.v4.pretriagem_documental import revisar_folhas_lote
                    needs_by_id={n['id']:n for n in tri}
                    before_preview_calls=calls
                    for row in sorted(preview_report,key=lambda x:x['id'] not in reserved):
                        n=needs_by_id[row['id']]
                        if chain_previews and n['id'] not in reserved:continue
                        if not row['amostras'] or n['necessidade']!='registro':continue
                        if not fresh_ok() or calls>=budget or (chain_previews and budget-calls<2):
                            preview_review_status.append({'id':n['id'],'estado':'ORCAMENTO_PENDENTE'});continue
                        try:
                            observations=revisar_folhas_lote(n,row['amostras'],out,ask)
                            preview_observations.extend(observations)
                            preview_review_status.append({'id':n['id'],'estado':'PISTAS_OBSERVADAS'})
                        except Exception as e:preview_review_status.append({'id':n['id'],'estado':'REVISAO_PENDENTE','motivo':str(e)[:160]})
                    preview_vision=calls-before_preview_calls
                    if chain_previews:
                        from src.v4.pretriagem_documental import escolhas_observadas,candidato_priorizado,revisar_prioridade
                        observations={'case':caseid,'publicar':False,'direitos_aprovados':False,'observacoes':preview_observations}
                        choices=escolhas_observadas(spec,{'publicar':False,'necessidades':preview_report},observations,out)
                        byid={r['id']:r['amostras'] for r in preview_report}
                        choice_byid={x['id']:x for x in choices['selecao']}
                        for i,n in enumerate(tri):
                            if n['id'] not in reserved or results[i]['estado']!='LACUNA_PENDENTE':continue
                            choice=choice_byid.get(n['id'])
                            if not choice or calls>=budget or not fresh_ok():
                                chain_status.append({'id':n['id'],'estado':'SEM_PRIORIDADE_OU_SALDO','publicar':False});continue
                            try:
                                c=candidato_priorizado(n,choice,byid[n['id']],states[n['id']]['pendentes'])
                                fresh=A.resolver_foto_commons(c['pagina'],c['source_id'])
                                # The preview is not a final variant. Preserve
                                # provenance and refresh provider-declared sizes.
                                c.update(fresh)
                                # One formal call per chosen asset before any
                                # refinements: protect later obligations.
                                ceiling=budget;budget=min(budget,calls+1)
                                try:results[i]=revisar_prioridade(n,results[i],c,inspect,lambda:calls<budget)
                                finally:budget=ceiling
                                chain_status.append({'id':n['id'],'estado':results[i]['estado'],'publicar':False})
                            except Exception as e:
                                chain_status.append({'id':n['id'],'estado':'REVISAO_PENDENTE','motivo':str(e)[:160],'publicar':False})
                        if auto_chain and calls < budget and not livre:
                            # A provider without a thumbnail remains eligible for ordinary review.
                            # Never retry a thumbnail rejected by the observer as a master here.
                            for i, n in enumerate(tri):
                                if n['id'] not in reserved or results[i]['estado'] != 'LACUNA_PENDENTE':
                                    continue
                                state = states[n['id']]
                                observed_pages = {ob['pagina'] for ob in preview_observations if ob['id'] == n['id']}
                                for candidate in R.ordenar_candidatos(n, state['pendentes']):
                                    key = (candidate.get('fonte'), candidate.get('source_id') or candidate.get('url'))
                                    if key in state['vistos'] or candidate.get('pagina') in observed_pages:
                                        continue
                                    if calls >= budget or not fresh_ok() or results[i]['estado'] != 'LACUNA_PENDENTE':
                                        break
                                    state['vistos'].add(key)
                                    results[i] = revisar_prioridade(n, results[i], candidate, inspect, lambda: calls < budget)
                        for n,row in zip(tri,results):row['encaminhamento']=C.encaminhar(n,row)
            if livre and budget>0 and fresh_ok():
                # Resume the SAME queues, including stills with no useful preview.
                # Every unresolved obligation gets a turn before any receives
                # another. A failed preview is not proof of absent real media.
                post_preview=True;phase=1
                for n,row in zip(tri,results):
                    nid=n['id'];st=states[nid]
                    results_by_id[nid]=row
                    st['rodadas']=row.get('rodadas',[])
                    # Formal preview review already attempted these exact assets.
                    for rr in st['rodadas']:
                        if rr.get('pesquisa',{}).get('origem')=='PREVIA_OBSERVADA':
                            for cc in rr['pesquisa']['candidatos']:
                                st.setdefault('vistos',set()).add((cc.get('fonte'),cc.get('source_id') or cc.get('url')))
                    # Only explicit negative preview decisions are skipped.
                    declined={o['pagina'] for o in preview_observations if o['id']==nid and o['decisao']=='NAO_PRIORIZAR'}
                    for cc in st.get('pendentes',[]):
                        if cc.get('pagina') in declined:st.setdefault('vistos',set()).add((cc.get('fonte'),cc.get('source_id') or cc.get('url')))
                    if nid in reserved and row['estado']=='LACUNA_PENDENTE':
                        # First real master-review wave, not another preview.
                        st.pop('lotes_vazios',None);st.pop('lotes_negativos',None)
                    st['pendentes']=[cc for cc in st.get('pendentes',[]) if (cc.get('fonte'),cc.get('source_id') or cc.get('url')) not in st.get('vistos',set())]
                for n in R.ondas_pendentes(tri,results_by_id,states,lambda:fresh_ok() and calls<budget):
                    nid=n['id'];st=states[nid];start=calls
                    phase_limit=total_search+4
                    R.reabrir_pendentes(st)
                    attempted=sum(r['cobertura']['tentativas'] for r in st.get('rodadas',[]))
                    def turn_inspect(c,need):
                        d=inspect(c,need,cache_only=not fresh_ok() or calls>=budget)
                        if c.get('revisao_adicional_possivel'):
                            if c not in st.setdefault('rever',[]):st['rever'].append(c)
                        return d
                    row=R.cobertura_progressiva(n,search_progress,turn_inspect,
                        pode_buscar=lambda:not revisar_acervo and fresh_ok() and calls<budget and total_search<phase_limit,
                        pode_inspecionar=lambda:fresh_ok() and calls<budget and calls-start<2,
                        max_buscas=search_limit,max_tentativas=attempted+4,parar_sem_progresso=True,estado=st,
                        pode_reusar=lambda c:c.get('fonte')=='biblioteca_v3',priorizar_novos=n['evidencia_visual']=='movimento')
                    results_by_id[nid]={**row,'necessidade_id':nid,'fatos':n['fatos']}
                results=[results_by_id[n['id']] for n in tri]
                for n,row in zip(tri,results):row['encaminhamento']=C.encaminhar(n,row)
                phase_limit=search_limit
            # E308: a structurally approved photo can still be an editorial
            # fallback. Reuse the same queue, receipts, counters and authorization.
            if integral and not (replay or revisar_acervo) and (not preview_pending or auto_chain):
                from src.v4.formatos import replanejamento_e308 as RP
                report={'case':case,'triagem':tri,'cobertura':results,'publish':False}
                snapshots=[];recovery_diagnostics=[]
                from src.v4.formatos import recuperacao_cache_e333 as RC
                def alternative(n):
                    snapshots.append((used_pages.copy(),used_sha.copy(),video_reservations.copy()))
                    nid=n['id']
                    if n.get('evidencia_visual')=='movimento':
                        RJ.liberar_reserva_individual(nid,video_reservations,used_pages,used_sha)
                        old=next((row for row in results if row['necessidade_id']==nid),{})
                        candidate=RC.selecionado(old)
                        if candidate:
                            h=candidate['aquisicao']['sha256']
                            cached=lib.analise(h,cache_documental(n)) or {}
                            def reserve(need,c):
                                res=RJ.propor(need,c,c['selecao_janela'],c['decisao'])
                                if not RJ.compativel(res,video_reservations,pages=used_pages,hashes=used_sha):return False
                                video_reservations[nid]=res
                                used_sha.add(res['sha256']);used_pages.add(res['pagina'])
                                return True
                            recovered=RC.recuperar_reservada(n,old,E.frame,reserve,historicas=cached.get('janelas',[]),diagnosticos=recovery_diagnostics)
                            if recovered:return recovered
                    return RP.fila_alternativa(n,states[nid],
                        lambda need,limit,attempted:search_progress(need,limit,attempted,somente_video=True),
                        lambda c,need:inspect(c,need,cache_only=calls>=budget),
                        pode_buscar=lambda:fresh_ok() and total_search<search_limit and calls<budget,
                        pode_inspecionar=lambda:fresh_ok() and calls<budget,
                        pode_reusar=lambda c:c.get('fonte')=='biblioteca_v3')
                def finish(accept):
                    pages,hashes,reservations=snapshots.pop()
                    if not accept:
                        used_pages.clear();used_pages.update(pages)
                        used_sha.clear();used_sha.update(hashes)
                        video_reservations.clear();video_reservations.update(reservations)
                # Recover exact-action refusals before optional photo upgrades.
                # Same queue, shared remaining budgets, transactional reservations.
                replanejamento=RP.reparar_acoes(report,lambda r:PF.preparar_cobertura(r,case),alternative,finish)
                if recovery_diagnostics:
                    replanejamento.append({'estado':'DIAGNOSTICO_RECUPERACAO_LOCAL','tentativas':recovery_diagnostics,'publicar':False,'aprovacao_editorial':False})
                if any(n.get('preferencia_midia')=='video_preferencial' for n in tri):
                    replanejamento.extend(RP.replanejar(report,lambda r:PF.preparar_cobertura(r,case),alternative,finish))
                for n,row in zip(tri,results):row['encaminhamento']=C.encaminhar(n,row)
            if discovery is not None and catalog_report is None and fresh_ok() and any(r['estado']=='LACUNA_PENDENTE' for r in results):
                from src.v4.fontes_catalogos_e405 import discover as discover_catalogs
                missing={r['necessidade_id'] for r in results if r['estado']=='LACUNA_PENDENTE'}
                queries=list(dict.fromkeys(q for n in tri if n['id'] in missing for q in (n.get('pesquisa') or {}).get('consultas_en',[])))
                Q.write(out/'catalogos-especializados-e405.json',discover_catalogs(queries,t))
            aggregate={'cobertura':results,'total':len(results),'resumo':{k:sum(x['estado']==k for x in results) for k in ('CANDIDATO_PRIVADO_REVISADO','LACUNA_PENDENTE','DELEGAR_ATLAS')},'consumo':{'visao':calls,'http':t.http,'bytes':t.bytes,'buscas':total_search},'publicar':False,'pronto_para_render':False}
        elif adaptive:
            reports=[];consulted=set()
            def search(n,limit):
                local=RE.candidatos(lib,n) if pack else []
                if local and n['id'] not in consulted:
                    consulted.add(n['id'])
                    r={'id':n['id'],'estado':'REVISAR_ORIGINAIS_LOCAIS','buscas':[],
                       'candidatos':local,'biblioteca':[],'pronto_para_render':False,'publicar':False}
                else:
                    consulted.add(n['id'])
                    r=D.pesquisar_triagem([n],biblioteca_global=lib,max_buscas=limit)[0]
                    r['candidatos']=local+r['candidatos']
                reports.append(r);return r
            if multi:
                from src.v4.formatos import cobertura_documental as C
                from contextlib import contextmanager
                @contextmanager
                def limitar(http,bytes_):
                    old=(t.max_http,t.max_bytes)
                    t.max_http=min(old[0],http);t.max_bytes=min(old[1],bytes_)
                    try:yield
                    finally:t.max_http,t.max_bytes=old
                aggregate=C.cobrir(tri,search,inspect,lambda:{'visao':calls,'http':t.http,'bytes':t.bytes},
                    max_visao=budget,max_http=t.max_http,max_bytes=t.max_bytes,limitar_aquisicao=limitar)
                results=aggregate['cobertura']
            else:
                for n in tri:
                    results.append(R.cobertura_adaptativa(n,search,inspect,
                        lambda phase:calls<(1 if phase==0 else budget) and t.http<t.max_http and t.bytes<t.max_bytes))
        else:
            reports=D.pesquisar_triagem(tri,biblioteca_global=lib,max_buscas=8)
            for n,r in zip(tri,reports):
                results.append(D.revisar_cobertura_documental(n,r,inspect,max_candidatos=6))
    finally:
        if progressive and not replay:
            lib.exportar_manifesto(out/'manifesto-revisoes.jsonl')
            (out/'ids-adquiridos.json').write_text(json.dumps(sorted(saved_ids)))
            for mid in sorted(saved_ids):checkpoints.atualizar(mid)
            checkpoint_rows.extend(checkpoints.linhas())
        lib.fechar()
    if preview_pending:Q.write(out/'pretriagem-pendente.json',{'publicar':False,'direitos_aprovados':False,'visao':0,'cobertura_nova':0,'necessidades':preview_report})
    if review_previews:Q.write(out/'observacoes-previas.json',{'case':caseid,'publicar':False,'direitos_aprovados':False,'observacoes':preview_observations,'visao':preview_vision,'cobertura_nova':0,'status':preview_review_status,'encadeamento':chain_status,'reservadas':sorted(reserved)})
    if discovery is not None:
        Q.write(out/'descoberta-compartilhada.json',discovery.report())
        if asset_first_result is not None:
            from src.v4.formatos import asset_first_e405 as AF
            Q.write(out/'diagnostico-editorial-e405.json',AF.choose(asset_first_result,case,PF.preparar_cobertura)[4])
        elif case.get('chapters'):Q.write(out/'diagnostico-editorial-e405.json',editorial_diagnostic(case,results))
    from scripts.relatorio_documental_e405 import write_standard
    write_standard(out/'revisao.json',{'case':case,'triagem':tri,'pesquisa':reports,'cobertura':results,
        **({'asset_first':asset_first_result['asset_first']} if asset_first_result is not None else {}),
        **({'diretor_aquisicao':{**{k:relatorio_diretor[k] for k in ('autoridade','laco_legado_executado','plano_global','parada','contadores','persistencia','deficit_temporal_estimado_s')},
                                 'fases_s':(relatorio_diretor.get('telemetria') or {}).get('fases_s')}} if relatorio_diretor is not None else {}),
        'tempos_e407':{k:round(v,2) for k,v in tempos_e407.items()},
        'restauracao':rest,'rede_aquisicao':t.resumo(),'visao_chamadas_logicas':calls,
        'visao_limite':None if livre and budget==float('inf') else budget,'politica_recursos':'CONTABILIZACAO_SEM_COTA' if livre else 'COTA_LEGADA','provedor_interrompido':provider_stopped,'provedor_falhas':provider_route.resumo(),'telemetria_visao':telemetry,'reusos_analises':cache_hits,'reusos_observacoes_pixels':len(nonlocal_hits) if 'nonlocal_hits' in locals() else 0,'reusos_ids':reuse_ids,'angulos_adiados':deferred_angles,'checkpoints':checkpoint_rows,'modo_adaptativo':adaptive,'modo_progressivo':progressive,'modo_replay_privado':replay,'modo_somente_acervo':somente_acervo,'modo_revisar_acervo':revisar_acervo,'modo_multicenas':multi,'modo_qualidade':qualidade,'replanejamento_editorial':replanejamento,'cobertura_documentario':aggregate,'reuso_bytes_validado':reuses>0,'reusos_bytes':reuses,'publish':False,'pronto_para_render':False})
    for i,(c,ims,verdict) in enumerate(boards):
        board=Image.new('RGB',(1080,380*len(ims)+45),'#101c28');d=ImageDraw.Draw(board)
        d.text((12,10),verdict+' | '+c['aquisicao']['sha256'][:12],fill='white')
        for j,im in enumerate(ims):
            im=im.copy();im.thumbnail((1040,340));y=45+j*380
            board.paste(im,((1080-im.width)//2,y));d.text((12,y+344),f'Amostra {j+1} - {c["tipo"]} - revisao privada',fill='white')
        board.save(out/f'revisao-{i+1}.jpg',quality=94)
    print('E247 COVERAGE',caseid,'vision',calls,'boards',len(boards),'states',[r['estado'] for r in results],flush=True)

if __name__=='__main__':main()
