import {bundle} from '@remotion/bundler';
import {selectComposition,renderMedia} from '@remotion/renderer';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
const root=resolve('../qa_spatial_e40041'),inputProps=JSON.parse(readFileSync(resolve(root,'props.json'),'utf8'));
const rows=new Map();const browserExecutable=process.env.REMOTION_CHROME,chromiumOptions={gl:'swangle'};
const onBrowserLog=l=>{const v=String(l.text||''),prefix='E4004_FRAME ',i=v.indexOf(prefix);if(i>=0){const s=JSON.parse(v.slice(i+prefix.length));rows.set(s.frame,s);}};
try{
 const serveUrl=await bundle({entryPoint:resolve('remotion/src/spatial-e4004.tsx'),publicDir:resolve('public')});
 const composition=await selectComposition({serveUrl,id:'SpatialE4004',inputProps,browserExecutable,chromiumOptions});
 await renderMedia({serveUrl,composition,inputProps,browserExecutable,chromiumOptions,codec:'h264',crf:17,scale:1.5,concurrency:1,outputLocation:resolve(root,'oversampled.mp4'),onBrowserLog,logLevel:'info'});
}finally{writeFileSync(resolve(root,'projection.json'),JSON.stringify({publish:false,frames:[...rows.values()].sort((a,b)=>a.frame-b.frame)},null,2));}
