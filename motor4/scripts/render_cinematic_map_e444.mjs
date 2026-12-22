// Real private ATLAS render using the repository's existing Remotion composition.
// Log actual MapLibre pitch/bearing at idle for every captured frame; no synthetic
// terrain, routes, or factual approval. SHA binding occurs in the Python bridge.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createHash} from 'node:crypto';
import {bundle} from '@remotion/bundler';
import {selectComposition,renderMedia} from '@remotion/renderer';

const [propsPath,outputPath,receiptPath]=process.argv.slice(2);
assert(propsPath&&outputPath&&receiptPath,'arguments: props clip receipt');
const props=JSON.parse(readFileSync(propsPath,'utf8'));
assert.equal(props.e444_camera.schema,'coringa.cartography.camera.e444.v1');
const sha=file=>createHash('sha256').update(readFileSync(file)).digest('hex');
const propsSha=sha(propsPath);
const expected=Math.round(props.e444_camera.duration*30);
const serveUrl=await bundle({entryPoint:resolve('remotion/src/index.ts'),publicDir:resolve('remotion/public')});
const browserExecutable=process.env.REMOTION_CHROME;
const composition=await selectComposition({serveUrl,id:'Formato',inputProps:props,browserExecutable});
assert.equal(composition.width,1080);assert.equal(composition.height,1920);assert.equal(composition.fps,30);
assert(composition.durationInFrames>=expected);
const records=new Map();
await renderMedia({serveUrl,composition,inputProps:props,browserExecutable,codec:'h264',crf:22,
  concurrency:1,frameRange:[0,expected-1],outputLocation:outputPath,onBrowserLog:l=>{
    const msg=String(l.text||''),key='E444_CAMERA_FRAME ',i=msg.indexOf(key);
    if(i<0)return;
    const row=JSON.parse(msg.slice(i+key.length));
    if(Number.isInteger(row.frame)&&row.frame>=0&&row.frame<expected)records.set(row.frame,row);
  }});
const frames=Array.from({length:expected},(_,i)=>records.get(i));
assert(frames.every(Boolean),'missing actual camera frames');
const strength=frames[0].strength;
assert([0,.35,.65,1].includes(strength));
assert(frames.every(f=>f.strength===strength&&Number.isFinite(f.pitch)&&Number.isFinite(f.bearing)));
const maxPitch=Math.max(...frames.map(f=>f.pitch)),maxBearing=Math.max(...frames.map(f=>Math.abs(f.bearing)));
assert(strength===0?maxPitch<.01&&maxBearing<.01:maxPitch>4&&maxBearing>2);
assert.equal(sha(propsPath),propsSha);
writeFileSync(receiptPath,JSON.stringify({schema:'coringa.cartography.camera-render.e444.v1',
  publish:false,props_sha256:propsSha,video_sha256:sha(outputPath),
  mode:strength===0?'PLANAR_FALLBACK':'PERSPECTIVE',strength,max_pitch:maxPitch,max_abs_bearing:maxBearing,
  frames,semantic_approval:false,human_approval:'PENDING'},null,2));
console.log('E444 actual rendered camera',JSON.stringify({frames:frames.length,strength,maxPitch,maxBearing}));
