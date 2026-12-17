"""One targeted real-media art pass. Never overwrite registered sources or proofs.
Compare exact archived shots with fresh native source-graph layouts and reviewed photo
crops; preserve refusals when the source cannot fill safely. CPU only.
"""
import json,os,shutil,subprocess,sys
from pathlib import Path
from PIL import Image,ImageDraw
from scripts import e417_reflow as R,media_contract_e418 as M
from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,C
from scripts.retomar_lancamento_e406 import localizar_por_tag
from src.v4.formatos import art_e419 as A,tela_e414 as T

RUN=48420396631
COMMIT='cedf6d623e9b'
PUBLIC=Path('motor4/remotion/public')

def native_props(client,shot,root):
    proof=shot.get('animation_proof') or {};i=shot['id']
    if not str(proof.get('renderer','')).startswith('native_e405_'):return None,'NOT_NATIVE_GRAPH'
    tag=f'review-e405-native-hidro-reversivel-{i.replace("_","-")}-{RUN}-1'
    try:t=TransporteHistorico(client,localizar_por_tag(client,tag,paginas=10),tag)
    except (ValueError,RuntimeError,KeyError):return None,'NATIVE_ARCHIVE_UNAVAILABLE'
    # Inventory historical releases once, including older naming conventions.
    # A generic props file is eligible only if it passes the same graph/proof
    # bindings below; never substitute a graph based on the scene name alone.
    R.write(root/'archive-inventory.json',{'assets':t.listar()})
    name=next((n for n in ('clean-props.json','props.json','native-props.json') if t.existe(n)),None)
    if not name or not t.existe('proof.json'):return None,'NO_ARCHIVED_GRAPH'
    d=R.read(t.baixar('proof.json',root/'proof.json'));p=R.read(t.baixar(name,root/'clean-props.json'))
    if not isinstance(p,dict) or not isinstance(p.get('graph'),dict):return None,'ARCHIVED_PROPS_NOT_NATIVE_GRAPH'
    pk=d.get('packet') or {};entry=d.get('entry') or {}
    if (d.get('publish') is not False or (d.get('visual_review') or {}).get('status')!='PASS' or pk.get('necessidade_id')!=i or pk.get('sha256')!=proof.get('sha256')
        or entry.get('reference_sha256')!=proof.get('sha256') or p.get('source')!=pk.get('referencia')
        or p.get('frames')!=round((shot['end']-shot['start'])*30) or p.get('graph',{}).get('publish') is not False):
        return None,'NATIVE_GRAPH_PROOF_BINDING'
    return p,'RECOMPOSE_FROM_ARCHIVED_GRAPH'

def photo_props(shot,plan_shot,media,root):
    old=shot.get('documentary_tela_e414') or {}
    if old.get('natureza')!='comum' or any(shot.get(k) for k in A.CONFLICTS):return None,'PROTECTED_OR_CONFLICTING_PRESENTATION'
    path=PUBLIC/shot['asset'];h=media['expected_sha256']
    if not path.is_file():
        source=Path(media['local_source'])
        if not source.is_file() or M.digest(source)!=h:return None,'EXACT_PHOTO_NOT_RESTORED'
        path.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,path)
    if M.digest(path)!=h or h!=old.get('sha256'):raise ValueError('E419_PHOTO_SHA')
    roi=plan_shot.get('photo_roi_candidate') or {}
    if roi.get('sha256')!=h or not roi.get('revisao_id'):return None,'NO_BOUND_PHOTO_REVIEW'
    # Reuse the same normalization of reviewed regions as the canonical planner.
    e={'candidate':{'decisao':{'evidencia_direta_normalizada':roi}},'framing':plan_shot.get('video_framing') or {}}
    regions=[b for _,b in T.regioes(e)]
    with Image.open(path) as im:
        dims=list(im.size)
    if dims!=old.get('dims'):raise ValueError('E419_PHOTO_DIMS')
    content=A.content_box(path)
    if not content:return None,'NO_VISIBLE_SOURCE_CONTENT'
    count=round((shot['end']-shot['start'])*30)
    safe=A.photo_cover(dims,regions,count/30,content=content)
    if not safe:return None,'NO_SAFE_FULL_PORTRAIT_REPLACE_OR_OUTPAINT'
    cam=safe.pop('camera');new={**old,'modo':'COBERTURA','camera':[[round(v,5) for v in row] for row in cam],
       'foto_roi_e419':safe,'vazio_evitavel':False,'preenchimento_medio':1.,'preenchimento_pico':1.}
    new.pop('paineis',None)
    if not A.check_photo(new):return None,'ROUNDED_ROI_NOT_SAFE'
    return {'tela':new,'asset':shot['asset'],'frames':count},'REVIEWED_FULL_PORTRAIT'

def render(kind,p,root):
    R.write(root/'variant-props.json',p);dst=root/'variant.mp4'
    cmd=['npx','--no-install','remotion','render','remotion/src/e419-portrait-index.tsx',kind,str(dst.resolve()),
         '--props='+str((root/'variant-props.json').resolve()),'--codec=h264','--pixel-format=yuv420p','--crf=20','--concurrency=2','--public-dir=remotion/public','--log=error']
    subprocess.run(cmd,cwd='motor4',check=True,timeout=480)
    return dst,M.verify(dst,p['frames'],strict_sar=False)

