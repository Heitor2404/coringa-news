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
NOAA='https://coast.noaa.gov/estuaries/curriculum/salinity-and-tides-in-york-river.html'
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

def source_identity(u):
    p=urlsplit(u)
    if p.scheme!='https' or p.username or p.password or p.port not in (None,443):return None
    return p.hostname,p.path

def noaa_candidates(t):
    # A different, independently verified official lesson with a 1:42 video.
    # Follow only explicit HTTPS redirects within the official host allowlist.
    hosts={'coast.noaa.gov','www.coast.noaa.gov','cdn.coast.noaa.gov'}
    raw=t.get(NOAA,hosts,2_000_000,redirect_policy=lambda a,b:urlsplit(a).path.rstrip('/')==urlsplit(b).path.rstrip('/'))
    soup=BeautifulSoup(raw,'html.parser')
    if 'Salinity and Tides in York River' not in soup.get_text(' ',strip=True):raise ValueError('NOAA-LESSON-IDENTITY')
    matches=[]
    for node in soup.find_all(['video','source','a']):
        for key in ('src','href','data-src','data-video','data-video-src'):
            value=node.get(key)
            if not isinstance(value,str) or not value:continue
            url=urljoin(NOAA,value)
            p=urlsplit(url)
            if source_identity(url) and p.hostname in hosts and Path(p.path).suffix.lower() in ('.mp4','.webm','.ogv'):
                matches.append(url)
    return list(dict.fromkeys(matches))

def tva_candidate(t):
    raw=t.get(TVA,{'commons.wikimedia.org'},2_000_000)
    soup=BeautifulSoup(raw,'html.parser')
    words=soup.get_text(' ',strip=True).casefold()
    if 'tennessee valley authority' not in words or 'public domain' not in words:
        raise ValueError('TVA-AUTHOR-OR-LICENSE-NOT-FOUND')
    # The file API/page may append tracking query parameters to the original.
    # Compare the exact HTTPS host/path; never substitute a different file.
    links=[urljoin(TVA,x.get('href','')) for x in soup.find_all('a')]
    if not any(source_identity(x)==source_identity(TVA_MEDIA) for x in links):
        raise ValueError('TVA-ORIGINAL-NOT-LINKED')
    return {'source_id':'tva-hydroelectric-dam','url_master':TVA_MEDIA,'pagina':TVA,'credito':'Tennessee Valley Authority','licenca':'US public domain declared, rights pending','scope':'generation only, not reverse pumping','literal_identity':False}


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
        result['status']='RESTORED_EXISTING_NO_ORIGIN_REQUEST';result['visual_review']={'origin':'ASSISTED_SEVEN_SOURCE_SAMPLES','decision':'REFERENCE_ONLY_NOT_ACCEPTED_AS_TAIWAN','reason':'Whiteboard illustrations with English baked labels and frequent empty white space; do not promote this source simply because download succeeded.'};save();mirror([out,root/'contact-envelope.json',board]);print('ASSET FOLLOWUP',cid,result['status'],flush=True);return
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
                c=tva_candidate(t)
                hosts={'upload.wikimedia.org'}
            else:
                urls=noaa_candidates(t);result['official_source_urls']=urls
                if not urls:result['status']='NO_ANIMATION_FILE_IN_OFFICIAL_LESSON';return t.resumo()
                c={'source_id':'noaa-york-river','url_master':urls[0],'pagina':NOAA,'credito':'NOAA National Estuarine Research Reserve System; item credit pending','licenca':'REVIEW_PENDING','scope':'York River salinity and tide model; review whether data or schematic and exact need','literal_identity':False}
                hosts={'coast.noaa.gov','www.coast.noaa.gov','cdn.coast.noaa.gov'}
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
