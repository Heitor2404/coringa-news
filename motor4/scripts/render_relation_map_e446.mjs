// Canonical source-bound relation render; record actual MapLibre idle frames.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createHash} from 'node:crypto';
import {bundle} from '@remotion/bundler';
import {selectComposition,renderMedia} from '@remotion/renderer';
const [propsPath,outputPath,receiptPath]=process.argv.slice(2);
assert(propsPath&&outputPath&&receiptPath,'arguments: props clip receipt');
const props=JSON.parse(readFileSync(propsPath,'utf8')),req=props.e446_relation;
assert.equal(req.schema,'coringa.cartography.relation.e446.v1');
const sha=file=>createHash('sha256').update(readFileSync(file)).digest('hex');
const propsSha=sha(propsPath),expected=Math.round(req.duration*30);
const serveUrl=await bundle({entryPoint:resolve('remotion/src/index.ts'),publicDir:resolve('remotion/public')});
const browserExecutable=process.env.REMOTION_CHROME;
const composition=await selectComposition({serveUrl,id:'Formato',inputProps:props,browserExecutable});
assert.equal(composition.width,1080);assert.equal(composition.height,1920);assert.equal(composition.fps,30);
assert(composition.durationInFrames>=expected);
const records=new Map();
await renderMedia({serveUrl,composition,inputProps:props,browserExecutable,codec:'h264',crf:22,
  concurrency:1,frameRange:[0,expected-1],outputLocation:outputPath,onBrowserLog:l=>{
    const msg=String(l.text||''),key='E446_RELATION_FRAME ',i=msg.indexOf(key);
    if(i<0)return;
    const row=JSON.parse(msg.slice(i+key.length));
    if(Number.isInteger(row.frame)&&row.frame>=0&&row.frame<expected)records.set(row.frame,row);
  }});
const frames=Array.from({length:expected},(_,i)=>records.get(i));
assert(frames.every(Boolean),'missing actual map frames');
assert(frames.every(f=>Math.abs(f.pitch)<.01&&Math.abs(f.bearing)<.01&&Number.isFinite(f.zoom)));
assert.equal(sha(propsPath),propsSha);
writeFileSync(receiptPath,JSON.stringify({schema:'coringa.cartography.relation-render.e446.v1',
  publish:false,props_sha256:propsSha,video_sha256:sha(outputPath),mode:req.mode,
  frames,semantic_approval:false,human_approval:'PENDING'},null,2));
