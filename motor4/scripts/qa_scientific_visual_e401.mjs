
import {bundle} from '@remotion/bundler';import {selectComposition,renderMedia} from '@remotion/renderer';import {readFileSync,writeFileSync} from 'node:fs';import {resolve} from 'node:path';
const root=resolve('../qa_scientific_visual_e401'),inputProps=JSON.parse(readFileSync(resolve(root,'props.json'),'utf8')),rows=new Map(),annotations=new Map(),browserExecutable=process.env.REMOTION_CHROME,chromiumOptions={gl:'swangle'};
const serveUrl=await bundle({entryPoint:resolve('remotion/src/e401-science-index.tsx'),publicDir:resolve('remotion/public')});
const composition=await selectComposition({serveUrl,id:'ScienceE401',inputProps,browserExecutable,chromiumOptions});
try{await renderMedia({serveUrl,composition,inputProps,browserExecutable,chromiumOptions,codec:'h264',crf:17,concurrency:1,outputLocation:resolve(root,'portrait.mp4'),logLevel:'info',onBrowserLog:l=>{const t=String(l.text||'');for(const [prefix,store] of [['E401_FRAME ',rows],['E4004_FRAME ',annotations]]){const i=t.indexOf(prefix);if(i>=0){const r=JSON.parse(t.slice(i+prefix.length));store.set(r.frame,r);}}}});}
finally{writeFileSync(resolve(root,'projection.json'),JSON.stringify({publish:false,frames:[...rows.values()].sort((a,b)=>a.frame-b.frame),annotations:[...annotations.values()].sort((a,b)=>a.frame-b.frame)},null,2));}
