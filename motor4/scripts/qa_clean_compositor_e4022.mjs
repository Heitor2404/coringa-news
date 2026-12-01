import {bundle} from '@remotion/bundler';import {selectComposition,renderMedia} from '@remotion/renderer';import {readFileSync,writeFileSync} from 'node:fs';import {resolve} from 'node:path';
const root=resolve(process.argv[2]||'../qa_e4022'),output=process.argv[3]||'portrait.mp4',scale=Number(process.argv[4]||2/3),inputProps=JSON.parse(readFileSync(resolve(root,'props.json'),'utf8')),rows=new Map(),browserExecutable=process.env.REMOTION_CHROME;
const serveUrl=await bundle({entryPoint:resolve('remotion/src/index.ts'),publicDir:resolve('remotion/public')});
const composition=await selectComposition({serveUrl,id:'FilmeEditorial',inputProps,browserExecutable});
try{await renderMedia({serveUrl,composition,inputProps,browserExecutable,codec:'h264',crf:17,scale,concurrency:2,outputLocation:resolve(root,output),logLevel:'info',onBrowserLog:l=>{const t=String(l.text||''),i=t.indexOf('E290_TEXT ');if(i>=0){const r=JSON.parse(t.slice(i+10));rows.set(JSON.stringify(r),r);}}});}
finally{writeFileSync(resolve(root,'text-probe.json'),JSON.stringify([...rows.values()],null,2));}
