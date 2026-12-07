"""Real, private acquisition proof; no vision, narration or publication."""
import json,hashlib,subprocess
from pathlib import Path
from src.v4.aquisicao_documental import Transporte
from src.v4 import download_institucional_e405 as D

PAGES=(
 'https://videos.fisheries.noaa.gov/detail/video/3911325489001/b-roll:-humpback-whales-and-behavior',
 'https://videos.fisheries.noaa.gov/detail/video/2221891724001/b-roll:-humpback-whale-research-in-the-north-pacific',
 'https://videos.fisheries.noaa.gov/detail/video/1105831255001/b-roll:-whales-on-the-pacific-coast',
)
def main():
    root=Path('qa_institucional_e405');root.mkdir(exist_ok=True)
    transport=Transporte(max_http=15,max_bytes=650_000_000,max_elapsed=500,max_wait=15)
    report={'schema':'coringa.institutional.download.proof.v1','publish':False,'coverage_credit':False,'results':[]}
    for page in PAGES:
        row={'page':page};report['results'].append(row)
        try:
            row['browser_diagnostics']={}
            receipt=D.resolve(page,transport,browser=lambda url:D.public_browser_links(url,row['browser_diagnostics']))
            # Do not leak signed variant URLs in public diagnostics or logs.
            row.update(status=receipt['status'],mode=receipt['mode'],page_sha256=receipt['page_sha256'],variant_count=len(receipt['variants']))
            if not receipt['variants']:continue
            target=root/'original.mp4'
            row['acquisition']=D.download(receipt,transport,target)
            # Opening slate preserved for subsequent private rights inspection.
            for i,t in enumerate((0,1,3,5,8)):
                if t>=row['acquisition']['duration_s']:continue
                subprocess.run(['ffmpeg','-v','error','-ss',str(t),'-i',str(target),'-frames:v','1','-y',str(root/f'slate-{i}.jpg')],check=True,timeout=30)
            (root/'receipt-private.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2))
            break
        except Exception as exc:
            row.update(error_type=type(exc).__name__,status='BLOCKED')
            # Exception messages may include signed URLs, so do not expose them.
            (root/'original.mp4').unlink(missing_ok=True)
            for p in root.glob('slate-*.jpg'):p.unlink()
        finally:
            report['transport']=transport.resumo()
            (root/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    if not (root/'original.mp4').is_file():raise SystemExit('NOAA_DOWNLOAD_NAO_COMPROVADO')

# A published collection DOI is a stronger discovery route than another blind
# keyword search or a retry of an unavailable player control.
def scientific_candidates(collection_id,transport):
    import re,time
    from urllib.parse import urlsplit
    from src.v4 import fontes_cientificas as FC
    if type(collection_id) is not int or collection_id<=0:raise ValueError('COLLECTION_ID')
    base='https://api.figshare.com/v2'
    def get(path):
        time.sleep(1.05)
        raw=transport.get(base+path,{'api.figshare.com'},3_000_000)
        return json.loads(raw),hashlib.sha256(raw).hexdigest()
    rows,_=get(f'/collections/{collection_id}/articles?page_size=100')
    if not isinstance(rows,list):raise ValueError('COLLECTION_FORMAT')
    seen=set()
    for row in rows:
        aid=row.get('id')
        if type(aid) is not int or aid<=0 or aid in seen:continue
        seen.add(aid)
        d,digest=get(f'/articles/{aid}')
        if d.get('id')!=aid or d.get('is_embargoed') or d.get('is_confidential') or d.get('is_metadata_record'):continue
        license_url=((d.get('license') or {}).get('url') or '').rstrip('/')
        if license_url.startswith('http://creativecommons.org/'):license_url='https://'+license_url[7:]
        if license_url not in FC.LICENSES:continue
        authors=[a.get('full_name') for a in d.get('authors',[]) if isinstance(a,dict) and a.get('full_name')]
        doi=d.get('doi')
        if not authors or not isinstance(doi,str) or not re.fullmatch(r'10\.\d{4,9}/[^\s]+',doi):continue
        for item in d.get('files') or []:
            fid=item.get('id');name=item.get('name','');size=item.get('size');url=item.get('download_url')
            md5=item.get('computed_md5') or item.get('supplied_md5')
            if type(fid) is not int or fid<=0 or not isinstance(name,str) or not name.lower().endswith(FC.EXT['video']) or item.get('is_link_only'):continue
            if type(size) is not int or not 0<size<=600_000_000 or not FC.safe_url(url,FC.HOSTS):continue
            if not re.fullmatch(r'/(?:ndownloader/)?files/'+str(fid)+r'|/v2/file/download/'+str(fid),urlsplit(url).path):continue
            if not isinstance(md5,str) or not re.fullmatch(r'[0-9a-fA-F]{32}',md5):continue
            yield {'collection_id':collection_id,'article_id':aid,'file_id':fid,'name':name,'doi':doi,'authors':authors,'license_url':license_url,'metadata_sha256':digest,'bytes':size,'md5':md5.lower(),'url':url,'title':d.get('title',''),'description':str(d.get('description') or '')[:8000],'rights':'INDIVIDUAL_REVIEW_REQUIRED','publish':False,'coverage_credit':False}

def scientific_redirect(fid,target):
    import re
    from urllib.parse import urlsplit
    from src.v4 import fontes_cientificas as FC
    p=urlsplit(target)
    if not FC.safe_url(target,FC.HOSTS|{'s3-eu-west-1.amazonaws.com','pfigshare-u-files.s3.eu-west-1.amazonaws.com'}) or p.fragment:return False
    if p.hostname in FC.HOSTS:
        return bool(re.fullmatch(r'/(?:ndownloader/)?files/'+str(fid)+r'|/v2/file/download/'+str(fid),p.path))
    if p.hostname=='s3-eu-west-1.amazonaws.com':
        return bool(re.match(r'/(?:pfigshare-u-files|pstorage-[a-z0-9-]+)/'+str(fid)+r'/',p.path))
    return p.path.startswith('/'+str(fid)+'/')

def scientific_download(receipt,transport,target):
    from src.v4 import fontes_cientificas as FC
    from urllib.parse import urlsplit
    fid=receipt['file_id']
    if receipt.get('publish') is not False or receipt.get('coverage_credit') is not False or receipt.get('rights')!='INDIVIDUAL_REVIEW_REQUIRED' or receipt.get('license_url') not in FC.LICENSES or not scientific_redirect(fid,receipt['url']):raise ValueError('SCIENTIFIC_RECEIPT')
    hosts=FC.HOSTS|{'s3-eu-west-1.amazonaws.com','pfigshare-u-files.s3.eu-west-1.amazonaws.com'}
    try:
        transfer=transport.get_file(receipt['url'],hosts,receipt['bytes'],target,redirect_policy=lambda a,b:scientific_redirect(fid,b))
        if transfer['bytes']!=receipt['bytes'] or transfer['md5']!=receipt['md5']:raise ValueError('SCIENTIFIC_CHECKSUM')
        meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(target)],timeout=30))
        video=next(s for s in meta['streams'] if s['codec_type']=='video')
        duration=float(meta['format']['duration'])
        if not 0<duration<=1800 or min(video['width'],video['height'])<700:raise ValueError('SCIENTIFIC_QUALITY')
        subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(target),'-map','0:v:0','-f','null','-'],check=True,timeout=240)
        return {**transfer,'duration_s':duration,'width':video['width'],'height':video['height'],'decode':True,'rights':'INDIVIDUAL_REVIEW_REQUIRED','publish':False,'coverage_credit':False}
    except Exception:
        target.unlink(missing_ok=True);raise

