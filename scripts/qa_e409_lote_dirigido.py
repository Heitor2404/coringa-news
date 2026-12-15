"""One owner-authorized, bounded E409 recovery. Existing accounting books,
exact Commons references, no paid fallback, no new narration or full film.
A candidate never earns coverage by metadata; canonical review and planner
remain authoritative. Immutable originals and all new bytes stay private.
"""
import json,os,sys,hashlib,zipfile,subprocess
from pathlib import Path
from scripts import qa_e409_laboratorio_integrado as L
from scripts import qa_e409_instalacao_real as M
from scripts import ensaio_pos_voz_e407 as E
from scripts import recuperacao_editorial_e408 as U
ROOT=E.ROOT
OUT=Path('stage_documental/e409-directed')
REQ=ROOT/'docs/arquitetura/execucoes/E409_LOTE_COMERCIAL_20261214.json'
BOOK='e405-validacao-tibete-avioes'
EXPECTED={"schema":"coringa.e409.directed_recovery.private.v1","authorization_record":"2026-12-14 21:16 BRT — Heitor: Prossiga com velocidade (após proposta de aquisição e revisão visual dirigida do Tibete e registro comercial de Tonga/Aral; sem nova voz ou publicação)","case":"tibete_avioes","source_run":48637421190,"source_commit":"33a6ceeb21a3","map_release":482480417,"reference_file":"benchmarks/e409/tibete_reparo_referencias.json","max_reference_files":11,"max_vision_calls":11,"max_download_bytes":120000000,"paid_api_allowed":False,"new_voice":False,"render_movie":False,"publish":False,"commercial_preparation":["hunga_tonga_2022","mar_de_aral"]}
def read(p):return json.loads(Path(p).read_text())
def write(p,x):U.write(Path(p),x)
def authorize():
    M.guard()
    if os.getenv('GITHUB_EVENT_NAME')!='push' or os.getenv('GITHUB_RUN_ATTEMPT')!='1' or read(REQ)!=EXPECTED:
        raise ValueError('E409-DIRECTED-AUTHORIZATION')
    sha=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    event=read(os.environ['GITHUB_EVENT_PATH'])
    if sha!=os.getenv('GITHUB_SHA') or event.get('after')!=sha or event.get('forced') or event.get('ref')!=M.REF:
        raise ValueError('E409-DIRECTED-LAUNCH')
    if subprocess.check_output(['git','diff','--name-status',sha+'^',sha,'--',str(REQ.relative_to(ROOT))],text=True).strip()!='A\t'+str(REQ.relative_to(ROOT)):
        raise ValueError('E409-DIRECTED-SINGLE-REQUEST')
    return EXPECTED

def refs():
    q=read(ROOT/EXPECTED['reference_file'])
    if q.get('caso')!=M.CASE or q.get('publicar') is not False or q.get('coverage_credit') is not False:
        raise ValueError('E409-DIRECTED-REF-SCOPE')
    n=q['necessidades']
    if set(n)!={'n11_2','n1_2','dyn-f2-2','n9_2'} or sum(len(v['referencias_fotos_commons']) for v in n.values())>EXPECTED['max_reference_files']:
        raise ValueError('E409-DIRECTED-REF-LIMIT')
    return n

