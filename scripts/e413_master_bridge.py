"""Liga masters 1080x1920 prontos aos planos escolhidos pelo planejador canônico.
Mesmo contrato privado de e412_recovery_art_bridge: sem promoção de prova, sem publicação."""
import shutil
from pathlib import Path
import numpy as np
from scripts.visual_recovery_executor import digest
from scripts import visual_recovery_master as M,wan_semantic_e446 as S

def verificar_nucleo(master,source,r,offset):
    """Confere em pixels que o núcleo exibido é o original no instante certo (tolerância de codec)."""
    sw,sh,sf=M.probe(source);x,y,w,h=M.core_alpha(sw,sh)[0];cx,cy,cw,ch=r['exact_core'];e=[]
    for t in (offset+.1,offset+min(1.5,(r['duration_s']-offset)*.6)):
        k=round(t*M.FPS)/M.FPS
        a=next(M.frames(master,M.W,M.H,['-ss',f'{k:.6f}']));b=next(M.frames(source,w,h,['-ss',f"{r['start_s']+k:.6f}"],f'fps={M.FPS},scale={w}:{h}:flags=lanczos'))
        e.append(float(np.abs(a[cy:cy+ch,cx:cx+cw].astype(int)-b[cy-y:cy-y+ch,cx-x:cx-x+cw]).mean()))
    return max(e)

def attach(shot,public_root,*,tolerancia=12.):
    e=shot.pop('expansao_e413',None)
    if not e:return None
    public=Path(public_root).resolve();start=float(shot.get('source_in_seconds') or 0);span=shot['end']-shot['start'];offset=round(start-e['start_s'],6)
    if shot['type']!='video' or shot.get('evidence')!='representative' or offset<-1e-3 or offset+span>e['duration_s']+1e-3:raise ValueError('E413-MASTER-PLANO')
    asset=public/shot['asset'];f=Path(e['path'])
    if digest(asset)!=e['source_sha256'] or digest(f)!=e['sha256']:raise ValueError('E413-MASTER-SHA')
    r=__import__('json').loads(f.with_name('master.json').read_text())
    if (r.get('schema')!='coringa.master.v1' or r.get('publish') is not False or r.get('coverage_credit') is not False or r.get('sha256')!=e['sha256'] or r.get('source_sha256')!=e['source_sha256'] or r.get('start_s')!=e['start_s'] or r.get('duration_s')!=e['duration_s'] or r.get('dimensions')!=[1080,1920] or r.get('fps')!=30):raise ValueError('E415-MASTER-RECEIPT')
    if not S.approved(f.parent,r):
        # A stale plan may already have assigned EXPANSAO. An intact original
        # always wins over a fabricated full-frame and must not inherit that mode.
        for name in ('tela_e414','documentary_tela_e414'):
            q=shot.get(name)
            if isinstance(q,dict) and q.get('modo')=='EXPANSAO':
                w,h=q['dims'];scale=min(1080/w,1920/h)
                fill=(w*scale)*(h*scale)/(1080*1920)
                shot[name]={**q,'modo':'INTEGRAL','camera':[[0,.5,.5,scale],[span,.5,.5,scale]],
                            'preenchimento_medio':fill,'preenchimento_pico':fill,
                            'vazio_evitavel':fill<.92,'justificativa':'E446_WAN_SEMANTIC_REVIEW_REQUIRED'}
        return None
    err=verificar_nucleo(f,asset,r,max(0,offset))
    if err>tolerancia:raise ValueError(f'E413-MASTER-NUCLEO {err:.1f}')
    dest=public/'film_editorial'/(e['sha256']+'.mp4')
    if not dest.exists():shutil.copyfile(f,dest)
    if digest(dest)!=e['sha256']:raise ValueError('E415-MASTER-CACHE-SHA')
    shot['documentary_recovery_preview']={'asset':'film_editorial/'+dest.name,'sha256':e['sha256'],'source_sha256':e['source_sha256'],'source_in_seconds':shot.get('source_in_seconds') or 0,
        'duration_s':e['duration_s'],'offset_s':max(0,offset),'master':True,'semantic_review_sha256':digest(f.with_name(S.NAME)),'protected_pixels':False,'profile':'wan-regenerated','coverage_credit':False,'publish':False}
    for k in ('documentary_tela_e414','documentary_surface_e410','documentary_integral_required'):shot.pop(k,None)
    return {'shot':shot['id'],**shot['documentary_recovery_preview'],'core_error':round(err,2),'review':'PENDING'}

def attach_all(props,public_root):
    if any(props.get(k) is not True for k in ('preview','private_review_only','documentary_media_preview')):raise ValueError('E413-MASTER-PRIVADO')
    return [r for r in (attach(s,public_root) for s in props['shots']) if r]

