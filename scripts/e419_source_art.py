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

def native_binding(d,p,shot):
    """Bind the actual original media SHA and all independent review rules."""
    from src.v4.reuso_nativos_e406 import RULES
    proof=shot.get('animation_proof') or {};pk=d.get('packet') or {};entry=d.get('entry') or {}
    rev=d.get('visual_review') or {};digest=proof.get('sha256')
    return (isinstance(digest,str) and len(digest)==64
        and d.get('publish') is False and rev.get('publish') is False
        and rev.get('status')=='PASS' and set(rev.get('rules') or {})==set(RULES)
        and all(v=='PASS' for v in rev['rules'].values())
        and rev.get('sha256')==digest and rev.get('need_id')==shot['id']
        and pk.get('necessidade_id')==shot['id'] and pk.get('sha256')==digest
        and pk.get('renderer')==proof.get('renderer')
        and entry.get('reference_sha256')==digest and entry.get('status')=='CANDIDATO'
        and pk.get('acao') in (entry.get('allowed_actions') or [])
        and p.get('source')==pk.get('referencia')
        and p.get('frames')==round((shot['end']-shot['start'])*30)
        and entry.get('frames')==p.get('frames')
        and isinstance(p.get('graph'),dict) and p['graph'].get('publish') is False)

def native_releases(client,ids):
    """Read one bounded release index per job, not ten pages per scene."""
    import re
    pat=re.compile(r'review-e405-native-hidro-reversivel-(.+)-(\d+)-(\d+)')
    ids={i.replace('_','-') for i in ids}
    out={i:[] for i in ids}
    for page in range(1,11):
        rows=client.get(f'/repos/{C.REPO}/releases?per_page=100&page={page}')
        if not isinstance(rows,list):raise ValueError('E421_RELEASE_INDEX')
        for rel in rows:
            match=pat.fullmatch(str(rel.get('tag_name') or ''))
            if match and match[1] in ids and rel.get('draft') is True:
                out[match[1]].append((int(match[2]),int(match[3]),rel))
        if len(rows)<100:break
    return {k:[rel for _,_,rel in sorted(v,key=lambda x:(x[0]==RUN,x[0],x[1]),reverse=True)] for k,v in out.items()}

def bound_native_bytes(shot,d,folder,transport=None):
    h=shot['animation_proof']['sha256']
    local=(d.get('packet') or {}).get('local_source')
    paths=[PUBLIC/shot.get('asset','')]
    if isinstance(local,str) and local.startswith('stage_documental/e254/complementos-autonomos/') and '..' not in Path(local).parts:
        paths.append(Path(local))
    for path in paths:
        if path.is_file() and M.digest(path)==h:return True
    if transport is not None and transport.existe('portrait.mp4'):
        path=transport.baixar('portrait.mp4',folder/'original-native.mp4')
        return M.digest(path)==h
    return False

def native_props(client,shot,root,releases):
    proof=shot.get('animation_proof') or {};i=shot['id']
    if not str(proof.get('renderer','')).startswith('native_e405_'):return None,'NOT_NATIVE_GRAPH'
    inventory=[]
    def save():R.write(root/'archive-inventory.json',{'attempts':inventory,'assets':sorted({n for r in inventory for n in r['assets']})})
    # Persisted source graph may already be available after the checkpoint restore.
    base=Path('stage_documental/e254/complementos-autonomos')
    local=base/i
    if (local/'proof.json').is_file() and (local/'clean-props.json').is_file():
        d=R.read(local/'proof.json');p=R.read(local/'clean-props.json')
        if native_binding(d,p,shot) and bound_native_bytes(shot,d,root):
            shutil.copyfile(local/'proof.json',root/'proof.json')
            shutil.copyfile(local/'clean-props.json',root/'clean-props.json')
            return p,'EXACT_PERSISTED_GRAPH'
    # The historically selected native can come from an older run, not the
    # current checkpoint release. Read only matching need IDs; verify the
    # original SHA and all proof fields before accepting an alternative graph.
    for rel in releases.get(i.replace('_','-'),[]):
        tag=rel['tag_name'];t=TransporteHistorico(client,rel,tag)
        row={'tag':tag,'assets':t.listar(),'status':'NO_PROOF'};inventory.append(row)
        name=next((n for n in ('clean-props.json','props.json','native-props.json') if t.existe(n)),None)
        if not name or not t.existe('proof.json'):save();continue
        d=R.read(t.baixar('proof.json',root/'proof-candidate.json'))
        if (d.get('packet') or {}).get('sha256')!=proof.get('sha256'):
            row['status']='DIFFERENT_ORIGINAL_SHA';save();continue
        p=R.read(t.baixar(name,root/'graph-candidate.json'))
        if not isinstance(p,dict) or not native_binding(d,p,shot) or not bound_native_bytes(shot,d,root,t):
            row['status']='PROOF_BINDING_REFUSED';save();continue
        row['status']='EXACT_BOUND_GRAPH';save()
        R.write(root/'proof.json',d);R.write(root/'clean-props.json',p)
        return p,'RECOMPOSE_FROM_EXACT_HISTORICAL_GRAPH'
    save()
    return None,'NO_EXACT_GRAPH_IN_AVAILABLE_ARCHIVES'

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
    canonical=kind=='FilmeEditorial'
    entry='remotion/src/index.ts' if canonical else 'remotion/src/e419-portrait-index.tsx'
    frames=round(p['duracao']*30) if canonical else p['frames']
    cmd=['npx','--no-install','remotion','render',entry,kind,str(dst.resolve()),
         '--props='+str((root/'variant-props.json').resolve()),'--codec=h264','--pixel-format=yuv420p','--crf=20','--concurrency=2','--public-dir=remotion/public','--log=error']
    subprocess.run(cmd,cwd='motor4',check=True,timeout=480)
    return dst,M.verify(dst,frames,strict_sar=False)

