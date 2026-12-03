
import React from 'react';
export type P=[number,number];
export type Kind='direction'|'relation'|'flow'|'dimension';
export type Relation={id:string;kind:Kind;label:string;points:P[];labelAt:P;start:number;end:number;fact:string;color?:string;representation:'schematic'|'verified_measurement';measurement?:{value:number;unit:string;source:string}};
export const safe=(p:P)=>p.every(Number.isFinite)&&p[0]>=36&&p[0]<=664&&p[1]>=320&&p[1]<=910;
const length=(a:P,b:P)=>Math.hypot(b[0]-a[0],b[1]-a[1]);
export function geometry(r:Relation,frame:number){
 if(r.kind==='dimension'?(r.representation!=='verified_measurement'||!r.measurement||!Number.isFinite(r.measurement.value)||r.measurement.value<=0||!r.measurement.source||!r.measurement.unit):r.representation!=='schematic')throw Error('RELATION_EVIDENCE');
 if(!r.fact||!r.label||r.label.length>36||r.points.length<2||r.points.length>8||!r.points.every(safe)||!safe(r.labelAt)||r.points.slice(1).some((p,i)=>length(r.points[i],p)<12)||r.kind==='dimension'&&r.points.length!==2)throw Error('RELATION_GEOMETRY '+r.id);
 const segments=r.points.slice(1).map((p,i)=>length(r.points[i],p)),total=segments.reduce((a,b)=>a+b,0);
 const at=(distance:number):P=>{let d=distance;for(let i=0;i<segments.length;i++){const len=segments[i];if(d<=len||i===segments.length-1){const a=r.points[i],b=r.points[i+1],t=Math.max(0,Math.min(1,d/len));return [a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t];}d-=len;}return r.points[0];};
 const end=r.points.at(-1)!,prev=r.points.at(-2)!,len=length(prev,end),u:P=[(end[0]-prev[0])/len,(end[1]-prev[1])/len];
 const arrow=[end,[end[0]-15*u[0]-8*u[1],end[1]-15*u[1]+8*u[0]],[end[0]-15*u[0]+8*u[1],end[1]-15*u[1]-8*u[0]]] as P[];
 if((r.kind==='flow'||r.kind==='direction')&&!arrow.every(safe))throw Error('RELATION_ARROW_OUTSIDE');
 const tick=(p:P):P[]=>[[p[0]-9*u[1],p[1]+9*u[0]],[p[0]+9*u[1],p[1]-9*u[0]]];
 const ticks=[tick(r.points[0]),tick(end)];if(r.kind==='dimension'&&!ticks.flat().every(safe))throw Error('RELATION_TICKS_OUTSIDE');
 const dots=r.kind==='flow'?Array.from({length:Math.max(2,Math.min(6,Math.floor(total/55)))},(_,i)=>at(((frame-r.start)*2.4+i*total/Math.max(2,Math.min(6,Math.floor(total/55))))%total)):[]; // editorial speed, not physical velocity
 return {d:r.points.map((p,i)=>(i?'L':'M')+p.join(' ')).join(' '),arrow,ticks,dots};
}
const line=(a:P,b:P,color:string,key:number)=><line key={key} x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} stroke={color} strokeWidth={3}/>;
export function RelationMark({r,frame}:{r:Relation;frame:number}){
 const g=geometry(r,frame),color=r.color??'#FFD21F',arrow=r.kind==='direction'||r.kind==='flow';
 return <g data-relation={r.id}><path d={g.d} stroke="#101820" strokeWidth={r.kind==='flow'?10:7} strokeLinejoin="round" strokeLinecap="round" fill="none"/><path d={g.d} stroke={color} strokeWidth={r.kind==='flow'?5:3} strokeDasharray={r.kind==='relation'?'9 7':undefined} strokeLinejoin="round" strokeLinecap="round" fill="none"/>{arrow&&<polygon points={g.arrow.map(p=>p.join(',')).join(' ')} fill={color}/>}
 {r.kind==='dimension'&&g.ticks.map((p,i)=>line(p[0],p[1],color,i))}
 {g.dots.map((p,i)=><circle key={i} cx={p[0]} cy={p[1]} r={4.5} fill="#fff" stroke={color} strokeWidth={1.5}/>)}
 <text data-relation-label={r.id} x={r.labelAt[0]} y={r.labelAt[1]} textAnchor="middle" fill={color} stroke="#101820" strokeWidth={5} paintOrder="stroke" fontSize={25} fontWeight={800}>{r.label}</text></g>;
}
