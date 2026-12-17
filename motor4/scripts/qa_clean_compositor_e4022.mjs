import {bundle} from '@remotion/bundler';import {selectComposition,renderMedia,renderStill} from '@remotion/renderer';import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';import {resolve} from 'node:path';
import {spawnSync} from 'node:child_process';
const root=resolve(process.argv[2]||'../qa_e4022'),output=process.argv[3]||'portrait.mp4',scale=Number(process.argv[4]||2/3),inputProps=JSON.parse(readFileSync(resolve(root,'props.json'),'utf8')),rows=new Map(),details=new Map(),charts=new Map(),contexts=new Map(),browserExecutable=process.env.REMOTION_CHROME;
const serveUrl=await bundle({entryPoint:resolve('remotion/src/index.ts'),publicDir:resolve('remotion/public')});
const preflight=process.env.CORINGA_E408_PREFLIGHT==='1';
const stillProps=preflight?{...inputProps,documentary_frame_probe:true}:inputProps;
let composition=await selectComposition({serveUrl,id:'FilmeEditorial',inputProps:stillProps,browserExecutable});
let rangeOptions={};
if(process.env.CORINGA_PRIVATE_FRAME_RANGE==='1'){const r=JSON.parse(readFileSync(resolve(root,'range.json'),'utf8'));if(r.publish!==false||!inputProps.private_review_only||!inputProps.preview||output!=='candidate.mp4'||!Number.isInteger(r.from)||!Number.isInteger(r.to)||r.from<0||r.to>=composition.durationInFrames||r.to-r.from+1<450||r.to-r.from+1>600)throw Error('E407-PRIVATE-FRAME-RANGE');rangeOptions={frameRange:[r.from,r.to]};}
// E408: stills from the SAME composition/props, before any full render.
// Include each caption group's interior in its own scene, and three scene
// samples; render each frame once. No voice, vision calls or new assets.
const collect=l=>{const t=String(l.text||''),i=t.indexOf('E290_TEXT ');if(i>=0){const r=JSON.parse(t.slice(i+10));rows.set(JSON.stringify(r),r);}const d=t.indexOf('E405_DETAIL ');if(d>=0){const r=JSON.parse(t.slice(d+12));details.set(JSON.stringify(r),r);}for(const [prefix,target] of [['E405_CHART ',charts],['E38851_CONTEXT ',contexts]]){const i=t.indexOf(prefix);if(i>=0){const r=JSON.parse(t.slice(i+prefix.length));target.set(JSON.stringify(r),r);}}};
if(process.env.CORINGA_E408_PREFLIGHT_ONLY==='1'&&process.env.CORINGA_E408_PREFLIGHT!=='1')throw Error('E408-PREFLIGHT-ONLY-REQUIRED');
if(process.env.CORINGA_E408_PREFLIGHT==='1'){
  if(!inputProps.private_review_only||!inputProps.preview||!inputProps.documentary_text_probe||Object.keys(rangeOptions).length)throw Error('E408-PRIVATE-PREFLIGHT');
  const folder=resolve(root,'e408-frames');mkdirSync(folder,{recursive:true});
  const schedule=spawnSync('python',['-m','scripts.qa_preflight_visual_e408',root,'schedule'],{cwd:resolve('..'),stdio:'inherit'});
  if(schedule.status!==0||schedule.error)throw Error('E408-SCHEDULE');
  const semantic=JSON.parse(readFileSync(resolve(root,'e408-semantic-schedule.json'),'utf8'));
  const index=[];
  for(const shot of inputProps.shots){
    const first=Math.round(shot.start*composition.fps),last=Math.round(shot.end*composition.fps)-1;
    if(first>last)throw Error('E408-EMPTY-SCENE');
    const frames=new Set(semantic.filter(x=>x.shot===shot.id).map(x=>x.frame));
    for(const c of inputProps.documentary_captions||[]){
      const a=Math.max(shot.start,c.start),b=Math.min(shot.end,c.end);
      if(b>a){const f=Math.max(first,Math.ceil(a*composition.fps)),e=Math.min(last,Math.ceil(b*composition.fps)-1);if(e>=f)frames.add(Math.floor((f+e)/2));}
    }
    for(const frame of [...frames].sort((a,b)=>a-b)){
      const file='e408-frames/'+frame+'.jpg';
      await renderStill({serveUrl,composition,inputProps:stillProps,browserExecutable,frame,scale:0.5,imageFormat:'jpeg',output:resolve(root,file),onBrowserLog:l=>{
        const t=String(l.text||''),i=t.indexOf('E290_TEXT ');
        if(i>=0){const r=JSON.parse(t.slice(i+10));if(r.frame!==frame||r.shot!==shot.id)return;}
        collect(l);
      }});
      index.push({shot:shot.id,frame,file});
    }
  }
  writeFileSync(resolve(root,'e408-preview-index.json'),JSON.stringify(index,null,2));
  writeFileSync(resolve(root,'text-probe.json'),JSON.stringify([...rows.values()],null,2));
  const check=spawnSync('python',['-m','src.v4.formatos.portao_visual_e408',root],{cwd:resolve('..'),stdio:'inherit'});
  if(check.status!==0||check.error)throw Error('E408-PREFLIGHT-VISUAL-REPROVADO');
  // Isolated geometry-only proof does not authorize an editorial pass or a movie.
  if(process.env.CORINGA_E408_PREFLIGHT_ONLY==='1')process.exit(0);
  if(process.env.CORINGA_E415_PRIVATE_DIAGNOSTIC==='1'){
    if(process.env.CORINGA_E414_DEFER_PIXEL_REVIEW!=='1'||!inputProps.private_review_only||!inputProps.preview)throw Error('E415-DIAGNOSTIC-SCOPE');
    // Explicitly private technical proof only. No semantic PASS is fabricated.
    writeFileSync(resolve(root,'e408-preflight-editorial.json'),JSON.stringify({schema:'coringa.preflight.editorial.e408.v1',publish:false,status:'PENDING_AUTHORIZED_SEMANTIC_REVIEW',human_approval:'PENDING',scenes:[]},null,2));
  }else{
    const editorial=spawnSync('python',['-m','scripts.qa_preflight_visual_e408',root],{cwd:resolve('..'),stdio:'inherit'});
    if(editorial.status!==0||editorial.error)throw Error('E408-PREFLIGHT-EDITORIAL-REPROVADO');
  }
  rows.clear();details.clear();charts.clear();contexts.clear();
  composition=await selectComposition({serveUrl,id:'FilmeEditorial',inputProps,browserExecutable});
}
try{await renderMedia({serveUrl,composition,inputProps,browserExecutable,...rangeOptions,codec:'h264',pixelFormat:'yuv420p',crf:17,scale,concurrency:2,outputLocation:resolve(root,output),logLevel:'info',onBrowserLog:l=>{const t=String(l.text||''),i=t.indexOf('E290_TEXT ');if(i>=0){const r=JSON.parse(t.slice(i+10));rows.set(JSON.stringify(r),r);}const d=t.indexOf('E405_DETAIL ');if(d>=0){const r=JSON.parse(t.slice(d+12));details.set(JSON.stringify(r),r);}for(const [prefix,target] of [['E405_CHART ',charts],['E38851_CONTEXT ',contexts]]){const i=t.indexOf(prefix);if(i>=0){const r=JSON.parse(t.slice(i+prefix.length));target.set(JSON.stringify(r),r);}}}});}
finally{writeFileSync(resolve(root,'text-probe.json'),JSON.stringify([...rows.values()],null,2));writeFileSync(resolve(root,'detail-probe.json'),JSON.stringify([...details.values()],null,2));writeFileSync(resolve(root,'chart-probe.json'),JSON.stringify([...charts.values()],null,2));writeFileSync(resolve(root,'chart-context-probe.json'),JSON.stringify([...contexts.values()],null,2));}
