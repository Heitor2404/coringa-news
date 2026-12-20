/** E444 — render only precomputed, source-reviewed poses on the E414 camera.
 * The post-voice adapter selects the meaning; this module never invents paths,
 * units, text, coordinates, or unsupported targets. Private review remains.
 */
import React from 'react';
export type SignalKind='circle'|'arrow'|'dotted_line'|'contour'|'marker'|'measurement'|'prohibition'|'alert'|'photo_connector'|'glow'|'tracked_label';
export type SignalFrame={frame:number;target:number[];points:number[][];slot?:number[]};
export type SignalCue={kind:SignalKind;anchor:{at:number;word:string;publish:false};window:{from:number;until:number};frames:SignalFrame[];label?:string};
export type SignalReceipt={schema:'coringa.signals.e444.private.v1';publish:false;asset:string;sha256:string;review:{sha256:string;need_id:string;schema:string;publish:false;fact_ids:string[]};cues:SignalCue[]};
const gold='#FFD34E',cyan='#65E5E3',warn='#FFBD67',dark='#071019';
const kinds:SignalKind[]=['circle','arrow','dotted_line','contour','marker','measurement','prohibition','alert','photo_connector','glow','tracked_label'];
const pathKinds:SignalKind[]=['arrow','dotted_line','contour','measurement','photo_connector'];
const labelKinds:SignalKind[]=['measurement','prohibition','alert','tracked_label'];
const box=(b:unknown):b is number[]=>Array.isArray(b)&&b.length===4&&b.every(Number.isFinite)&&b[0]>=40&&b[1]>=100&&b[2]<=1040&&b[3]<=1770&&b[0]<b[2]&&b[1]<b[3];
const pt=(p:unknown):p is number[]=>Array.isArray(p)&&p.length===2&&p.every(Number.isFinite)&&p[0]>=40&&p[0]<=1040&&p[1]>=100&&p[1]<=1770;
export const validSignals=(r:SignalReceipt,shot:{id:string;start:number;end:number;type:string;asset?:string},caps?:{start:number;end:number;words:{w:string}[]}[])=>{
  if(!r||r.schema!=='coringa.signals.e444.private.v1'||r.publish!==false||!/^[a-f0-9]{64}$/.test(r.sha256)||r.asset!==shot.asset||!['photo','video'].includes(shot.type)||r.asset!==`film_editorial/${r.sha256}.${shot.type==='photo'?'jpg':'mp4'}`||
    r.review?.schema!=='coringa.motion.attached.review.v1'||r.review.publish!==false||r.review.sha256!==r.sha256||r.review.need_id!==shot.id||!r.review.fact_ids?.length||!Array.isArray(r.cues)||r.cues.length!==1)return false;
  return r.cues.every(c=>{
    const a=c.anchor?.at,start=Math.round(c.window?.from*30),end=Math.round(c.window?.until*30);
    if(!kinds.includes(c.kind)||c.anchor?.publish!==false||!Number.isFinite(a)||a<.35||!Number.isInteger(start)||!Number.isInteger(end)||start<0||end>Math.round((shot.end-shot.start)*30)||end-start<42||end-start>65||
      Math.abs(start/30-c.window.from)>1e-7||Math.abs(end/30-c.window.until)>1e-7||a<c.window.from||c.window.until-a<1.4-1e-7||
      !caps?.some(g=>g.start<=shot.start+a+.034&&g.end>shot.start+a&&g.words.some(w=>w.w===c.anchor.word))||!Array.isArray(c.frames)||c.frames.length!==end-start)return false;
    const label=labelKinds.includes(c.kind),path=pathKinds.includes(c.kind);
    if(label?typeof c.label!=='string'||!c.label.length||c.label.length>44:c.label!==undefined)return false;
    return c.frames.every((f,i)=>f.frame===start+i&&box(f.target)&&Array.isArray(f.points)&&f.points.length<=64&&f.points.every(pt)&&
      (path?f.points.length>=(c.kind==='contour'?3:2):f.points.length===0)&&(label?box(f.slot):f.slot===undefined));
  });
};
const ease=(x:number)=>{const p=Math.max(0,Math.min(1,x));return p*p*(3-2*p)};
// Reveal real reviewed segments by their measured screen length, not by a
// fictitious velocity. This is purely an editorial stroke animation.
export const progressivePoints=(pts:number[][],progress:number)=>{
  if(pts.length<2||!Number.isFinite(progress)||progress<=0)return [];
  if(progress>=1)return pts.map(p=>[...p]);
  const lens=pts.slice(1).map((p,i)=>Math.hypot(p[0]-pts[i][0],p[1]-pts[i][1]));
  let remaining=lens.reduce((a,b)=>a+b,0)*progress;
  const out=[pts[0]];
  for(let i=0;i<lens.length;i++){
    const a=pts[i],b=pts[i+1],l=lens[i];
    if(remaining>=l){out.push(b);remaining-=l;continue;}
    const p=l?remaining/l:0;out.push([a[0]+(b[0]-a[0])*p,a[1]+(b[1]-a[1])*p]);break;
  }
  return out;
};
const poly=(pts:number[][])=>pts.map(p=>p.join(',')).join(' ');
const center=(r:number[])=>[(r[0]+r[2])/2,(r[1]+r[3])/2];
const border=(r:number[],from:number[])=>{
  const c=center(r),dx=from[0]-c[0],dy=from[1]-c[1];
  const f=Math.min((r[2]-r[0])/2/Math.max(Math.abs(dx),1e-9),(r[3]-r[1])/2/Math.max(Math.abs(dy),1e-9));
  return [c[0]+dx*f,c[1]+dy*f];
};
const ArrowHead:React.FC<{p:number[][];color:string}>=({p,color})=>{
  if(p.length<2)return null;
  const a=p[p.length-2],b=p[p.length-1],d=Math.hypot(b[0]-a[0],b[1]-a[1]);
  if(d<1)return null;
  const x=(b[0]-a[0])/d,y=(b[1]-a[1])/d;
  return <polygon points={poly([b,[b[0]-x*22-y*9,b[1]-y*22+x*9],[b[0]-x*22+y*9,b[1]-y*22-x*9]])} fill={color} stroke={dark} strokeWidth={2}/>;
};
const Mark:React.FC<{cue:SignalCue;f:SignalFrame;local:number}>=({cue,f,local})=>{
  const {kind}=cue,t=local-cue.window.from,remain=cue.window.until-local;
  const alpha=ease(Math.min(t/.23,remain/.25)),p=ease(t/.68);
  if(alpha<=0)return null;
  const [l,top,r,b]=f.target,[cx,cy]=center(f.target),rx=(r-l)/2+8,ry=(b-top)/2+8;
  const color=kind==='alert'||kind==='prohibition'?warn:kind==='dotted_line'||kind==='photo_connector'?cyan:gold;
  const source=kind==='contour'?[...f.points,f.points[0]]:f.points;
  const points=source.length?progressivePoints(source,p):[];
  const label=f.slot&&cue.label;
  const stroke={strokeLinecap:'round' as const,strokeLinejoin:'round' as const,fill:'none'};
  const ellipse=kind==='circle'||kind==='glow';
  return <g data-signal-e444={kind} opacity={alpha}>
    {ellipse&&<><ellipse cx={cx} cy={cy} rx={rx} ry={ry} pathLength={1} strokeDasharray={`${p} 1`} stroke={dark} strokeWidth={11} {...stroke}/>
      {kind==='glow'&&[20,15,10].map((w,i)=><ellipse key={w} cx={cx} cy={cy} rx={rx} ry={ry} stroke={color} strokeWidth={w} opacity={.055+i*.045} {...stroke}/>)}
      <ellipse cx={cx} cy={cy} rx={rx} ry={ry} pathLength={1} strokeDasharray={`${p} 1`} stroke={color} strokeWidth={5} {...stroke}/></>}
    {kind==='marker'&&<><line x1={cx} y1={top-14} x2={cx} y2={top+4} stroke={dark} strokeWidth={9}/><line x1={cx} y1={top-14} x2={cx} y2={top+4} stroke={color} strokeWidth={4}/><circle cx={cx} cy={top-13} r={8} stroke={dark} strokeWidth={4} fill={color}/></>}
    {points.length>=2&&<><polyline points={poly(points)} stroke={dark} strokeWidth={10} {...stroke} strokeDasharray={kind==='dotted_line'?'2 15':undefined}/>
      <polyline points={poly(points)} stroke={color} strokeWidth={kind==='photo_connector'?3:5} {...stroke} strokeDasharray={kind==='dotted_line'?'2 15':undefined}/>
      {kind==='arrow'&&<ArrowHead p={points} color={color}/>}
      {kind==='measurement'&&p>.95&&[points[0],points[points.length-1]].map((v,i)=><circle key={i} cx={v[0]} cy={v[1]} r={7} fill={color} stroke={dark} strokeWidth={3}/>)}
      {kind==='photo_connector'&&p>.95&&<circle cx={points[points.length-1][0]} cy={points[points.length-1][1]} r={6} fill={color}/>}</>}
    {label&&f.slot&&(()=>{
      const s=f.slot,[x,y,right,bottom]=s,[mx,my]=center(s),special=kind==='alert'||kind==='prohibition',tx=mx+(special?18:0);
      const size=Math.min(36,(right-x-(special?68:36))/Math.max(1,cue.label!.length));
      const lineA=border(s,[cx,cy]),lineB=border(f.target,[mx,my]);
      return <>
        {kind==='tracked_label'&&<><line x1={lineA[0]} y1={lineA[1]} x2={lineB[0]} y2={lineB[1]} stroke={dark} strokeWidth={8}/><line x1={lineA[0]} y1={lineA[1]} x2={lineB[0]} y2={lineB[1]} stroke={color} strokeWidth={3}/><circle cx={lineB[0]} cy={lineB[1]} r={6} fill={color}/></>}
        <rect x={x} y={my-29} width={right-x} height={58} fill={dark} opacity={.88} rx={7}/>
        {special&&(kind==='alert'?<g transform={`translate(${x+24},${my})`}><path d="M 0 -14 L 15 12 L -15 12 Z" stroke={warn} strokeWidth={3} fill="none"/><path d="M 0 -5 L 0 3 M 0 7 L 0 8" stroke={warn} strokeWidth={3} strokeLinecap="round"/></g>:<g transform={`translate(${x+24},${my})`}><circle r={13} fill="none" stroke={warn} strokeWidth={3}/><line x1={-9} y1={-9} x2={9} y2={9} stroke={warn} strokeWidth={3}/></g>)}
        <text x={tx} y={my} fontSize={size} fontWeight={700} fill="#F5F2EB" dominantBaseline="central" textAnchor="middle" fontFamily="Inter,Arial,sans-serif">{cue.label}</text>
      </>;
    })()}
  </g>;
};
export const SignalsE444:React.FC<{receipt:SignalReceipt;frame:number}>=({receipt,frame})=>{
  const local=frame/30,c=receipt.cues.find(v=>local>=v.window.from&&local<v.window.until);
  if(!c)return null;
  const f=c.frames[frame-Math.round(c.window.from*30)];
  return f?<svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{position:'absolute',inset:0,pointerEvents:'none'}}><Mark cue={c} f={f} local={local}/></svg>:null;
};