def scientific_main():
    root=Path('qa_institucional_e405');root.mkdir(exist_ok=True)
    transport=Transporte(max_http=40,max_bytes=650_000_000,max_elapsed=500,max_wait=15)
    report={'schema':'coringa.scientific.collection.proof.v1','noaa_status':'UNRESOLVED_47893190174','publish':False,'coverage_credit':False,'results':[]}
    try:
        # Kosma et al., Pectoral herding, DOI 10.1098/rsos.191104,
        # explicitly cites this Figshare supplementary collection.
        for receipt in scientific_candidates(4687511,transport):
            row={k:v for k,v in receipt.items() if k not in ('url','description')};report['results'].append(row)
            target=root/f"scientific-{receipt['file_id']}.mp4"
            try:
                row['acquisition']=scientific_download(receipt,transport,target)
                (root/f"scientific-{receipt['file_id']}.json").write_text(json.dumps(receipt,ensure_ascii=False,indent=2))
                row['status']='BYTES_VERIFIED_INDIVIDUAL_REVIEW_PENDING'
                break
            except Exception as exc:
                row.update(status='BLOCKED',error_type=type(exc).__name__,reason=str(exc) if str(exc) in ('SCIENTIFIC_CHECKSUM','SCIENTIFIC_QUALITY','SCIENTIFIC_RECEIPT') else 'DOWNLOAD_OR_DECODE_BLOCKED')
    except Exception as exc:
        report['error_type']=type(exc).__name__
    finally:
        report['transport']=transport.resumo()
        (root/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    if not any(r.get('status')=='BYTES_VERIFIED_INDIVIDUAL_REVIEW_PENDING' for r in report['results']):raise SystemExit('SCIENTIFIC_DOWNLOAD_NAO_COMPROVADO')

if __name__=='__main__':
    import sys
    scientific_main() if '--scientific' in sys.argv else main()

