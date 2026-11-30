
import React,{useLayoutEffect,useMemo} from 'react';
import {AbsoluteFill,useCurrentFrame} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import {Vector3,CatmullRomCurve3,Quaternion,Box3,PerspectiveCamera} from 'three';
type Vec=[number,number,number];
type Residue={seq:number;base:string;sugar:Vec;center:Vec};
type Data={strands:Residue[][];pairs:{a:Residue;b:Residue;distance_angstrom:number}[]};
export type Plan={kind:'dna'|'waves';duration:number;title:string;source:string;data?:Data;amplitude?:number;sigma?:number};
const GOLD='#FFD21F',W=720,H=1280;
const colors=['#51C9EB','#F28D68'];
function DNA({data,frame,probe,clean=false}:{data:Data;frame:number;probe:boolean;clean?:boolean}){
 const {camera,scene,gl}=useThree();
 const model=useMemo(()=>{
  const origin=new Vector3();const mid=data.pairs.map(p=>new Vector3(...p.a.center).add(new Vector3(...p.b.center)).multiplyScalar(.5));for(const p of mid)origin.add(p);origin.divideScalar(mid.length);
  const axis=mid.at(-1)!.clone().sub(mid[0]).normalize();const q=new Quaternion().setFromUnitVectors(axis,new Vector3(0,1,0));
  const transform=(v:Vec)=>new Vector3(...v).sub(origin).applyQuaternion(q);
  const strands=data.strands.map(s=>s.map(r=>({...r,s:transform(r.sugar),c:transform(r.center)})));
  const pairs=data.pairs.map(p=>({a:transform(p.a.center),b:transform(p.b.center),ba:p.a.base,bb:p.b.base}));
  const bounds=new Box3().setFromPoints(strands.flatMap(s=>s.flatMap(r=>[r.s,r.c])));return {strands,pairs,bounds};
 },[data]);
 const focus=frame>=144,theta=.45+frame*.009;
 useLayoutEffect(()=>{const cam=camera as PerspectiveCamera;const size=model.bounds.getSize(new Vector3());const dist=Math.max(size.y/2/Math.tan(35*Math.PI/360)*(clean?1.35:1.5),size.x/2/Math.tan(35*Math.PI/360)*(clean?470:H)/W*1.2);
  const mid=model.pairs[5].a.clone().add(model.pairs[5].b).multiplyScalar(.5);const t=focus?Math.min(1,(frame-144)/35):0;
  const target=mid.multiplyScalar(t);cam.position.copy(target).add(new Vector3(Math.sin(theta),.07,Math.cos(theta)).multiplyScalar(dist*(1-(clean?.18:.36)*t)));cam.lookAt(target);cam.updateMatrixWorld(true);scene.updateMatrixWorld(true);gl.render(scene,camera);
  if(probe)console.log('E4013_FRAME '+JSON.stringify({frame,kind:'dna',pairs:model.pairs.length,strands:model.strands.length,focus,theta}));
 },[camera,scene,gl,model,frame,theta,focus,probe,clean]);
 const cylinder=(a:Vector3,b:Vector3,color:string,r:number,key:string)=>{const dir=b.clone().sub(a),q=new Quaternion().setFromUnitVectors(new Vector3(0,1,0),dir.clone().normalize());return <mesh key={key} position={a.clone().add(b).multiplyScalar(.5)} quaternion={q}><cylinderGeometry args={[r,r,dir.length(),10]}/><meshStandardMaterial color={color} roughness={.64}/></mesh>;};
 return <>
 {model.strands.map((s,i)=><group key={i}><mesh><tubeGeometry args={[new CatmullRomCurve3(s.map(r=>r.s)),110,.52,12,false]}/><meshStandardMaterial color={colors[i]} roughness={.48}/></mesh>{s.map((r,j)=><group key={j}><mesh position={r.s}><sphereGeometry args={[.65,16,12]}/><meshStandardMaterial color={colors[i]} roughness={.55}/></mesh>{cylinder(r.s,r.c,colors[i],.29,'base-link') }<mesh position={r.c}><sphereGeometry args={[.7,16,12]}/><meshStandardMaterial color={colors[i]} roughness={.5}/></mesh></group>)}</group>)}
 {model.pairs.map((p,i)=>cylinder(p.a,p.b,focus&&i===5?GOLD:'#8795a7',focus&&i===5?.35:.18,'pair-'+i))}
 </>;
}
export function pulse(x:number,center:number,sigma:number,amp:number){return amp*Math.exp(-.5*((x-center)/sigma)**2);}
export function waves(frame:number,amp:number,sigma:number){const destructive=frame>=120,f=frame%120,t=f/119,center1=110+500*t,center2=610-500*t;const a=Array.from({length:181},(_,i)=>{const x=55+i*610/180;const p=pulse(x,center1,sigma,amp),q=pulse(x,center2,sigma,destructive?-amp:amp);return {x,p,q,sum:p+q};});return {a,destructive,center1,center2};}
function Waves({frame,plan,probe,clean=false}:{frame:number;plan:Plan;probe:boolean;clean?:boolean}){
 const w=waves(frame,plan.amplitude!,plan.sigma!);
 const path=(key:'p'|'q'|'sum',y:number)=>w.a.map((p,i)=>(i?'L':'M')+p.x.toFixed(2)+' '+(y-p[key]).toFixed(2)).join(' ');
 const peak=Math.max(...w.a.map(p=>Math.abs(p.sum)));
 useLayoutEffect(()=>{if(probe)console.log('E4013_FRAME '+JSON.stringify({frame,kind:'waves',peak,destructive:w.destructive,center1:w.center1,center2:w.center2,samples:w.a.filter((_,i)=>i%30===0)}));},[frame,peak,w,probe]);
 return <svg width={W} height={clean?470:H} viewBox={clean?"0 315 720 590":undefined} style={{position:'absolute',inset:0}}>
 <defs><linearGradient id="wavefill" x1="0" y1="0" x2="0" y2="1"><stop stopColor="#FFD21F" stopOpacity=".34"/><stop offset="1" stopColor="#FFD21F" stopOpacity=".03"/></linearGradient></defs>
 <rect x="36" y="329" width="648" height="560" rx="12" fill="#0E1824"/>
 {[430,590,780].map((y,i)=><g key={y}><path d={'M55 '+y+' H665'} stroke="#6B8093" strokeOpacity=".55" strokeDasharray="5 7"/><text x="58" y={y-73} fill={i===0?colors[0]:i===1?colors[1]:GOLD} fontSize="25" fontWeight="800">{['ONDA A','ONDA B','RESULTADO'][i]}</text></g>)}
 <path d={path('p',430)} stroke={colors[0]} strokeWidth="5" fill="none" strokeLinecap="round"/><path d={path('q',590)} stroke={colors[1]} strokeWidth="5" fill="none" strokeLinecap="round"/>
 <path d={path('sum',780)+' L665 780 L55 780 Z'} fill="url(#wavefill)"/><path d={path('sum',780)} stroke={GOLD} strokeWidth="6" fill="none" strokeLinecap="round"/>
 <text x="360" y="872" fill="#e5ecf2" fontSize="25" fontWeight="800" textAnchor="middle">{w.destructive?'PULSOS DE SINAIS OPOSTOS':'PULSOS DE MESMO SINAL'}</text></svg>;
}
export const ScientificExact:React.FC<{plan:Plan;probe?:boolean;clean?:boolean}>=({plan,probe=false,clean=false})=>{
 const frame=useCurrentFrame(),dna=plan.kind==='dna';
 const text=dna?(frame<80?'Este trecho de DNA tem duas fitas.':frame<144?'As fitas se enrolam em dupla hélice.':'As bases formam pares complementares.'):(frame<120?'Pulsos de mesmo sinal se somam.':'Pulsos opostos podem se cancelar.');
 const word=dna?(frame<80?'duas':frame<144?'hélice.':'complementares.'):(frame<120?'somam.':'cancelar.');
 // E402: clean export reserves the shared compositor's title and caption lanes.
 // Labels that explain the scene remain inside its stage; no brand, section, speech or credits are baked.
 if(clean)return <AbsoluteFill style={{background:'#000',fontFamily:'Arial,sans-serif'}}>
 <div data-clean-stage="true" style={{position:'absolute',left:0,top:315,width:W,height:470,overflow:'hidden',background:'#101922'}}>
 {dna?<ThreeCanvas width={W} height={470} gl={{antialias:true}} camera={{fov:35,position:[0,0,60],near:.1,far:500}}><color attach="background" args={['#101922']}/><hemisphereLight args={['#e1f2ff','#4c5364',1.8]}/><directionalLight position={[15,20,30]} intensity={2.8}/><directionalLight position={[-15,-5,-10]} intensity={1.2}/><DNA data={plan.data!} frame={frame} probe={probe} clean/></ThreeCanvas>:<Waves frame={frame} plan={plan} probe={probe} clean/>}
 {dna&&frame>=144&&<div style={{position:'absolute',left:30,top:16,fontSize:23,fontWeight:800,color:GOLD}}>PARES DE BASES</div>}
 </div></AbsoluteFill>;
 return <AbsoluteFill style={{background:'#000',fontFamily:'Arial,sans-serif',color:'#fff'}}>
 {dna?<><ThreeCanvas width={W} height={H} gl={{antialias:true}} camera={{fov:35,position:[0,0,60],near:.1,far:500}}><color attach="background" args={['#101922']}/><hemisphereLight args={['#e1f2ff','#4c5364',1.8]}/><directionalLight position={[15,20,30]} intensity={2.8}/><directionalLight position={[-15,-5,-10]} intensity={1.2}/><DNA data={plan.data!} frame={frame} probe={probe}/></ThreeCanvas><AbsoluteFill style={{pointerEvents:'none',background:'linear-gradient(180deg,#000 0%,rgba(0,0,0,.75) 22%,transparent 39%,transparent 66%,#000 88%)'}}/>{frame>=144&&<div style={{position:'absolute',left:44,top:324,fontSize:22,color:GOLD,fontWeight:800}}>PARES DE BASES</div>}</>:<Waves frame={frame} plan={plan} probe={probe}/>}
 <div style={{position:'absolute',left:44,top:185,fontSize:30,fontWeight:900}}>CORINGA <span style={{color:GOLD}}>EXPLICA</span></div><div style={{position:'absolute',left:44,top:230,width:120,height:4,background:GOLD}}/><div style={{position:'absolute',left:44,top:247,fontSize:27,fontWeight:900,padding:'7px 12px',borderLeft:'4px solid '+GOLD,background:'#14171B'}}>{plan.title}</div>
 <div style={{position:'absolute',left:44,top:946,width:620,fontSize:41,fontWeight:900,lineHeight:1.1,letterSpacing:-.8,textShadow:'0 2px 7px #000'}}>{text.split(' ').map((w,i)=><span key={i} style={{color:w===word?GOLD:'#fff'}}>{w}{' '}</span>)}</div>
 <div style={{position:'absolute',left:44,top:1070,fontSize:15,color:'#c5ced7'}}>{dna?'PDB 1BNA · ESTRUTURA SIMPLIFICADA':'MODELO MATEMÁTICO · UNIDADES ILUSTRATIVAS'}</div></AbsoluteFill>;
};
