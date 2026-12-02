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
        or m.get('publish') is not False or m.get('origin')!='INSPECAO_ASSISTIDA_PRIVADA'
        or m.get('require_clean_editorial') is not True or m.get('restore') is not None
        or not re.fullmatch('[a-z0-9_]{1,40}',str(m.get('id','')))
        or not isinstance(m.get('scope'),str) or len(m['scope'])<25):
        raise ValueError('E405-ATLAS-ESCOPO')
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
    from scripts import qa_atlas_multiscale as G,qa_documentario_geografia_e219 as Geo,formatos_raster as R
    from src.v4.formatos import ponte_mapa_atlas as B
    dest=Path('stage_atlas/e405-integral')/m['case_id']/n['id'];dest.mkdir(parents=True,exist_ok=True)
    old=Geo.MAP;Geo.MAP=dest
    try:
        with R.transporte_documental(transport):
            acquired=G.adquirir_bases(m)
        ch,p,cam=G.resolver(m,acquired,m['duration_s'])
        Geo.write(dest/'planejamento.json',{'publish':False,'scope':m['scope'],'source':m['fonte_localizacao'],'region_source':m['fonte_regiao'],'camera':cam,'rasters':acquired['metas'],'review':m})
        clip,proof=Geo.mapclip(ch,m['duration_s'],plano_resolvido=p,documentary_layout=True)
    finally:Geo.MAP=old
    qproof=json.loads(proof.read_text())
    if qproof.get('editorial_title_baked') is not False:raise ValueError('E405-ATLAS-LAYOUT')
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
        if n.get('necessidade')!='lacuna_explicativa' or row.get('estado')!='LACUNA_PENDENTE':continue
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

def prepare(report,operation,root,*,map_producer,fetch):
    case=report['case'];cid=case['id']
    if report.get('publish') is not False or operation.get('publish') is not False or operation.get('case_id')!=cid or operation.get('authorization',{}).get('mode')!='private_validation':
        raise ValueError('E405-ENTREGAS-ESCOPO')
    rows={r['necessidade_id']:r for r in report['cobertura']};needs={n['id']:n for n in report['triagem']}
    if len(rows)!=len(report['cobertura']) or len(needs)!=len(report['triagem']) or set(rows)!=set(needs):raise ValueError('E405-ENTREGAS-IDS')
    specs=case.get('atlas_reviews') or []
    if len({m['need_id'] for m in specs})!=len(specs) or any(m['need_id'] not in needs for m in specs):raise ValueError('E405-ATLAS-IDS')
    spec={m['need_id']:m for m in specs}
    atlas={};audit=[]
    for i,n in needs.items():
        if rows[i]['estado']!='DELEGAR_ATLAS':continue
        if i not in spec:audit.append({'id':i,'status':'SEM_GEOGRAFIA_REVISADA'});continue
        try:
            m=review_scope(n,spec[i],cid)
            atlas[i]=map_producer(n,m,root,operation)
            audit.append({'id':i,'status':'COMPROVANTE_GERADO'})
        except (ValueError,RuntimeError,OSError,AssertionError,subprocess.SubprocessError) as exc:
            audit.append({'id':i,'status':'ATLAS_BLOQUEADO','reason':str(exc)[:200]})
    reviews=case.get('revisoes_complemento') or {}
    sources,ar=registered_sources(report,reviews,root,fetch)
    packets,decision=E.selecionar_registrados(report,reviews,sources)
    return {'atlas':atlas,'complementos_revisados':list(packets.values())},{'publish':False,'case_id':cid,'atlas':audit,'restauracao_complementos':ar,'complementos':decision,'visual_approval':'PENDING','render_authorized':False}

def main():
    from scripts.operacao_integral_e405 import select
    from scripts.qa_e4024_mixed import acquire
    from scripts.qa_clean_compositor_e4022 import gh,COFRE
    root=Path(sys.argv[1]);target=root/'entregas_verificadas.json';target.unlink(missing_ok=True)
    op=json.loads((root/'operacao.json').read_text());report=json.loads((root/'revisao.json').read_text())
    # Rebind exact registered spec and case, not arbitrary workflow input.
    chosen=select(op['case_id'],mode='private_validation')
    if op['spec_sha256']!=chosen['spec_sha256'] or report['case']!=next(c for c in json.loads(Path(chosen['spec']).read_text())['cases'] if c['id']==op['case_id']):raise ValueError('E405-ENTREGAS-SPEC')
    if gh('api','repos/'+COFRE,'--jq','.private and (.id == 1454059520)')!='true':raise ValueError('E405-ENTREGAS-COFRE')
    deliveries,audit=prepare(report,op,root,map_producer=reserved_map,fetch=acquire)
    (root/'roteamento-entregas.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))
    target.write_text(json.dumps(deliveries,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
