"""Exact archived Wan master: deterministic full-frame inspection and reusable private package.
A technical pass is not aesthetic approval or factual evidence. No generation or TTS.
"""
import json,os,sys,subprocess,tempfile
from pathlib import Path
import numpy as np
from scripts import media_contract_e418 as MC
from src.v4.formatos.art_rejection_e446 import is_rejected
TAG='review-e442-wan-master-50327037916-1'
SOURCE='e341bba65deafbf5857f7913af45cef74de2effe0e431323884e88f88574443b'
MASTER='de5f98c29d8957ae891bc94701070e40c9809ce1cb52835c9e95062330b4bd5f'
KEY='265ef65c8d173de3ca4b54dc7951f210'
FILES=('master.mp4','master.json','report.json')

def read(p):return json.loads(Path(p).read_text())
def write(p,obj):Path(p).write_text(json.dumps(obj,ensure_ascii=False,indent=2))

def binding(folder):
    folder=Path(folder)
    if any(not (folder/n).is_file() or (folder/n).is_symlink() for n in FILES):raise ValueError('E443_ARCHIVE_FILES')
    r=read(folder/'master.json');q=read(folder/'report.json')
    if (r.get('schema')!='coringa.master.v1' or r.get('sha256')!=MASTER or MC.digest(folder/'master.mp4')!=MASTER
        or r.get('source_sha256')!=SOURCE or r.get('start_s')!=4.0 or r.get('frames')!=61
        or abs(r.get('duration_s',0)-61/30)>1e-6 or r.get('dimensions')!=[1080,1920] or r.get('fps')!=30
        or r.get('crop') is not None or r.get('cost_usd')!=0 or r.get('publish') is not False
        or r.get('coverage_credit') is not False or q.get('status')!='REAL_MASTER_ATTACHED_PRIVATE'
        or q.get('master_sha256')!=MASTER or q.get('source_sha256')!=SOURCE or q.get('lab_only') is not True
        or q.get('publish') is not False or q.get('coverage_credit') is not False
        or q.get('commercial_approval') is not False
        or q.get('route',{}).get('new_attempts')!=1
        or q.get('cache_reuse',{}).get('new_attempts')!=0):
        raise ValueError('E443_ARCHIVE_BINDING')
    return r,q

def restore(folder,open_archive=None):
    folder=Path(folder)
    if folder.is_symlink():raise ValueError('E443_ARCHIVE_PATH')
    if folder.exists():return binding(folder)
    if open_archive is None:
        from scripts.restaurar_geometria_e436 import transport
        open_archive=transport
    folder.parent.mkdir(parents=True,exist_ok=True)
    t=open_archive(TAG)
    if any(not t.existe(n) for n in FILES):raise ValueError('E443_ARCHIVE_INCOMPLETE')
    with tempfile.TemporaryDirectory(prefix='.wan-',dir=folder.parent) as temp:
        staged=Path(temp)/'verified';staged.mkdir()
        for n in FILES:t.baixar(n,staged/n)
        r,q=binding(staged)
        if folder.exists():raise ValueError('E443_ARCHIVE_CONFLICT')
        os.rename(staged,folder)
    return r,q

def pixel_metrics(frames):
    if frames.ndim!=4 or frames.shape[-1]!=3 or len(frames)<2:raise ValueError('E443_FRAME_ARRAY')
    dark=frames.max(3)<=18
    def margins(axis):
        lines=dark.mean(axis)>=.97
        vals=[]
        for row in lines:
            filled=np.flatnonzero(~row)
            vals.append((int(filled[0])+len(row)-1-int(filled[-1]))/len(row) if len(filled) else 1.)
        return np.asarray(vals)
    vertical=margins(2);horizontal=margins(1)
    diffs=np.abs(np.diff(frames.astype(np.int16),axis=0)).mean(axis=(1,2,3))
    max_black=float(dark.mean(axis=(1,2)).max())
    problems=[]
    if max_black>=.98:problems.append('BLACK_FRAME')
    if float(vertical.mean())>.15 or float(horizontal.mean())>.15:problems.append('PERSISTENT_EDGE_VOID')
    if float((diffs<.05).mean())>.4:problems.append('FROZEN_SEQUENCE')
    return {'frames':len(frames),'vertical_void_mean':round(float(vertical.mean()),4),
        'vertical_void_max':round(float(vertical.max()),4),'horizontal_void_mean':round(float(horizontal.mean()),4),
        'horizontal_void_max':round(float(horizontal.max()),4),'black_pixel_fraction_max':round(max_black,4),
        'mean_temporal_delta':round(float(diffs.mean()),4),'near_frozen_fraction':round(float((diffs<.05).mean()),4),
        'errors':problems}

