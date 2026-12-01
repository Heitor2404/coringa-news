
import React from 'react';
import {AbsoluteFill,useCurrentFrame} from 'remotion';
import {RelationMark,geometry,type Relation,type P} from './ExplanatoryRelationsE40053';
type Shape={id:string;d:string;fill:string;reveal?:{start:number;end:number;mode:'fade'|'center-out';center?:number};stroke?:string;width?:number;motion?:{start:number;end:number;dx:number;dy:number;angle?:number;pivot?:P;curve?:'smooth'|'pulse'};label?:{text:string;at:P;followsMotion?:boolean}};
type Caption={start:number;end:number;text:string;keyword:string};
export type Diagram={id:string;title:string;duration:number;publish:false;source:Record<string,string>;shapes:Shape[];relations:Relation[];captions:Caption[]};
export function checkDiagram(p:Diagram){
 if(p.publish!==false||!Number.isInteger(p.duration)||p.duration<30||p.duration>600||!p.shapes.length||!p.relations.length||new Set(p.relations.map(r=>r.id)).size!==p.relations.length)throw Error('DIAGRAM_CONTRACT');
 for(const r of p.relations){if(!p.source[r.fact]?.startsWith('https://')||!Number.isInteger(r.start)||!Number.isInteger(r.end)||r.start<0||r.end>p.duration||r.start>=r.end)throw Error('DIAGRAM_FACT_TIME');for(let f=r.start;f<r.end;f++)geometry(r,f);}
 if(new Set(p.shapes.map(s=>s.id)).size!==p.shapes.length)throw Error('DIAGRAM_SHAPE_ID');
 for(const s of p.shapes){const r=s.reveal;if(r&&(!Number.isInteger(r.start)||!Number.isInteger(r.end)||r.start<0||r.end>p.duration||r.end<=r.start||!['fade','center-out'].includes(r.mode)||r.mode==='center-out'&&(!Number.isFinite(r.center)||r.center!<36||r.center!>664)))throw Error('DIAGRAM_REVEAL');if(!s.d||!s.fill||s.motion&&(s.motion.end<=s.motion.start||s.motion.start<0||s.motion.end>p.duration||![s.motion.dx,s.motion.dy,s.motion.angle??0].every(Number.isFinite)||s.motion.angle!==undefined&&(!s.motion.pivot||!s.motion.pivot.every(Number.isFinite))||s.motion.curve!==undefined&&!['smooth','pulse'].includes(s.motion.curve)))throw Error('DIAGRAM_SHAPE');}
 for(let f=0;f<p.duration;f++)if(p.captions.filter(c=>c.start<=f&&f<c.end).length!==1)throw Error('DIAGRAM_CAPTION');
}
const smooth=(x:number)=>{const q=Math.max(0,Math.min(1,x));return q*q*(3-2*q);};
export const IntegratedDiagram:React.FC<{diagram:Diagram;probe?:boolean;cleanEditorial?:boolean}>=({diagram:p,probe,cleanEditorial=false})=>{
 const frame=useCurrentFrame();const ref=React.useRef<SVGSVGElement>(null);const cap=p.captions.find(c=>c.start<=frame&&frame<c.end)!;
 const active=p.relations.filter(r=>r.start<=frame&&frame<r.end);
 React.useLayoutEffect(()=>{if(!probe||!ref.current)return;const labels=Array.from(ref.current.querySelectorAll<SVGGraphicsElement>('[data-relation-label],[data-shape-label]')).map(e=>{const b=e.getBoundingClientRect(),root=ref.current!.getBoundingClientRect(),sx=720/root.width,sy=1280/root.height;const x=(b.x-root.x)*sx,y=(b.y-root.y)*sy,w=b.width*sx,h=b.height*sy;return {id:e.getAttribute('data-relation-label')??e.getAttribute('data-shape-label'),x,y,w,h,fit:x>=36&&x+w<=664&&y>=320&&y+h<=910};});
 const collision=labels.some((a,i)=>labels.slice(i+1).some(b=>a.x<b.x+b.w+5&&b.x<a.x+a.w+5&&a.y<b.y+b.h+5&&b.y<a.y+a.h+5));
 const caption=document.querySelector<HTMLElement>('[data-cap]');console.log('E40053_FRAME '+JSON.stringify({frame,ids:active.map(r=>r.id),labels,collision,captionFit:cleanEditorial?!caption:!!caption&&caption.scrollHeight<=caption.clientHeight+1&&caption.scrollWidth<=caption.clientWidth+1}));
 },[frame,probe,p,cleanEditorial]);
 return <AbsoluteFill style={{background:'#000',fontFamily:'Arial,sans-serif',color:'#fff'}}>
 {!cleanEditorial&&<><div style={{position:'absolute',left:44,top:185,fontSize:30,fontWeight:900,letterSpacing:1}}>CORINGA <span style={{color:'#FFD21F'}}>EXPLICA</span></div>
 <div style={{position:'absolute',left:44,top:230,width:120,height:4,background:'#FFD21F'}}/>
 <div style={{position:'absolute',left:44,top:247,fontSize:27,fontWeight:900,padding:'7px 12px',borderLeft:'4px solid #FFD21F',background:'#14171B'}}>{p.title}</div></>}
 <svg ref={ref} width="720" height="1280" viewBox="0 0 720 1280" style={{position:'absolute',inset:0}}>
 <defs><clipPath id="stage"><rect x="36" y="320" width="628" height="590"/></clipPath></defs>
 <g clipPath="url(#stage)">{p.shapes.map(s=>{const q=s.motion?Math.max(0,Math.min(1,(frame-s.motion.start)/(s.motion.end-s.motion.start))):0,k=s.motion?.curve==='pulse'?4*q*(1-q):smooth(q);const reveal=s.reveal,progress=reveal?smooth((frame-reveal.start)/(reveal.end-reveal.start)):1;const center=reveal?.center??350,extent=Math.max(center-36,664-center)*progress;const transform=s.motion?'translate('+s.motion.dx*k+' '+s.motion.dy*k+')'+(s.motion.angle!==undefined?' rotate('+s.motion.angle*k+' '+s.motion.pivot![0]+' '+s.motion.pivot![1]+')':''):undefined;return <g key={s.id} opacity={reveal?.mode==='fade'?progress:progress===0?0:1}>{reveal?.mode==='center-out'&&<defs><clipPath id={'shape-reveal-'+s.id}><rect x={center-extent} y={320} width={extent*2} height={590}/></clipPath></defs>}<g clipPath={reveal?.mode==='center-out'?'url(#shape-reveal-'+s.id+')':undefined}><path d={s.d} fill={s.fill} stroke={s.stroke} strokeWidth={s.width??2} strokeLinejoin="round" strokeLinecap="round" transform={transform}/></g>{s.label&&progress===1&&<text data-shape-label={s.id} transform={s.label.followsMotion?transform:undefined} x={s.label.at[0]} y={s.label.at[1]} textAnchor="middle" fontSize={23} fontWeight={800} fill="#eee">{s.label.text}</text>}</g>;})}</g>
 {active.map(r=><RelationMark key={r.id} r={r} frame={frame}/>)}</svg>
 {!cleanEditorial&&<><div data-cap style={{position:'absolute',left:44,top:946,width:620,height:105,fontSize:40,fontWeight:900,lineHeight:1.1,letterSpacing:-.8}}>{cap.text.split(' ').map((w,i)=><span key={i} style={{color:w===cap.keyword?'#FFD21F':'#fff'}}>{w}{' '}</span>)}</div>
 <div style={{position:'absolute',left:44,top:1070,fontSize:15,letterSpacing:.6,color:'#C5CED7'}}>ESQUEMA EXPLICATIVO · SEM ESCALA</div></>}
 </AbsoluteFill>;
};
