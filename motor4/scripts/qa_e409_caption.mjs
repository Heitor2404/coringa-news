// E409: browser pixels of the canonical compositor; generated controls only.
// Run AFTER scripts.qa_e408_geometria_sintetica, which creates the crop fixture.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {resolve} from 'node:path';
import {spawnSync} from 'node:child_process';
import {bundle} from '@remotion/bundler';
import {selectComposition,renderStill} from '@remotion/renderer';
const root=resolve('../qa_e408_synthetic'),out=resolve(root,'e409-caption');
mkdirSync(out,{recursive:true});
const control=JSON.parse(readFileSync(resolve(root,'props.json'),'utf8'));
const crop=control.shots.find(s=>s.id==='crop');
assert(crop&&crop.end===2);
// Silent WAV is a fixture, not narration or measured speech.
const wav=Buffer.alloc(44+48000*2*2);
wav.write('RIFF',0);wav.writeUInt32LE(wav.length-8,4);wav.write('WAVEfmt ',8);
wav.writeUInt32LE(16,16);wav.writeUInt16LE(1,20);wav.writeUInt16LE(1,22);
wav.writeUInt32LE(48000,24);wav.writeUInt32LE(96000,28);wav.writeUInt16LE(2,32);
wav.writeUInt16LE(16,34);wav.write('data',36);wav.writeUInt32LE(wav.length-44,40);
const sha=createHash('sha256').update(wav).digest('hex'),audio='e202/'+sha+'.wav';
mkdirSync(resolve('remotion/public/e202'),{recursive:true});writeFileSync(resolve('remotion/public',audio),wav);
const words=['Uma','cidade','cresce'];
const cuts=[0,.65,1.3,2];
const props={...control,shots:[crop],duracao:2,documentary_frame_probe:true,
  scene_narration_asset:audio,documentary_caption_origin:'FRASES_MEDIDAS_LAB',
  documentary_captions:words.map((_,i)=>({start:cuts[i],end:cuts[i+1],words:words.map((w,j)=>({w,hl:i===j}))}))};
const serveUrl=await bundle({entryPoint:resolve('remotion/src/index.ts'),publicDir:resolve('remotion/public')});
const browserExecutable=process.env.REMOTION_CHROME;
const composition=await selectComposition({serveUrl,id:'FilmeEditorial',inputProps:props,browserExecutable});
const samples=[];
for(const frame of [10,30,50]){
  const records=[];
  await renderStill({serveUrl,composition,inputProps:props,browserExecutable,frame,scale:.5,imageFormat:'png',output:resolve(out,frame+'.png'),onBrowserLog:l=>{
    const s=String(l.text||''),i=s.indexOf('E290_TEXT ');
    if(i>=0){const row=JSON.parse(s.slice(i+10));if(row.frame===frame&&row.shot==='crop'&&row.role==='subtitle')records.push(row);}
  }});
  assert(records.length>0,'missing frame-specific caption receipt '+frame);
  const r=records.at(-1);
  assert(r.fits&&!r.evidenceCollision&&!r.unknownEvidenceOverlay,'caption failed protected fit');
  assert.equal(r.subtitleNodes,1,'expected exactly one rendered subtitle node');
  assert.equal(r.text,words.join(' '));
  samples.push({frame,font:r.font,rect:r.rect,actual:r.actual});
}
for(const s of samples.slice(1)){
  assert.equal(s.font,samples[0].font);
  assert.deepEqual(s.rect,samples[0].rect);
  assert(s.actual.every((x,i)=>Math.abs(x-samples[0].actual[i])<1.1),'caption jumped');
}
writeFileSync(resolve(out,'samples.json'),JSON.stringify(samples));
const proof=spawnSync('python',['-c',`
import json,sys
from pathlib import Path
from PIL import Image
import numpy as np
p=Path(sys.argv[1]); rows=json.loads((p/'samples.json').read_text())
centers=[]
for row in rows:
    a=np.asarray(Image.open(p/(str(row['frame'])+'.png')).convert('RGB'))
    l,t,r,b=[round(x*.5) for x in row['rect']]
    a=a[t:b,l:r]
    y,x=np.where((a[:,:,0]>220)&(a[:,:,1]>165)&(a[:,:,2]<85))
    assert len(x)>100, ('missing yellow highlight',row)
    box=a[y.min():y.max()+1,x.min():x.max()+1]
    assert np.count_nonzero(np.max(box,axis=2)<65)>15, ('missing dark glyph',row)
    centers.append(float(x.mean()))
assert centers[0]+10<centers[1] and centers[1]+10<centers[2], centers
print('E409 caption pixel centers:',centers)
`,out],{stdio:'inherit'});
assert.equal(proof.status,0);
console.log('E409 stable phrase and moving yellow marker: synthetic browser proof only; no real narration or editorial approval.');

 // Single stable group, active word driven by measured interval fields, not hl.
