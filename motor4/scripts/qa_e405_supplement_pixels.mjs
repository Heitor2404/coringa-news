import {bundle} from '@remotion/bundler';
import {selectComposition,renderMedia} from '@remotion/renderer';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
const root=resolve('../qa_e405_supplement'),fixture=JSON.parse(readFileSync(resolve(root,'fixture.json'),'utf8'));
const serveUrl=await bundle({entryPoint:resolve('remotion/src/qaSupplementRoot.tsx'),publicDir:resolve('remotion/public')});
const browserExecutable=process.env.REMOTION_CHROME;
for(const [name,overlay] of [['baseline',null],['portrait',fixture.overlay]]){
 const inputProps={qa_only:true,film:fixture.film,overlay};
 const composition=await selectComposition({serveUrl,id:'E405SupplementPixelQA',inputProps,browserExecutable});
 const probes=new Map(),contexts=new Map(),text=new Map();
 try{
  await renderMedia({serveUrl,composition,inputProps,browserExecutable,codec:'h264',crf:17,scale:2/3,concurrency:2,outputLocation:resolve(root,name+'.mp4'),logLevel:'info',onBrowserLog:l=>{
    const t=String(l.text||'');
    for(const [prefix,rows] of [['E405_CHART ',probes],['E38851_CONTEXT ',contexts],['E290_TEXT ',text]]){
      const i=t.indexOf(prefix);if(i>=0){const r=JSON.parse(t.slice(i+prefix.length));rows.set(JSON.stringify(r),r);}
    }
  }});
 }finally{
  for(const [label,rows] of [['chart',probes],['context',contexts],['text',text]])writeFileSync(resolve(root,name+'-'+label+'.json'),JSON.stringify([...rows.values()],null,2));
 }
}
