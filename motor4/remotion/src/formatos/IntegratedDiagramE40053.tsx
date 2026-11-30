
import React from 'react';
import {AbsoluteFill,useCurrentFrame} from 'remotion';
import {RelationMark,geometry,type Relation,type P} from './ExplanatoryRelationsE40053';
type Shape={id:string;d:string;fill:string;stroke?:string;width?:number;motion?:{start:number;end:number;dx:number;dy:number};label?:{text:string;at:P}};
type Caption={start:number;end:number;text:string;keyword:string};
export type Diagram={id:string;title:string;duration:number;publish:false;source:Record<string,string>;shapes:Shape[];relations:Relation[];captions:Caption[]};
export function checkDiagram(p:Diagram){
 if(p.publish!==false||!Number.isInteger(p.duration)||p.duration<30||p.duration>600||!p.shapes.length||!p.relations.length||new Set(p.relations.map(r=>r.id)).size!==p.relations.length)throw Error('DIAGRAM_CONTRACT');
 for(const r of p.relations){if(!p.source[r.fact]?.startsWith('https://')||!Number.isInteger(r.start)||!Number.isInteger(r.end)||r.start<0||r.end>p.duration||r.start>=r.end)throw Error('DIAGRAM_FACT_TIME');for(let f=r.start;f<r.end;f++)geometry(r,f);}
 for(const s of p.shapes){if(!s.d||!s.fill||s.motion&&(s.motion.end<=s.motion.start||s.motion.start<0||s.motion.end>p.duration||![s.motion.dx,s.motion.dy].every(Number.isFinite)))throw Error('DIAGRAM_SHAPE');}
 for(let f=0;f<p.duration;f++)if(p.captions.filter(c=>c.start<=f&&f<c.end).length!==1)throw Error('DIAGRAM_CAPTION');
}
const smooth=(x:number)=>{const q=Math.max(0,Math.min(1,x));return q*q*(3-2*q);};
export const IntegratedDiagram:React.FC<{diagram:Diagram;probe?:boolean}>=({diagram:p,probe})=>{
 const frame=useCurrentFrame();const ref=React.useRef<SVGSVGElement>(null);const cap=p.captions.find(c=>c.start<=frame&&frame<c.end)!;
 const active=p.relations.filter(r=>r.start<=frame&&frame<r.end);
 React.useLayoutEffect(()=>{if(!probe||!ref.current)return;const labels=Array.from(ref.current.querySelectorAll<SVGGraphicsElement>('[data-relation-label],[data-shape-label]')).map(e=>{const b=e.getBBox();return {id:e.getAttribute('data-relation-label')??e.getAttribute('data-shape-label'),x:b.x,y:b.y,w:b.width,h:b.height,fit:b.x>=36&&b.x+b.width<=664&&b.y>=320&&b.y+b.height<=910};});
 const collision=labels.some((a,i)=>labels.slice(i+1).some(b=>a.x<b.x+b.w+5&&b.x<a.x+a.w+5&&a.y<b.y+b.h+5&&b.y<a.y+a.h+5));
 const caption=document.querySelector<HTMLElement>('[data-cap]')!;console.log('E40053_FRAME '+JSON.stringify({frame,ids:active.map(r=>r.id),labels,collision,captionFit:caption.scrollHeight<=caption.clientHeight+1&&caption.scrollWidth<=caption.clientWidth+1}));
 },[frame,probe,p]);
 return <AbsoluteFill style={{background:'#000',fontFamily:'Arial,sans-serif',color:'#fff'}}>
 <div style={{position:'absolute',left:44,top:185,fontSize:30,fontWeight:900,letterSpacing:1}}>CORINGA <span style={{color:'#FFD21F'}}>EXPLICA</span></div>
 <div style={{position:'absolute',left:44,top:230,width:120,height:4,background:'#FFD21F'}}/>
 <div style={{position:'absolute',left:44,top:247,fontSize:27,fontWeight:900,padding:'7px 12px',borderLeft:'4px solid #FFD21F',background:'#14171B'}}>{p.title}</div>
 <svg ref={ref} width="720" height="1280" viewBox="0 0 720 1280" style={{position:'absolute',inset:0}}>
 <defs><clipPath id="stage"><rect x="36" y="320" width="628" height="590"/></clipPath></defs>
 <g clipPath="url(#stage)">{p.shapes.map(s=>{const k=s.motion?smooth((frame-s.motion.start)/(s.motion.end-s.motion.start)):0;return <g key={s.id}><path d={s.d} fill={s.fill} stroke={s.stroke} strokeWidth={s.width??2} strokeLinejoin="round" strokeLinecap="round" transform={s.motion?'translate('+s.motion.dx*k+' '+s.motion.dy*k+')':undefined}/>{s.label&&<text data-shape-label={s.id} x={s.label.at[0]} y={s.label.at[1]} textAnchor="middle" fontSize={23} fontWeight={800} fill="#eee">{s.label.text}</text>}</g>;})}</g>
 {active.map(r=><RelationMark key={r.id} r={r} frame={frame}/>)}</svg>
 <div data-cap style={{position:'absolute',left:44,top:946,width:620,height:105,fontSize:40,fontWeight:900,lineHeight:1.1,letterSpacing:-.8}}>{cap.text.split(' ').map((w,i)=><span key={i} style={{color:w===cap.keyword?'#FFD21F':'#fff'}}>{w}{' '}</span>)}</div>
 <div style={{position:'absolute',left:44,top:1070,fontSize:15,letterSpacing:.6,color:'#C5CED7'}}>ESQUEMA EXPLICATIVO · SEM ESCALA</div>
 </AbsoluteFill>;
};