def canonical_photo_props(props,shot,photo):
    """Render the real editorial compositor, including identity and overlays.
    Only a silent, already-approved ordinary still is eligible for isolation.
    """
    from copy import deepcopy
    if (props.get('preview') is not True or props.get('private_review_only') is not True
        or props.get('documentary_media_preview') is not True
        or props.get('scene_narration_asset') or props.get('cad_narration_asset')
        or props.get('documentary_captions') or shot.get('type')!='photo'
        or any(shot.get(k) for k in A.CONFLICTS)):
        raise ValueError('E421_CANONICAL_PHOTO_SCOPE')
    local=deepcopy(shot);local['start']=0.;local['end']=photo['frames']/30
    local['documentary_tela_e414']=photo['tela']
    if local.get('asset')!=photo['asset']:raise ValueError('E421_CANONICAL_PHOTO_ASSET')
    return {**deepcopy(props),'shots':[local],'duracao':local['end']}

def metrics(row):
    p=row['pixels']
    return {'empty':p['vazio_real_medio'],'off_center':p['desvio_real_max'],
            'side_empty':p['vazio_lateral_medio']}

def variant_shot(shot,p,kind):
    # Explicitly measure the newly rendered isolated composition, not the
    # original timeline or a camera that was not used in the candidate.
    if kind=='FilmeEditorial':return p['shots'][0]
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
    releases=native_releases(c,[r['id'] for r in bad if by[r['id']]['type']=='animation_clip'])
    for r in bad:
        shot=by[r['id']];folder=root/r['id'];folder.mkdir()
        row={**r,'before':original_metrics[r['id']]}
        try:
            if shot['type']=='animation_clip':
                p,why=native_props(c,shot,folder,releases);kind='NativePortraitE419'
            elif shot['type']=='photo':
                x=ps[shot['id']];p,why=photo_props(shot,x,plan['media'][x['asset']],folder);kind='PhotoPortraitE419'
                if p is not None:
                    p=canonical_photo_props(props,shot,p);kind='FilmeEditorial'
            else:p,why=None,'OTHER_ROUTE';kind=None
            row['reason']=why
            if (folder/'archive-inventory.json').is_file():
                inventory=R.read(folder/'archive-inventory.json')
                row['archive_json_names']=[n for n in inventory['assets'] if n.endswith('.json')][:30]
                row['archive_attempts']=[{'tag':x['tag'],'status':x['status']} for x in inventory.get('attempts',[])]
            if p is None:row['status']='REPLAN_REQUIRED'
            else:
                f,contract=render(kind,p,folder)
                local=variant_shot(shot,p,kind)
                check=I.inspecionar({'shots':[local]},f)
                result=check['cenas'][0]
                if shot['type']=='animation_clip':
                    from src.v4.reuso_nativos_e406 import exigir_movimento
                    try:exigir_movimento(f,p['frames'])
                    except ValueError:result['erros'].append('E421-MOVIMENTO-NAO-COMPROVADO')
                check['aprovada']=not result['erros']
                R.write(folder/'variant-screen.json',check)
                after=metrics(result)
                verdict=A.variant_verdict(row['before'],after,row['errors'],result['erros'])
                row.update(after=after,after_errors=result['erros'],media=contract,**verdict)
                # Isolated variant never proves canonical overlays, semantic
                # correctness or approval of the full documentary.
                row['canonical_approval']=False
                row['canonical_compositor_rendered']=kind=='FilmeEditorial'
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
