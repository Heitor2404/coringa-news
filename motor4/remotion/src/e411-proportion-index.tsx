import React from 'react';
import {AbsoluteFill,Composition,registerRoot,useCurrentFrame,interpolate,Easing} from 'remotion';
type P={schema:string;publish:boolean;numerator:number;denominator:number;approximate:boolean;frames:number;source:string;coverage_credit:boolean;semantic_review:string};
const check=(p:P)=>{
  if(p.schema!=='coringa.e411.proportion.private.v1'||p.publish!==false||p.coverage_credit!==false||p.semantic_review!=='PENDING'||!Number.isInteger(p.numerator)||!Number.isInteger(p.denominator)||p.numerator<1||p.numerator>=p.denominator||p.denominator>12||!Number.isInteger(p.frames)||p.frames<90||p.frames>240||!p.source.startsWith('https://'))throw Error('E411-PROPORTION-CONTRACT');
};
const Stage:React.FC<P>=p=>{
 const f=useCurrentFrame(),r=interpolate(f,[8,p.frames*.83],[0,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp',easing:Easing.inOut(Easing.cubic)});
 const width=920,gap=12,w=(width-(p.denominator-1)*gap)/p.denominator;
 return <AbsoluteFill style={{background:'#000'}}><svg width="1080" height="1920" viewBox="0 0 1080 1920" style={{fontFamily:'Arial,sans-serif'}}>
 <rect x="0" y="450" width="1080" height="900" fill="#10161C"/>
 <text x="80" y="560" fontSize="35" fill="#B8C4CC" fontWeight="700" letterSpacing="3">PROPORÇÃO CITADA</text>
 <text x="80" y="770" fontSize="156" fill="#F5F2EB" fontWeight="800">{p.approximate?'≈ ':''}{p.numerator}<tspan fill="#B8C4CC" fontSize="100"> / {p.denominator}</tspan></text>
 {Array.from({length:p.denominator},(_,i)=>{
   const x=80+i*(w+gap),progress=i<p.numerator?Math.max(0,Math.min(1,r*p.numerator-i)):0;
   return <g key={i}><rect x={x} y="850" width={w} height="300" rx="9" fill="#303C45"/>
   <rect x={x} y={1150-300*progress} width={w} height={300*progress} rx="8" fill="#FFD21F"/>
   <rect x={x} y="850" width={w} height="300" rx="9" fill="none" stroke="#667783" strokeWidth="2"/></g>
 })}
 <text x="80" y="1250" fontSize="39" fill="#F5F2EB" fontWeight="600">{p.approximate?'Cerca de ':''}{p.numerator} de cada {p.denominator}</text>
 </svg></AbsoluteFill>;
};
registerRoot(()=> <Composition id="ProportionE411" component={Stage} width={1080} height={1920} fps={30} durationInFrames={150}
 defaultProps={{schema:'coringa.e411.proportion.private.v1',publish:false,numerator:2,denominator:3,approximate:true,frames:150,source:'https://example.org',coverage_credit:false,semantic_review:'PENDING'}}
 calculateMetadata={({props})=>{check(props);return {durationInFrames:props.frames};}}/>);
