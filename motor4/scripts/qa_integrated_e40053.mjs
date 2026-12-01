
import {bundle} from '@remotion/bundler';
import {selectComposition,renderMedia} from '@remotion/renderer';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';import {resolve} from 'node:path';
const diagram=JSON.parse(readFileSync('../benchmarks/e40053/diagrams.json','utf8')).find(x=>x.id===process.env.MAP_CASE);
if(!diagram)throw Error('CASE');
const root=resolve('../qa_integrated_e40053');mkdirSync(root,{recursive:true});
const rows=new Map(),browserExecutable=process.env.REMOTION_CHROME,inputProps={diagram,probe:true,cleanEditorial:process.env.CLEAN_EDITORIAL==='1'};
const serveUrl=await bundle({entryPoint:resolve('remotion/src/e40053-index.tsx'),publicDir:resolve('remotion/public')});
const composition=await selectComposition({serveUrl,id:'IntegratedE40053',inputProps,browserExecutable});
try{await renderMedia({serveUrl,composition,inputProps,browserExecutable,codec:'h264',crf:17,concurrency:2,outputLocation:resolve(root,'portrait.mp4'),logLevel:'info',onBrowserLog:l=>{const t=String(l.text||''),i=t.indexOf('E40053_FRAME ');if(i>=0){const r=JSON.parse(t.slice(i+'E40053_FRAME '.length));rows.set(r.frame,r);}}});}
finally{writeFileSync(resolve(root,'projection.json'),JSON.stringify({publish:false,diagram,cleanEditorial:inputProps.cleanEditorial,frames:[...rows.values()].sort((a,b)=>a.frame-b.frame)},null,2));}
