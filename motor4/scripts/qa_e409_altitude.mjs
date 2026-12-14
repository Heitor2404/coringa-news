// E409: isolated Remotion browser proof, no provider, no voice, no publication.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {resolve} from 'node:path';
import {spawnSync} from 'node:child_process';
import {bundle} from '@remotion/bundler';
import {selectComposition,renderStill} from '@remotion/renderer';
const out=resolve('../qa_e409_altitude');mkdirSync(out,{recursive:true});
const data=JSON.parse(readFileSync(resolve('remotion/src/formatos/altitude-comparison-e409-fixture.json'),'utf8'));
const inputProps={data,duracao:data.frames[5]/30,private_review_only:true,probe:true};
const serveUrl=await bundle({entryPoint:resolve('remotion/src/index.ts'),publicDir:resolve('remotion/public')});
const browserExecutable=process.env.REMOTION_CHROME;
const composition=await selectComposition({serveUrl,id:'ProvaAltitudeE409',inputProps,browserExecutable});
assert.equal(composition.durationInFrames,525);assert.equal(composition.fps,30);
const samples=[];
for(const frame of [40,125,275,315,410,510]){
  const records=[];
  await renderStill({serveUrl,composition,inputProps,browserExecutable,frame,scale:.5,imageFormat:'png',output:resolve(out,frame+'.png'),onBrowserLog:l=>{
    const s=String(l.text||''),i=s.indexOf('E409_ALTITUDE ');
    if(i>=0){const r=JSON.parse(s.slice(i+14));if(r.frame===frame)records.push(r);}
  }});
  assert(records.length,'missing receipt '+frame);
  samples.push(records.at(-1));
}
assert.deepEqual(samples.map(s=>s.beat),[0,1,1,2,3,4]);
const y=v=>1070-620*v/14000;
for(const r of samples){
  assert.equal(r.publish,false);assert.deepEqual(r.axis,[450,1070]);
  assert(Math.abs(r.targetY-y(3048))<1e-6);assert(Math.abs(r.terrainY-y(4500))<1e-6);
  assert(Math.abs(r.cruise[0]-y(12802))<1e-6);assert(Math.abs(r.cruise[1]-y(9144))<1e-6);
}
assert.equal(samples[0].targetProgress,0);assert.equal(samples[0].terrainProgress,0);
assert.equal(samples[2].arrowProgress,1);assert.equal(samples[3].terrainProgress,0);
assert.equal(samples[4].terrainProgress,1);assert.equal(samples[4].conflictProgress,0);assert.equal(samples[5].conflictProgress,1);
writeFileSync(resolve(out,'samples.json'),JSON.stringify(samples));
const proof=spawnSync('python',['-c',`
from pathlib import Path
from PIL import Image
import json,sys,numpy as np
p=Path(sys.argv[1]); rows=json.loads((p/'samples.json').read_text())
def read(f):return np.asarray(Image.open(p/(str(f)+'.png')).convert('RGB'))
def gold(a):return (a[:,:,0]>200)&(a[:,:,1]>150)&(a[:,:,2]<100)
a0,a2,a3,a4,a5=map(read,[40,275,315,410,510])
# Source scale .5, test target line, terrain line, and conflict marker separately.
ty=round(rows[0]['targetY']*.5); gy=round(rows[0]['terrainY']*.5)
assert gold(a0[ty-2:ty+3,145:315]).sum()<8
assert gold(a2[ty-2:ty+3,145:315]).sum()>60
def brown(a):
    return (a[:,:,0]>140)&(a[:,:,1]>80)&(a[:,:,1]<175)&(a[:,:,2]<140)&(a[:,:,0]>a[:,:,1]+25)
assert brown(a3[gy-2:gy+3,145:315]).sum()<8
assert brown(a4[gy-2:gy+3,145:315]).sum()>80
assert gold(a5[gy-10:gy+10,337:357]).sum()>gold(a4[gy-10:gy+10,337:357]).sum()+15
print('E409 altitude browser pixels: target line, terrain line and conflict marker verified.')
`,out],{stdio:'inherit'});assert.equal(proof.status,0);
console.log('E409 altitude proof: 6 frames; proportional geometry and progressive disclosure. Not a flight or editorial approval.');
