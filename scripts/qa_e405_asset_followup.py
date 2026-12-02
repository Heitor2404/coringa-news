"""Recover the actual source receipts and target missing official sources.
No visual approval, no render, no coverage credit, no repeat of acquired clips.
"""
import json,os,sys,subprocess,hashlib,base64
from pathlib import Path
from urllib.parse import urljoin,urlsplit
from bs4 import BeautifulSoup
from scripts import qa_e405_asset_first as A,portao_validacao_privada_e405 as G,espelhar_revisao_cofre as M
from scripts.reserva_cofre_e404 import Store,run_reserved
from src.v4 import reserva_aquisicao as R
from src.v4.aquisicao_documental import Transporte
from src.v3 import previa_telegram as TG
RUN=46898235381
NOAA='https://oceanservice.noaa.gov/education/tutorial_estuaries/est05_circulation.html'
TVA='https://commons.wikimedia.org/wiki/File:Hydroelectric_dam_animation.ogv'
TVA_MEDIA='https://upload.wikimedia.org/wikipedia/commons/3/3b/Hydroelectric_dam_animation.ogv'

def prior(cid,root):
    tag='review-e405-asset-first-'+cid.replace('_','-')+f'-{RUN}-1'
    args=['gh','release','view',tag,'--repo',M.REPO,'--json','isDraft,assets']
    release=json.loads(subprocess.check_output(args,timeout=60))
    if release['isDraft'] is not True:raise ValueError('ASSET-FIRST-DRAFT')
    def restore(name):
        if not any(x['name']==name for x in release['assets']):raise ValueError('ASSET-FIRST-MISSING-ASSET')
        subprocess.run(['gh','release','download',tag,'--repo',M.REPO,'--pattern',name,'--dir',str(root)],check=True,timeout=120)
        return root/name
    p=restore('report.json');report=json.loads(p.read_text())
    if report.get('case')!=cid or report.get('publish') is not False:raise ValueError('ASSET-FIRST-REPORT')
    return report,restore

def noaa_candidates(t):
    hosts={'oceanservice.noaa.gov','cdn.oceanservice.noaa.gov'}
    raw=t.get(NOAA,hosts,2_000_000)
    soup=BeautifulSoup(raw,'html.parser')
    matches=[]
    for heading in soup.find_all(['h2','h3','h4']):
        label=heading.get_text(' ',strip=True)
        if 'salt-wedge' not in label.lower():continue
        for node in heading.find_all_next(['h2','h3','h4','video','source','a']):
            if node.name in ('h2','h3','h4'):break
            url=urljoin(NOAA,node.get('src') or node.get('href') or '')
            p=urlsplit(url)
            if p.scheme=='https' and p.hostname in hosts and not p.username and not p.password and p.port in (None,443) and Path(p.path).suffix.lower() in ('.mp4','.webm','.ogv'):
                matches.append(url)
        break
    return list(dict.fromkeys(matches))