def acquire():
    authorize();OUT.mkdir(parents=True,exist_ok=True)
    M.restore();L.restore_inputs(locator=True)
    from src.v4 import acervo_v4 as A,reserva_aquisicao as R
    from src.v4.aquisicao_documental import Transporte
    from scripts.reserva_cofre_e404 import Store,run_reserved
    from scripts import qa_pesquisa_documental_e246 as Q
    from src.v4.formatos import ponte_cobertura_filme as PF
    report=read(L.INPUT/'revisao.json')
    needs=PF.necessidades_com_referentes(report,report['case'])
    rows={r['necessidade_id']:r for r in report['cobertura']}
    hold=read(ROOT/'docs/arquitetura/PORTAO_CONSOLIDACAO_E405.json')
    private=hold['private_validation']
    if hold['production_hold'] is not True or hold['publication_allowed'] is not False or private['paid_api_allowed'] is not False or private['cases'][M.CASE]['acquisition']!=BOOK:
        raise ValueError('E409-DIRECTED-BOOK-SCOPE')
    store=Store.connect(BOOK,os.environ['GH_TOKEN']);state,_=store.read()
    if state.get('politica')!='CONTABILIZACAO_SEM_COTA' or R.totals(state)['blocked']:
        raise ValueError('E409-DIRECTED-BOOK')
    results=[]
    def persist():write(OUT/'acquisition.json',{'publish':False,'base_report_sha256':E.sha(L.INPUT/'revisao.json'),'rows':results})
    def work(t):
        t.max_bytes=EXPECTED['max_download_bytes']
        for nid,entry in refs().items():
            n=needs.get(nid);row=rows.get(nid)
            if not n or not row or row.get('bloqueio_factual') or n.get('necessidade')!='registro' or n.get('evidencia_visual')=='movimento':
                results.append({'need':nid,'status':'NEED_NOT_ELIGIBLE_FOR_PHOTO'});persist();continue
            try:candidates=A.referencias_fotos_commons({**n,'referencias_fotos_commons':entry['referencias_fotos_commons']})
            except Exception as exc:
                results.append({'need':nid,'status':'METADATA_FAILED','reason':type(exc).__name__});persist();continue
            prior={(c.get('fonte'),c.get('source_id')) for c in U.candidatos(row)}
            for c in candidates[:len(entry['referencias_fotos_commons'])]:
                rec={'need':nid,'status':'PENDING','candidate':c}
                results.append(rec)
                try:
                    if (c.get('fonte'),c.get('source_id')) in prior:
                        rec['status']='ALREADY_REVIEWED_OR_ACQUIRED';continue
                    meta,im,p=Q.sample(c,OUT/'originais',t,progressivo=True,necessidade=n)
                    c.update(aquisicao=meta,local_source=str(p))
                    if E.sha(p)!=meta['sha256'] or PF.licenca_documental(c,meta) is None:
                        raise ValueError('E409-DIRECTED-RECEIPT')
                    rec['status']='BYTES_VERIFIED_SEMANTICS_PENDING'
                except Exception as exc:rec.update(status='ACQUISITION_FAILED',reason=type(exc).__name__+':'+str(exc)[:120])
                finally:persist()
        return t.resumo()
    try:
        consumption=run_reserved(store,'e409-directed-'+os.environ['GITHUB_RUN_ID']+'-1',None,work,
            transport_factory=lambda max_bytes:Transporte(max_bytes=max_bytes,max_http=44,max_wait=25,max_elapsed=360))
        write(OUT/'acquisition-consumption.json',consumption)
    finally:persist()
    print('E409 directed acquisition:',json.dumps({'verified':sum(x['status']=='BYTES_VERIFIED_SEMANTICS_PENDING' for x in results),'rows':len(results)}),flush=True)

