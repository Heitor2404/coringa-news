"""Bounded real acquisition of TVA explanatory source. No vision or coverage credit.
The original is checked against the Commons file's published SHA1 and size.
DOE page is a discovery lead, not blanket proof of media rights.
"""
import hashlib,json,subprocess,sys
from pathlib import Path
from src.v4.aquisicao_documental import Transporte
from src.v4.formatos.animacoes_catalogo_e424 import TITLE
from scripts.animacoes_externas_e406 import source_info
from src import midia

def run(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    t=Transporte(max_http=8,max_bytes=66_000_000,max_wait=12,max_elapsed=220)
    status={'publish':False,'coverage_credit':False,'cost_usd':0,'assets':[]}
    try:
        pages=midia._commons('',video=True,titles=[TITLE],transport=t)
        page=next(p for p in pages if p.get('title')==TITLE)
        info=page['videoinfo'][0];meta=info['extmetadata']
        from urllib.parse import urlsplit
        url=info['url'];u=urlsplit(url)
        if u.scheme!='https' or u.hostname!='upload.wikimedia.org' or u.username or u.password or u.port not in (None,443):raise ValueError('E424-SOURCE-HOST')
        if 'Tennessee Valley Authority' not in midia._txt(meta,'Artist') or 'public domain' not in midia._txt(meta,'LicenseShortName').casefold() or midia._txt(meta,'Restrictions'):raise ValueError('E424-SOURCE-RIGHTS')
        if info['size']!=52314592:raise ValueError('E424-SOURCE-SIZE')
        original=root/'tva.ogv'
        tr=t.get_file(url,{'upload.wikimedia.org'},52314592,original)
        with original.open('rb') as f:h=hashlib.file_digest(f,'sha1').hexdigest()
        if h!='429bc676b3df3b9a3cb3df2949e10a80df9763fa':raise ValueError('E424-SOURCE-SHA1')
        duration,v=source_info(original)
        if (v['width'],v['height'])!=(1248,702):raise ValueError('E424-SOURCE-DIMENSIONS')
        # Review contact sheet, no fabricated excerpt or generation.
        sheet=root/'tva-contact.jpg'
        subprocess.run(['ffmpeg','-v','error','-y','-i',str(original),'-an','-vf','fps=1/4,scale=312:176,tile=4x4','-frames:v','1',str(sheet)],check=True,timeout=90)
        from src.v4.formatos.janelas_animacao_e425 import scan
        nominations=scan(original,duration) or []
        for i,row in enumerate(nominations):
            dest=root/f'tva-window-{i+1}.mp4'
            subprocess.run(['ffmpeg','-v','error','-xerror','-y','-ss',str(row['start']),'-i',str(original),'-t',str(row['duration']),'-map','0:v:0','-an','-vf','fps=30,setsar=1,format=yuv420p','-c:v','libx264','-crf','21',str(dest)],check=True,timeout=90)
            row.update(file=dest.name,sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),status='SOURCE_WINDOW_PENDING_REVIEW')
        (root/'windows.json').write_text(json.dumps({'publish':False,'coverage_credit':False,'original_sha256':tr['sha256'],'windows':nominations},indent=2))
        status['assets'].append({'title':TITLE,'page':info['descriptionurl'],'source_id':page['pageid'],'original_sha256':tr['sha256'],'sha1':h,'bytes':tr['bytes'],'duration_s':duration,'dimensions':[v['width'],v['height']],'rights':midia._txt(meta,'LicenseShortName'),'scope':'CONVENTIONAL_GENERATION_ONLY_NOT_PUMPING','status':'SOURCE_BYTES_VERIFIED_PENDING_PIXEL_REVIEW','art_approval':False})
    except (ValueError,RuntimeError,OSError,KeyError,StopIteration,subprocess.SubprocessError) as exc:
        status['assets'].append({'title':TITLE,'status':'BLOCKED','reason':str(exc)[:240]})
    status['transport']={'http':t.http,'bytes':t.bytes}
    (root/'status.json').write_text(json.dumps(status,ensure_ascii=False,indent=2))
    print('E424_SOURCES '+json.dumps(status,ensure_ascii=False),flush=True)
if __name__=='__main__':run(sys.argv[1])
