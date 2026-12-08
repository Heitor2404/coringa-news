"""Isolated publisher-supplement discovery and private byte proof.
Never infer individual rights, coverage, or a download URL from a DOI.
"""
import hashlib
import html
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from bs4 import BeautifulSoup
from scripts.qa_recuperar_cofre_e405 import LeituraExata, TransporteHistorico, C
from src.v4.aquisicao_documental import Transporte

ARTICLE='https://www.frontiersin.org/journals/marine-science/articles/10.3389/fmars.2022.747788/full'
HOSTS={'www.frontiersin.org','frontiersin.org','public-pages-files-2025.frontiersin.org','public-pages-files-2024.frontiersin.org','public-pages-files-2023.frontiersin.org'}
SOURCE_RELEASE=473257643
SOURCE_TAG='review-objetos-e405-rota-jubartes-47990271255-87d98323af07'
KNOWN_DUP='1018a9c1e3a208b23b501b7075966edad69a93cffe42550be984ce0002bfa854'

def supplement_url(url):
    try:
        p=urlsplit(url)
        if p.scheme!='https' or p.hostname not in HOSTS or p.username or p.password or p.port not in (None,443) or p.fragment:
            return False
        return bool(re.search(r'(?<!\d)747788(?!\d)',p.path) and re.search(r'(?:video|movie)[_-]?1(?:[_.\-/]|$)',p.path,re.I) and re.search(r'\.(?:mp4|mov|webm)(?:/|$)',p.path,re.I))
    except (ValueError,TypeError):
        return False

def links(raw):
    s=raw.decode('utf8','replace')
    decoded=html.unescape(s).replace(r'\/','/').replace(r'\u002F','/').replace(r'\u002f','/')
    doc=BeautifulSoup(decoded,'html.parser')
    found=set()
    for element in doc.find_all(['a','source','video']):
        for attr in ('href','src','data-src','data-href'):
            v=element.get(attr)
            if isinstance(v,str):
                u=urljoin(ARTICLE,v)
                if supplement_url(u):found.add(u)
    for v in re.findall(r'https://[^\s"<>\\]+',decoded):
        if supplement_url(v):found.add(v)
    return sorted(found)

def existing():
    client=LeituraExata()
    meta=client.get('/repos/'+C.REPO)
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('COFRE_PRIVADO_NAO_CONFIRMADO')
    rel=client.get(f'/repos/{C.REPO}/releases/{SOURCE_RELEASE}')
    if rel.get('id')!=SOURCE_RELEASE:raise ValueError('COFRE_RELEASE_ID')
    t=TransporteHistorico(client,rel,SOURCE_TAG)
    hashes={m.group(1) for name,a in t.assets.items() if (m:=re.fullmatch(r'obj-([0-9a-f]{64})(?:\.r[1-7])?',name)) and a.get('digest')=='sha256:'+m.group(1)}
    if KNOWN_DUP not in hashes:raise ValueError('COFRE_DUPLICADO_NAO_CONFIRMADO')
    return hashes

def main():
    root=Path('qa_frontiers_e405');root.mkdir(exist_ok=False)
    report={'publish':False,'coverage_credit':False,'rights_approved':False,'doi':'10.3389/fmars.2022.747788','source_release':SOURCE_RELEASE,'status':'PENDING'}
    t=Transporte(max_http=12,max_bytes=350_000_000,max_elapsed=420,max_wait=10)
    target=root/'supplement-1.mp4'
    try:
        hashes=existing()
        report.update(previous_objects=len(hashes),previous_duplicate_confirmed=True)
        raw=t.get(ARTICLE,HOSTS,15_000_000,redirect_policy=lambda a,b:urlsplit(b).path==urlsplit(ARTICLE).path)
        report['article_sha256']=hashlib.sha256(raw).hexdigest()
        candidates=links(raw)
        report['explicit_video_links']=len(candidates)
        if not candidates:
            report['status']='NO_EXPLICIT_PUBLIC_VIDEO_LINK'
            return
        # Same supplement, not one download per equivalent URL.
        u=candidates[0]
        a=t.get_file(u,HOSTS,300_000_000,target,redirect_policy=lambda old,new:supplement_url(new))
        if a['sha256'] in hashes:
            report.update(status='DUPLICATE_ORIGINAL',sha256=a['sha256'])
            target.unlink()
            return
        meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(target)],timeout=30))
        video=next(x for x in meta['streams'] if x['codec_type']=='video')
        duration=float(meta['format']['duration'])
        if not 0<duration<=1800 or min(video['width'],video['height'])<700:
            report.update(status='QUALITY_BELOW_FLOOR',width=video['width'],height=video['height'],duration_s=duration)
            target.unlink()
            return
        subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(target),'-map','0:v:0','-f','null','-'],check=True,timeout=240)
        receipt={'article':ARTICLE,'doi':report['doi'],'supplement':'Video 1','authors':['Cade','Kahane-Rapport','Wallis','Goldbogen','Friedlaender'],'publisher_article_license':'CC BY; individual supplement and third-party rights pending','source_url':u,'article_sha256':report['article_sha256'],**a,'publish':False,'coverage_credit':False,'rights_approved':False}
        (root/'receipt-private.json').write_text(json.dumps(receipt,indent=2))
        report.update(status='BYTES_VERIFIED_INDIVIDUAL_REVIEW_PENDING',**a,width=video['width'],height=video['height'],duration_s=duration)
    except Exception as exc:
        target.unlink(missing_ok=True)
        report.update(status='BLOCKED',error_type=type(exc).__name__)
        raise
    finally:
        report['transport']=t.resumo()
        (root/'summary.json').write_text(json.dumps(report,indent=2))
        print('E405 FRONTIERS',json.dumps(report),flush=True)

if __name__=='__main__':main()
