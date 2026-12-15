"""Private proof using only actual reviewed checkpoint candidates.

The production selector and bridge create the shot; the canonical compositor
prepares it. Never enlarge a review scope, invent annotations or award seconds.
"""
import copy,json,math,sys
from pathlib import Path
from PIL import Image
from src.v4.formatos import ponte_cobertura_filme as P, filme_editorial as F
from scripts.e409_integrated_portfolio import validate_checkpoint
from scripts.qa_e410_surface_native import sha,cmd,probe,expected,mae

def candidate_plan(case,ident,x):
    # One existing need as a technical excerpt, NOT a new editorial script.
    span=math.floor(x['cap']*30+1e-6)
    if span<math.ceil(x.get('min',1.4)*30-1e-6):raise ValueError('E410-EXCERPT-CLOCK')
    chapter=next(ch for ch in case['chapters'] if ident in ch['needs'])
    fragment=copy.deepcopy(case)
    fragment['chapters']=[{**chapter,'needs':[ident]}]
    for field in ('comparacoes_revisadas','quantitative_relations'):
        fragment.pop(field,None)
    return P.plano(fragment,{ident:x},[span])

def check_pixels(props,original,clip,out):
    s=props['shots'][0];q=s['documentary_surface_e410'];span=s['end']-s['start']
    w,h=s['source_dimensions'];scale=max(1080/w,1080/h)
    vw,vh=1080/(w*scale),1080/(h*scale)
    x,y,r,b=q['roi'];position=q['position'];left=(1-vw)*position[0];top=(1-vh)*position[1]
    if not (left>=x-2e-6 and top>=y-2e-6 and left+vw<=r+2e-6 and top+vh<=b+2e-6):
        raise ValueError('E410-REAL-ROI')
    dx=min(.05,max(0,(r-x-vw)/4));dy=min(.05,max(0,(b-y-vh)/4))
    endpos=[.5 if vw>=1 else min(r-vw,max(x,left+dx))/(1-vw),.5 if vh>=1 else min(b-vh,max(y,top+dy))/(1-vh)]
    rows=[]
    for t in [0.1,span/2,max(.1,span-.15)]:
        f=probe(clip,t);f.save(out/f'frame-{round(t*30)}.png')
        if s['type']=='photo':
            src=Image.open(original).convert('RGB')
            pt=min(1,max(0,(t-.25)/max(.8,span-.65))) if span>=2.4 else 0
            a=pt*pt*(3-2*pt)
            pos=[v+(z-v)*a for v,z in zip(position,endpos)]
        else:
            src=probe(original,s.get('source_in_seconds',0)+t);pos=position
        error=mae(f.crop((0,120,1080,1200)),expected(src,pos))
        rows.append({'at':t,'source_crop_mae':round(error,3)})
    if any(r['source_crop_mae']>22 for r in rows):raise ValueError('E410-REAL-SOURCE-PIXELS '+str(rows))
    return rows

def main(caseid):
    root=Path('stage_documental/dirigida-'+caseid);out=Path('stage_documental/e410-real-surfaces')/caseid;out.mkdir(parents=True,exist_ok=True)
    report=json.loads((root/'revisao.json').read_text());verified=validate_checkpoint(report,root)
    case=report['case'];chosen,gate=P.preparar_cobertura(report,case)
    rows=[];proved=0
    for ident,x in chosen.items():
        if x['kind'] not in ('photo','video'):continue
        c=x['candidate'];a=c['aquisicao'];w,h=a['width'],a['height']
        row={'need':ident,'kind':x['kind'],'source_sha256':a['sha256'],'source_dimensions':[w,h],
             'integral_area':round(min((w/h)/(1080/1920),(1080/1920)/(w/h)),5),
             'planned_area':round(P.ocupacao_cinematografica(x),5),'status':'UNCHANGED','coverage_credit':False}
        rows.append(row)
        if row['planned_area']<=row['integral_area']+.01 or proved>=2:continue
        stage=out/ident;stage.mkdir(exist_ok=True)
        try:
            plan=candidate_plan(case,ident,x)
            F.preparar(plan,stage,Path('motor4/remotion/public'),fragmento_misto=True)
            props=json.loads((stage/'props.json').read_text())
            s=props['shots'][0]
            if not s.get('documentary_surface_e410'):
                row['status']='OTHER_CANONICAL_COMPOSITION';continue
            original=Path(c['local_source'])
            if sha(original)!=a['sha256']:raise ValueError('E410-REAL-SHA')
            clip=stage/'proof.mp4'
            cmd(['npx','--no-install','remotion','render','remotion/src/index.ts','FilmeEditorial',str(clip.resolve()),
                 '--props='+str((stage/'props.json').resolve()),'--codec=h264','--crf=22','--concurrency=1','--public-dir=remotion/public','--log=error'],cwd='motor4')
            row['pixel_samples']=check_pixels(props,original,clip,stage)
            row.update(status='PRIVATE_REAL_PIXEL_PROOF',actual_area=.5625,clip_sha256=sha(clip));proved+=1
        except (ValueError,RuntimeError,KeyError,OSError,TypeError) as exc:
            row.update(status='BLOCKED',reason=str(exc)[:400])
    result={'case':caseid,'checkpoint':verified,'capacity_s':gate['capacidade_s'],'rows':rows,'real_proofs':proved,
            'publish':False,'coverage_credit':False,'human_approval':'PENDING'}
    (out/'summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print('E410 REAL SURFACES '+json.dumps(result,ensure_ascii=False),flush=True)
    if any(r['status']=='BLOCKED' for r in rows):raise SystemExit(1)
if __name__=='__main__':main(sys.argv[1])