def review():
    authorize()
    from src import caixa
    from src.v4 import orcamento_visao as OV
    from src.v4.formatos import revisao_documental as R,ponte_cobertura_filme as PF
    from scripts.qa_pixels_finais_e405 import accounted_ask
    from PIL import Image
    a=read(OUT/'acquisition.json')
    if a.get('publish') is not False or a.get('base_report_sha256')!=E.sha(L.INPUT/'revisao.json'):
        raise ValueError('E409-DIRECTED-ACQUISITION-BINDING')
    report=read(L.INPUT/'revisao.json');needs=PF.necessidades_com_referentes(report,report['case'])
    if os.getenv('CORINGA_AUTORIZACAO_VISAO')!=BOOK:raise ValueError('E409-DIRECTED-VISION-BOOK')
    events=[];calls=0;stopped=False
    def ask(prompt,images):
        nonlocal calls,stopped
        if stopped or calls>=EXPECTED['max_vision_calls']:raise ValueError('E409-DIRECTED-VISION-LIMIT')
        calls+=1
        try:return accounted_ask(prompt,images)
        except Exception:stopped=True;raise
    def persist():
        write(OUT/'review.json',{'publish':False,'base_report_sha256':a['base_report_sha256'],
              'calls':calls,'stopped':stopped,'events':events})
    try:
        if not any(x['status']=='BYTES_VERIFIED_SEMANTICS_PENDING' for x in a['rows']):return
        balance=OV.saldo(BOOK)
        if caixa.faturamento('gemini')!='cota' or balance.get('politica')!='CONTABILIZACAO_SEM_COTA' or balance.get('reservas_nao_liquidadas'):
            stopped=True;raise ValueError('E409-DIRECTED-RESOURCE')
        for row in a['rows']:
            if stopped or calls>=EXPECTED['max_vision_calls']:break
            if row['status']!='BYTES_VERIFIED_SEMANTICS_PENDING':continue
            n=needs[row['need']];c=row['candidate'];meta=c['aquisicao'];p=Path(c['local_source'])
            e={'need':n['id'],'candidate':c,'status':'FAILED'}
            events.append(e)
            try:
                if not p.resolve().is_relative_to((OUT/'originais').resolve()) or E.sha(p)!=meta['sha256'] or PF.licenca_documental(c,meta) is None:
                    raise ValueError('E409-DIRECTED-BYTES')
                with Image.open(p) as raw:im=raw.convert('RGB');im.thumbnail((1280,1280))
                m={'id':c.get('source_id'),'expected_sha256':meta['sha256'],'width':meta['width'],'height':meta['height'],'duration_s':None,'local_source':str(p)}
                q=R.revisar_foto(m,im,n,ask);d=R.decidir(n,c,q,tipo='foto')
                c.update(revisao=q,decisao=d);e['status']=d['estado']
                e['geometry_area']=PF.ocupacao_cinematografica({'kind':'photo','candidate':c,'need':n,'framing':None})
            except Exception as exc:e['reason']=type(exc).__name__
            finally:persist()
    finally:
        persist()
        print('E409 directed review:',json.dumps({'calls':calls,'approved':sum(x['status']=='PERTINENTE_PRIVADO' for x in events),'stopped':stopped}),flush=True)

def merge(stage):
    from src.v4.formatos import revisao_documental as R,ponte_cobertura_filme as PF
    p=stage/'revisao.json';report=read(p);q=read(OUT/'review.json')
    if q.get('publish') is not False or q.get('base_report_sha256')!=E.sha(p):
        raise ValueError('E409-DIRECTED-REVIEW-BINDING')
    needs=PF.necessidades_com_referentes(report,report['case']);rows={r['necessidade_id']:r for r in report['cobertura']}
    added=0
    for e in q['events']:
        if e['status']!='PERTINENTE_PRIVADO':continue
        n=needs[e['need']];row=rows[n['id']];c=e['candidate'];a=c['aquisicao'];f=Path(c['local_source'])
        if row.get('bloqueio_factual') or not f.resolve().is_relative_to((OUT/'originais').resolve()) or E.sha(f)!=a['sha256'] or R.decidir(n,c,c['revisao'],tipo='foto')!=c['decisao'] or PF.licenca_documental(c,a) is None:
            raise ValueError('E409-DIRECTED-REVALIDATION')
        if any((x.get('aquisicao') or {}).get('sha256')==a['sha256'] for x in U.candidatos(row)):continue
        row.setdefault('rodadas',[]).append({'rodada':len(row.get('rodadas',[]))+1,'pesquisa':{'id':n['id'],'buscas':[],'candidatos':[c]},'cobertura':{'tentativas':1,'trilha':[]}})
        row['estado']='CANDIDATO_PRIVADO_REVISADO'
        if not row.get('selecionado'):row['selecionado']=[c['fonte'],c.get('source_id') or c['url']]
        added+=1
    write(p,report)
    return {'new_reviewed_candidates':added,'publish':False}

def plan():
    authorize()
    q=read(OUT/'review.json')
    if not any(e['status']=='PERTINENTE_PRIVADO' for e in q['events']):
        print('E409 directed replan skipped: no new reviewed evidence',flush=True);return
    L.main(extra=merge)

def archive():
    if not OUT.is_dir():return
    dest=OUT/'directed-private.zip'
    with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for p in OUT.rglob('*'):
            if p.is_file() and p!=dest:z.write(p,p.relative_to(OUT).as_posix())
if __name__=='__main__':{'acquire':acquire,'review':review,'plan':plan,'archive':archive}[sys.argv[1]]()