def metrics(row):
    p=row['pixels']
    return {'empty':p['vazio_real_medio'],'off_center':p['desvio_real_max'],
            'side_empty':p['vazio_lateral_medio']}

def variant_shot(shot,p,kind):
    # Explicitly measure the newly rendered isolated composition, not the
    # original timeline or a camera that was not used in the candidate.
    local={'id':shot['id'],'type':shot['type'],'start':0.,'end':p['frames']/30}
    if kind=='PhotoPortraitE419':local['documentary_tela_e414']=p['tela']
    return local

def run(root):
    from scripts.replay_planejamento_e406 import restaurar
    from scripts import e414_inspetor_tela as I
    from scripts.e411_silent_reflow import sample_reel
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    original=root/'original';props,q,screen=R.recover(original)
    plan=R.read(original/'plano.json')
    if plan.get('publicar') is not False:raise ValueError('E419_PRIVATE_PLAN')
    current_screen=I.inspecionar(props,original/'filme.mp4')
    decisions=A.report(props,current_screen)
    # Compare real candidate pixels against the same current inspector. The
    # archived original report remains immutable; record new diagnostics separately.
    R.write(root/'current-source-screen.json',current_screen)
    status={'publish':False,'art_approval':False,'coverage_credit':False,'voice':False,'cost_usd':0,
            'source_video_sha256':R.VIDEO_SHA,'source_props_sha256':R.PROPS_SHA,'status':'RESTORING_EXACT_SOURCES','rows':[]}
    def save():
        R.write(root/'status.json',status)
        print('E419_ART',json.dumps(status,ensure_ascii=False),flush=True)
    save()
    c=LeituraExata();meta=c.get('/repos/'+C.REPO)
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('E419_PRIVATE_VAULT')
    restaurar(c,{'schema':'coringa.e406.replay.v1','id':'E419_ART','case':'hidro_reversivel','run_id':RUN,'commit':COMMIT,'publish':False})
    original_metrics={x['id']:metrics(x) for x in current_screen['cenas']}
    ps={x['id']:x for x in plan['shots']};by={x['id']:x for x in props['shots']}
    bad=[r for r in decisions['rows'] if r['errors']]
    status['status']='TARGETED_SOURCE_RECOMPOSITION';save()
    comparisons=[]
    for r in bad:
        shot=by[r['id']];folder=root/r['id'];folder.mkdir()
        row={**r,'before':original_metrics[r['id']]}
        try:
            if shot['type']=='animation_clip':
                p,why=native_props(c,shot,folder);kind='NativePortraitE419'
            elif shot['type']=='photo':
                x=ps[shot['id']];p,why=photo_props(shot,x,plan['media'][x['asset']],folder);kind='PhotoPortraitE419'
            else:p,why=None,'OTHER_ROUTE';kind=None
            row['reason']=why
            if (folder/'archive-inventory.json').is_file():
                row['archive_json_names']=[n for n in R.read(folder/'archive-inventory.json')['assets'] if n.endswith('.json')][:30]
            if p is None:row['status']='REPLAN_REQUIRED'
            else:
                f,contract=render(kind,p,folder)
                local=variant_shot(shot,p,kind)
                check=I.inspecionar({'shots':[local]},f)
                R.write(folder/'variant-screen.json',check)
                result=check['cenas'][0]
                after=metrics(result)
                verdict=A.variant_verdict(row['before'],after,row['errors'],result['erros'])
                row.update(after=after,after_errors=result['erros'],media=contract,**verdict)
                # Isolated variant never proves canonical overlays, semantic
                # correctness or approval of the full documentary.
                row['canonical_approval']=False
                comparisons.append((shot,f))
        except Exception as e:
            row.update(status='VARIANT_FAILED',reason=type(e).__name__+':'+str(e)[:240])
        status['rows'].append(row);save()
    if comparisons:
        sheet=Image.new('RGB',(540,510*len(comparisons)),(22,24,28));d=ImageDraw.Draw(sheet)
        for j,(s,f) in enumerate(comparisons):
            a=round((s['start']+s['end'])*15);b=round((s['end']-s['start'])*15)
            left=sample_reel(original/'filme.mp4',[a],root/s['id']/'before')[a]
            right=sample_reel(f,[b],root/s['id']/'after')[b]
            y=j*510;d.text((8,y+5),s['id']+'  ORIGINAL / VARIANTE (REVISAO PENDENTE)',fill='white')
            sheet.paste(left,(0,y+25));sheet.paste(right,(270,y+25))
        sheet.save(root/'comparacao.jpg',quality=90)
    status.update(status='PRIVATE_SOURCE_ART_REVALIDATION_COMPLETE',variants=len(comparisons),
        improved=sum(r.get('improved',False) for r in status['rows']),technical_candidates=sum(r.get('technical_pass',False) for r in status['rows']),unresolved=sum(not r.get('technical_pass',False) for r in status['rows']))
    save()

if __name__=='__main__':run(sys.argv[1])