def main():
    cid=sys.argv[1];root=Path('qa_asset_followup');root.mkdir(exist_ok=True)
    call=M.checked_api(os.environ['GH_TOKEN'])
    hold=json.loads((G.ROOT/'docs/arquitetura/PORTAO_CONSOLIDACAO_E405.json').read_text());private=hold['private_validation']
    if os.getenv('GITHUB_REF')!='refs/heads/'+G.BRANCH or not (hold['production_hold'] is True and hold['publication_allowed'] is False and private['authorized'] is True and private['paid_api_allowed'] is False and private['politica_recursos']=='CONTABILIZACAO_SEM_COTA' and cid in G.CASES):raise ValueError('ASSET-FIRST-SCOPE')
    previous,restore=prior(cid,root)
    result={'case':cid,'publish':False,'editorial_approval':False,'coverage_credit':False,'prior_run':RUN,'prior_report_sha256':hashlib.sha256((root/'report.json').read_bytes()).hexdigest(),'prior':previous}
    out=root/'followup.json'
    def save():out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
    def mirror(paths):
        files,entries=M.collect(paths)
        M.publish(files,entries,'e405-asset-followup-'+cid.replace('_','-')+'-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT'],call)
    good=[a for a in previous.get('acquisitions',[]) if a.get('status')=='BYTES_VERIFIED_REVIEW_PENDING']
    if good:
        a=good[0];src=restore(a['original'])
        if hashlib.sha256(src.read_bytes()).hexdigest()!=a['sha256']:raise ValueError('ASSET-FIRST-SHA')
        board=restore('contact.jpg')
        (root/'contact-envelope.json').write_text(json.dumps({'base64':base64.b64encode(M.image_bytes(board)).decode(),'source_sha256':a['sha256'],'publish':False}))
        result['status']='RESTORED_EXISTING_NO_ORIGIN_REQUEST';save();mirror([out,root/'contact-envelope.json',board]);return
    # Do not retry a refused provider, nor an already attempted source download.
    if previous.get('acquisitions') or any(x.get('status')=='BUSCA_INTERROMPIDA' for x in previous.get('discovery',[])) or previous.get('exact_error'):
        result['status']='PRIOR_PROVIDER_OR_ACQUISITION_FAILURE_REVIEW_REQUIRED';save();mirror([out]);return
    if cid not in ('estuario','hidro_reversivel'):
        result['status']='NO_NEW_SOURCE';save();mirror([out]);return
    store=Store.connect(private['cases'][cid]['acquisition'],os.environ['GH_TOKEN']);state,_=store.read()
    if state.get('politica')!='CONTABILIZACAO_SEM_COTA' or R.totals(state)['blocked']:raise ValueError('ASSET-FIRST-BOOK')
    attempt='e405-source-followup-'+cid.replace('_','-')+'-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
    def work(t):
        try:
            if cid=='hidro_reversivel':
                # Source page individually inspected; declaration is not worldwide clearance.
                raw=t.get(TVA,{'commons.wikimedia.org'},2_000_000)
                soup=BeautifulSoup(raw,'html.parser')
                if 'Tennessee Valley Authority' not in soup.get_text(' ',strip=True) or 'public domain' not in soup.get_text(' ',strip=True).lower() or not any(urljoin(TVA,x.get('href',''))==TVA_MEDIA for x in soup.find_all('a')):raise ValueError('TVA-SOURCE-DECLARATION')
                c={'source_id':'tva-hydroelectric-dam','url_master':TVA_MEDIA,'pagina':TVA,'credito':'Tennessee Valley Authority','licenca':'US public domain declared, rights pending','scope':'generation only, not reverse pumping','literal_identity':False}
                hosts={'upload.wikimedia.org'}
            else:
                urls=noaa_candidates(t);result['official_source_urls']=urls
                if not urls:result['status']='NO_ANIMATION_FILE_IN_OFFICIAL_SECTION';return t.resumo()
                c={'source_id':'noaa-salt-wedge','url_master':urls[0],'pagina':NOAA,'credito':'NOAA National Ocean Service; item credit pending','licenca':'REVIEW_PENDING','scope':'salt-wedge illustration, not local measurements','literal_identity':False}
                hosts={'oceanservice.noaa.gov','cdn.oceanservice.noaa.gov'}
            result['acquisition']=A.acquire(c,root,t,hosts=hosts);result['status']='BYTES_VERIFIED_REVIEW_PENDING'
        except Exception as e:result['status']='ACQUISITION_FAILED';result['error']=type(e).__name__+':'+str(e)[:250]
        return t.resumo()
    try:result['consumption']=run_reserved(store,attempt,None,work,transport_factory=lambda max_bytes:Transporte(max_http=float('inf'),max_bytes=max_bytes,max_wait=30,max_elapsed=480))
    finally:save()
    paths=[out]
    if (root/'contact.jpg').is_file():
        board=root/'contact.jpg'
        (root/'contact-envelope.json').write_text(json.dumps({'base64':base64.b64encode(M.image_bytes(board)).decode(),'source_sha256':result['acquisition']['sha256'],'publish':False}))
        paths.extend([board,root/'contact-envelope.json'])
        chat,_=TG.chat_autorizado()
        reply=TG._api('sendPhoto',{'chat_id':chat,'caption':'E405 | '+cid+' | fonte explicativa existente, revisão pendente'},('photo',board),retry_ambiguous=False)
        if not isinstance(reply,dict) or not reply.get('message_id'):raise RuntimeError('ASSET-FIRST-TELEGRAM')
        result['telegram']=reply['message_id'];save()
    mirror(paths)
    print('ASSET FOLLOWUP',cid,result['status'],flush=True)
if __name__=='__main__':main()
