import {bundle} from '@remotion/bundler';
import {selectComposition,renderStill,renderMedia} from '@remotion/renderer';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {resolve} from 'node:path';
const root=resolve('../qa_spatial_e4005'),inputProps=JSON.parse(readFileSync(resolve(root,'props.json'),'utf8'));
const rows=new Map(),cameras=new Map();const browserExecutable=process.env.REMOTION_CHROME,chromiumOptions={gl:'swangle'};
const onBrowserLog=l=>{const v=String(l.text||'');for(const [prefix,map] of [['E4004_FRAME ',rows],['E4005_CAMERA ',cameras]]){const i=v.indexOf(prefix);if(i>=0){const s=JSON.parse(v.slice(i+prefix.length));map.set(s.frame,s);}}};
const attempts=[];const write=(n,v)=>writeFileSync(resolve(root,n),JSON.stringify(v,null,2));
const timeline=inputProps.plan.timeline;
const samples=a=>[.15,.5,.85].map(f=>a.start_frame+Math.floor((a.end_frame-a.start_frame)*f));
try{
 const serveUrl=await bundle({entryPoint:resolve('remotion/src/spatial-e4005.tsx'),publicDir:resolve('public')});
 const composition=await selectComposition({serveUrl,id:'SpatialE4005',inputProps,browserExecutable,chromiumOptions});
 mkdirSync(resolve(root,'preflight'),{recursive:true});
 // Same renderer/pose, full-resolution geometry but only three stills per event.
 for(const a of inputProps.plan.annotations){
  const beat=inputProps.plan.beats[a.shot],original={yaw:beat.yaw,elev:beat.elev,padding:beat.padding};
  const options=[original,...(beat.mode==='detail'?[{...original,yaw:original.yaw+.65},{...original,yaw:original.yaw-.65},{...original,yaw:original.yaw+1.3},{...original,yaw:original.yaw-1.3}].map(o=>({...o,yaw:Math.atan2(Math.sin(o.yaw),Math.cos(o.yaw))})):[])];
  let accepted=false;
  for(let k=0;k<options.length;k++){
   Object.assign(beat,options[k]);const evidence=[];
   for(const frame of samples(a)){
    rows.clear();cameras.clear();
    await renderStill({serveUrl,composition,inputProps,browserExecutable,chromiumOptions,frame,output:resolve(root,'preflight',a.id+'-'+k+'-'+frame+'.png'),imageFormat:'png',scale:.5,onBrowserLog,logLevel:'info'});
    const r=rows.get(frame)?.rows?.find(x=>x.id===a.id);
    evidence.push({frame,row:r??null,camera:cameras.get(frame)??null});
   }
   const ok=evidence.every(e=>e.row?.status==='VISIBLE')&&new Set(evidence.map(e=>e.row?.direction).filter(x=>x!==undefined)).size<=1;
   attempts.push({id:a.id,shot:a.shot,option:k,view:options[k],accepted:ok,evidence});write('preflight.json',{publish:false,attempts,complete:false});
   if(ok){accepted=true;break;}
  }
  if(!accepted){Object.assign(beat,original);throw Error('PREFLIGHT_REPLAN_REQUIRED '+a.id);}
 }
 // Recheck all events together on final props; no candidate deemed approved by stills alone.
 for(const a of inputProps.plan.annotations)for(const frame of samples(a)){
  rows.clear();await renderStill({serveUrl,composition,inputProps,browserExecutable,chromiumOptions,frame,output:resolve(root,'preflight','final-'+a.id+'-'+frame+'.png'),imageFormat:'png',scale:.5,onBrowserLog,logLevel:'info'});
  if(rows.get(frame)?.rows?.find(x=>x.id===a.id)?.status!=='VISIBLE')throw Error('PREFLIGHT_FINAL_RECHECK '+a.id);
 }
 write('preflight.json',{publish:false,attempts,complete:true,limitation:'Three sampled stills per event; full-film QA still mandatory.'});
 write('selected-props.json',inputProps);const originalPlan=JSON.parse(readFileSync(resolve(root,'plan.json'),'utf8'));originalPlan.plan=inputProps.plan;write('plan.json',originalPlan);
 rows.clear();cameras.clear();
 await renderMedia({serveUrl,composition,inputProps,browserExecutable,chromiumOptions,codec:'h264',crf:17,scale:1.5,concurrency:1,outputLocation:resolve(root,'oversampled.mp4'),onBrowserLog,logLevel:'info'});
}finally{write('projection.json',{publish:false,frames:[...rows.values()].sort((a,b)=>a.frame-b.frame)});write('camera-diagnostics.json',{publish:false,frames:[...cameras.values()].sort((a,b)=>a.frame-b.frame)});}