def inspect(folder,out):
    from PIL import Image,ImageDraw
    folder,out=Path(folder),Path(out);out.mkdir(parents=True,exist_ok=True)
    r,q=binding(folder);video=folder/'master.mp4'
    media=MC.verify(video,r['frames'],strict_sar=False)
    w,h=270,480
    raw=subprocess.check_output(['ffmpeg','-v','error','-nostdin','-i',str(video),'-an',
        '-vf',f'scale={w}:{h}:flags=area','-f','rawvideo','-pix_fmt','rgb24','pipe:1'],timeout=90)
    if len(raw)!=r['frames']*w*h*3:raise ValueError('E443_DECODE_LENGTH')
    frames=np.frombuffer(raw,np.uint8).reshape(-1,h,w,3)
    metrics=pixel_metrics(frames)
    sample=np.linspace(0,len(frames)-1,6,dtype=int)
    sheet=Image.new('RGB',(w*3,(h+25)*2),(22,22,22));draw=ImageDraw.Draw(sheet)
    for i,k in enumerate(sample):
        x,y=i%3*w,i//3*(h+25)
        draw.text((x+8,y+5),f'{k/30:.2f} s',fill='white')
        sheet.paste(Image.fromarray(frames[k]),(x,y+25))
    sheet.save(out/'contact.jpg',quality=94)
    result={'publish':False,'coverage_credit':False,'commercial_approval':False,'human_approval':'PENDING',
        'lab_only':True,'cost_usd':0,'video_sha256':MASTER,'source_sha256':SOURCE,'media':media,
        'metrics':metrics,'receipt_sha256':MC.digest(folder/'master.json'),
        'sheet_sha256':MC.digest(out/'contact.jpg'),
        'status':'PRIVATE_TECHNICAL_PASS_PENDING_ART' if not metrics['errors'] else 'PRIVATE_TECHNICAL_REJECTED'}
    write(out/'qa.json',result);print('E443_WAN_ART',json.dumps(result),flush=True)
    return result

def restore_reviewed_cache(store,open_archive=None):
    """Explicit recovery of the exact previously audited LAB asset.
    Never a substitute for reviewing a documentary shot against its actual fact.
    """
    if is_rejected(MASTER):raise ValueError('E446_WAN_OWNER_REJECTED')
    if open_archive is None:
        from scripts.restaurar_geometria_e436 import transport
        open_archive=transport
    root=Path(store);folder=root/'cache'/KEY
    if folder.exists():
        r,q=binding(folder)
        qa=read(folder/'qa.json')
    else:
        folder.parent.mkdir(parents=True,exist_ok=True)
        t=open_archive('review-e443-wan-art-50327037916-1')
        with tempfile.TemporaryDirectory(prefix='.wan-review-',dir=folder.parent) as tmp:
            stage=Path(tmp)/'verified';stage.mkdir()
            for n in (*FILES,'qa.json'):
                if not t.existe(n):raise ValueError('E443_REVIEW_INCOMPLETE')
                t.baixar(n,stage/n)
            r,q=binding(stage);qa=read(stage/'qa.json')
            validate_qa(qa,stage)
            if folder.exists():raise ValueError('E443_REVIEW_CONFLICT')
            os.rename(stage,folder)
    validate_qa(qa,folder)
    from scripts.wan_semantic_e446 import approved
    if not approved(folder,r):raise ValueError('E446_WAN_SEMANTIC_REVIEW_REQUIRED')
    return r

def validate_qa(qa,folder):
    if (qa.get('status')!='PRIVATE_TECHNICAL_PASS_PENDING_ART' or qa.get('publish') is not False
        or qa.get('coverage_credit') is not False or qa.get('commercial_approval') is not False
        or qa.get('video_sha256')!=MASTER or qa.get('source_sha256')!=SOURCE
        or qa.get('receipt_sha256')!=MC.digest(Path(folder)/'master.json')
        or qa.get('media',{}).get('video_sha256')!=MASTER
        or qa.get('metrics',{}).get('errors')!=[]):
        raise ValueError('E443_REVIEW_BINDING')

if __name__=='__main__':
    root=Path(sys.argv[1]);restore(root/'archive');inspect(root/'archive',root/'review')