const timedOut=resolve(root,'e409-cinema-caption');mkdirSync(timedOut,{recursive:true});
const timedProps={...props,shots:[{...crop,documentary_cinema_style:true}],documentary_captions:[
  {start:0,end:2,words:[{w:'UMA',display:'Uma',hl:false,s:0,e:.55},
  {w:'CIDADE',display:'cidade',hl:true,s:.65,e:1.2},
  {w:'CRESCE',display:'cresce',hl:false,s:1.3,e:2}]}
]};
const timedComp=await selectComposition({serveUrl,id:'FilmeEditorial',inputProps:timedProps,browserExecutable});
const timedRows=[];
for(const frame of [10,18,30,50]){
  const records=[];
  await renderStill({serveUrl,composition:timedComp,inputProps:timedProps,browserExecutable,frame,scale:.5,imageFormat:'png',output:resolve(timedOut,frame+'.png'),onBrowserLog:l=>{
    const line=String(l.text||''),i=line.indexOf('E290_TEXT ');
    if(i>=0){const row=JSON.parse(line.slice(i+10));if(row.frame===frame&&row.shot==='crop'&&row.role==='subtitle')records.push(row);}
  }});
  assert(records.length,'missing timed receipt');
  const r=records.at(-1);assert(r.fits&&!r.evidenceCollision&&!r.unknownEvidenceOverlay);
  assert.equal(r.subtitleNodes,1,'expected exactly one rendered cinematic subtitle node');
  assert.equal(r.text,'Uma cidade cresce');
  timedRows.push({frame,font:r.font,rect:r.rect,actual:r.actual});
}
for(const r of timedRows.slice(1)){
  assert.equal(r.font,timedRows[0].font);assert.deepEqual(r.rect,timedRows[0].rect);
  assert(r.actual.every((v,i)=>Math.abs(v-timedRows[0].actual[i])<1.1),'timed phrase jumped');
}
writeFileSync(resolve(timedOut,'samples.json'),JSON.stringify(timedRows));
const timedProof=spawnSync('python',['-c',`
import json,sys
from pathlib import Path
from PIL import Image
import numpy as np
p=Path(sys.argv[1]);rows=json.loads((p/'samples.json').read_text())
centers=[]
for row in rows:
    a=np.asarray(Image.open(p/(str(row['frame'])+'.png')).convert('RGB'))
    l,t,r,b=[round(v*.5) for v in row['rect']];a=a[t:b,l:r]
    y,x=np.where((a[:,:,0]>220)&(a[:,:,1]>165)&(a[:,:,2]<85))
    if row['frame']==18:
        assert len(x)<10,('no false highlight during silence',len(x))
    else:
        assert len(x)>100
        centers.append(float(x.mean()))
assert centers[0]+10<centers[1] and centers[1]+10<centers[2],centers
print('E409 cinema measured-interval pixel centers:',centers)
`,timedOut],{stdio:'inherit'});
assert.equal(timedProof.status,0);
