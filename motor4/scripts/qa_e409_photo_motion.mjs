// E409: generated fixture only. Verify actual source pixels and moving marker.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync,writeFileSync,mkdirSync,copyFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {spawnSync} from 'node:child_process';
import {bundle} from '@remotion/bundler';
import {selectComposition,renderStill} from '@remotion/renderer';
const root=resolve('../qa_e408_synthetic'),out=resolve(root,'e409-photo-motion');
mkdirSync(out,{recursive:true});
const control=JSON.parse(readFileSync(resolve(root,'props.json'),'utf8'));
const crop=control.shots.find(s=>s.id==='crop');
assert(crop);
const src=resolve('remotion/public',crop.asset),sha=createHash('sha256').update(readFileSync(src)).digest('hex');
const asset='film_editorial/'+sha+'.jpg';
mkdirSync(resolve('remotion/public/film_editorial'),{recursive:true});copyFileSync(src,resolve('remotion/public',asset));
const detail={bbox:[.48,.48,.52,.52],sha256:sha,revisao_id:'synthetic-fixture-only',status:'PRIVATE_DETAIL_REVIEW_PENDING'};
const shots=[{...crop,id:'zoom',asset,start:0,end:3,documentary_detail_roi:detail},
  {...crop,id:'bad-binding',asset,start:3,end:6,documentary_detail_roi:{...detail,sha256:'0'.repeat(64)}}];
const props={...control,shots,duracao:6,documentary_frame_probe:true};
const serveUrl=await bundle({entryPoint:resolve('remotion/src/index.ts'),publicDir:resolve('remotion/public')});
const browserExecutable=process.env.REMOTION_CHROME;
const composition=await selectComposition({serveUrl,id:'FilmeEditorial',inputProps:props,browserExecutable});
const rows=[];
for(const [frame,id] of [[3,'zoom'],[24,'zoom'],[60,'zoom'],[93,'bad-binding'],[150,'bad-binding']]){
  const records=[];
  await renderStill({serveUrl,composition,inputProps:props,browserExecutable,frame,scale:.5,imageFormat:'png',output:resolve(out,frame+'.png'),onBrowserLog:l=>{
    const t=String(l.text||''),i=t.indexOf('E290_TEXT ');
    if(i>=0){const r=JSON.parse(t.slice(i+10));if(r.frame===frame&&r.shot===id)records.push(r);}
  }});
  assert(records.length>0,'missing receipt '+frame);
  assert(records.every(r=>r.fits&&!r.evidenceCollision&&!r.unknownEvidenceOverlay),'text collided at '+frame);
  rows.push({frame,id});
}
writeFileSync(resolve(out,'samples.json'),JSON.stringify(rows));
const proof=spawnSync('python',['-c',`
from PIL import Image
from pathlib import Path
import numpy as np,sys
p=Path(sys.argv[1])
def count(n):
    a=np.asarray(Image.open(p/(str(n)+'.png')).convert('RGB'))
    mask=(a[:,:,0]>160)&(a[:,:,1]<85)&(a[:,:,2]>100)
    y,x=np.where(mask)
    assert len(x)>100
    return len(x),(x.mean(),y.mean())
a,b,c,d,e=map(count,[3,24,60,93,150])
assert a[0]<b[0]<c[0] and c[0]>a[0]*1.35,(a,b,c)
assert abs(d[0]-e[0])<=2,(d,e)
assert max(abs(a[1][i]-c[1][i]) for i in range(2))<4,(a,c)
print('E409 protected photo zoom pixels:',a,b,c,'bad-binding fallback:',d,e)
`,out],{stdio:'inherit'});
assert.equal(proof.status,0);
console.log('E409 synthetic source-bound zoom; no real-media approval.');
