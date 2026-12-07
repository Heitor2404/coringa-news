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
if __name__=='__main__':main()
