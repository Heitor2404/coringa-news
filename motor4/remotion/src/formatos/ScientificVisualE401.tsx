
import React,{useEffect,useLayoutEffect,useMemo,useRef,useState} from 'react';
import {AbsoluteFill,Img,staticFile,useCurrentFrame,delayRender,continueRender,cancelRender} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import {Box3,Group,Object3D,Mesh,Vector3,PerspectiveCamera} from 'three';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {exactPart} from './SpatialGrammarE397F';
import {visibleAnchor,paintAnnotation,type Annotation} from './SpatialAnnotationsE40052';
const W=720,H=1280,GOLD='#FFD21F';
type Shot={start:number;end:number;parts:string[];focus:string;label:string;caption:string;keyword:string};
type Key={frame:number;x:number;y:number;scale:number;rotation:number};
type Actor={id:string;asset:string;width:number;height:number;keys:Key[]};
type Cap={start:number;end:number;text:string;keyword:string};
export type Plan={kind:'anatomy'|'organic';title:string;duration:number;asset?:string;shots?:Shot[];actors?:Actor[];captions?:Cap[];source:string};
const smooth=(x:number)=>{const p=Math.max(0,Math.min(1,x));return p*p*(3-2*p);};
export function pose(a:Actor,frame:number){const i=a.keys.findIndex(k=>k.frame>=frame);if(i<=0)return i===0?a.keys[0]:a.keys.at(-1)!;const l=a.keys[i-1],r=a.keys[i],p=smooth((frame-l.frame)/(r.frame-l.frame));return {frame,x:l.x+(r.x-l.x)*p,y:l.y+(r.y-l.y)*p,scale:l.scale+(r.scale-l.scale)*p,rotation:l.rotation+(r.rotation-l.rotation)*p};}
function Anatomy({plan,frame,overlay,probe}:{plan:Plan;frame:number;overlay:React.RefObject<SVGGElement|null>;probe:boolean}){
 const {camera,gl,scene}=useThree(),[handle]=useState(()=>delayRender('scientific GLB')),[asset,setAsset]=useState<Group|null>(null),released=useRef(false);
 useEffect(()=>{let live=true;new GLTFLoader().loadAsync(staticFile('science-e401/'+plan.asset+'.glb')).then(g=>{if(live){g.scene.updateMatrixWorld(true);setAsset(g.scene);}}).catch(cancelRender);return()=>{live=false;};},[plan.asset,handle]);
 const shot=plan.shots!.find(s=>s.start<=frame&&frame<s.end)!;
 // Preserve the original GLB transforms. Subsets are explicitly isolated, never described as intact anatomy.
 const view=useMemo(()=>{if(!asset)return null;const g=new Group();asset.updateMatrixWorld(true);const targets=shot.parts.map(n=>exactPart(asset,n));
 asset.traverse(o=>{if(!(o instanceof Mesh))return;let selected=!targets.length;for(let n:Object3D|null=o;n;n=n.parent)if(targets.includes(n))selected=true;if(!selected)return;
 const m=o.clone();m.matrix.copy(o.matrixWorld);m.matrixAutoUpdate=false;m.name=o.name;
 // Keep source colors; soften material specular response only for legibility.
 m.material=Array.isArray(o.material)?o.material.map(x=>x.clone()):o.material.clone();g.add(m);});g.updateMatrixWorld(true);if(!g.children.length)throw Error('ANATOMY_EMPTY');return g;
 },[asset,shot]);
 useLayoutEffect(()=>{if(!view||!overlay.current)return;const box=new Box3().setFromObject(view),center=box.getCenter(new Vector3()),size=box.getSize(new Vector3()),radius=size.length()/2;
 if(!(radius>0))throw Error('ANATOMY_BOUNDS');
 const cam=camera as PerspectiveCamera;cam.fov=35;cam.aspect=W/H;cam.near=radius*.015;cam.far=radius*30;cam.updateProjectionMatrix();
 const dist=radius/Math.sin(Math.atan(Math.tan(35*Math.PI/360)*W/H*.88));
 const yawOptions=shot.focus?[.65,-.65,1.6,-1.6,3.14,0]:[.5+(frame-shot.start)/Math.max(1,shot.end-shot.start)*.34];
 let selected=false;let ann:Annotation|undefined;let chosen=0;
 for(const yaw of yawOptions){
  cam.position.copy(center).add(new Vector3(Math.sin(yaw),.10,Math.cos(yaw)).normalize().multiplyScalar(dist));cam.lookAt(center);cam.updateMatrixWorld(true);
  if(!shot.focus){selected=true;chosen=yaw;break;}
  const part=exactPart(view,shot.focus);const hit=visibleAnchor(view,part,part,cam);
  if(hit){ann={id:'anatomy-focus',kind:'callout',part:shot.focus,anchor:shot.focus,shot:plan.shots!.indexOf(shot),start_frame:shot.start,end_frame:shot.end,fact_id:'anatomy',label:shot.label,lane:'left',evidence:plan.source,surfaceLock:hit.surfaceLock};selected=true;chosen=yaw;break;}
 }
 paintAnnotation(overlay.current,view,cam,ann?[ann]:[],frame);
 // Log every frame, including a failed target; the Python gate does not treat absence as success.
 if(probe)console.log('E401_FRAME '+JSON.stringify({frame,kind:plan.kind,parts:view.children.map(x=>x.name),focus:shot.focus,selected,yaw:chosen,isolated:!!shot.parts.length}));
 scene.updateMatrixWorld(true);gl.render(scene,camera);
 if(!released.current){released.current=true;requestAnimationFrame(()=>{gl.render(scene,camera);continueRender(handle);});}
 },[view,frame,camera,gl,scene,overlay,handle,shot,plan,probe]);
 return view?<primitive object={view}/>:null;
}
function Organic({plan,frame,probe}:{plan:Plan;frame:number;probe:boolean}){
 const actors=plan.actors!.map(a=>({a,p:pose(a,frame)}));const cell=actors.find(x=>x.a.id==='cell')!,target=actors.find(x=>x.a.id==='target')!;
 const signals=frame>=65;
 useLayoutEffect(()=>{if(probe)console.log('E401_FRAME '+JSON.stringify({frame,kind:plan.kind,actors:actors.map(x=>({id:x.a.id,...x.p})),signals,distance:Math.hypot(cell.p.x-target.p.x,cell.p.y-target.p.y)}));},[frame,plan,probe]);
 // Editorial macro environment. No implied measured tissue geometry or concentration values.
 return <div style={{position:'absolute',left:0,top:305,width:W,height:605,overflow:'hidden',background:'radial-gradient(ellipse at 70% 28%,#233b4b 0%,#12232f 48%,#080e17 100%)'}}>
 <svg width={W} height="605" style={{position:'absolute',inset:0}}><defs><radialGradient id="blurcell"><stop stopColor="#58909c" stopOpacity=".15"/><stop offset="1" stopColor="#315360" stopOpacity=".02"/></radialGradient></defs>
 {Array.from({length:24},(_,i)=><ellipse key={i} cx={(i*113+33)%W+5*Math.sin(frame*.009+i)} cy={(i*79+19)%605} rx={22+i%5*13} ry={15+i%4*9} fill="url(#blurcell)" stroke="#52707c" strokeOpacity=".15"/>)}
 {signals&&Array.from({length:42},(_,i)=>{const a=i*2.39996,r=18+(i*17)%210,x=target.p.x+Math.cos(a)*r,y=target.p.y-305+Math.sin(a)*r;return <circle key={i} cx={x+3*Math.sin(frame*.04+i)} cy={y+3*Math.cos(frame*.04+i)} r={2.2+i%3*.8} fill="#FFD178" opacity={.68-r/350}/>;})}
 </svg>
 {actors.map(({a,p})=><Img key={a.id} src={staticFile('science-e401/'+a.asset+'.svg')} style={{position:'absolute',width:a.width,height:a.height,left:p.x-a.width/2,top:p.y-305-a.height/2,transform:'scale('+p.scale+') rotate('+p.rotation+'deg)',filter:'drop-shadow(0 9px 12px rgba(0,0,0,.45))'}}/>)}
 <svg width={W} height="605" style={{position:'absolute',inset:0}}>{frame<65&&<g fill="#fff" fontSize="24" fontWeight="800"><text x="54" y="500">NEUTRÓFILO</text><path d={'M170 480 L'+cell.p.x+' '+(cell.p.y-305+55)} stroke={GOLD} strokeWidth="3" fill="none"/><text x="480" y="95">BACTÉRIA</text><path d={'M540 105 L'+target.p.x+' '+(target.p.y-305-32)} stroke={GOLD} strokeWidth="3" fill="none"/></g>}{signals&&frame<160&&<text x="490" y="85" fill="#FFD178" fontSize="24" fontWeight="800" textAnchor="middle">SINAIS QUÍMICOS</text>}</svg>
 </div>;
}
export const ScientificVisual:React.FC<{plan:Plan;probe?:boolean}>=({plan,probe=false})=>{
 const frame=useCurrentFrame(),overlay=useRef<SVGGElement>(null);
 const shot=plan.shots?.find(s=>s.start<=frame&&frame<s.end),cap=plan.captions?.find(c=>c.start<=frame&&frame<c.end),text=shot?.caption??cap?.text??'',keyword=shot?.keyword??cap?.keyword;
 return <AbsoluteFill style={{background:'#000',fontFamily:'Arial,sans-serif',color:'#fff'}}>
 {plan.kind==='anatomy'?<><ThreeCanvas width={W} height={H} gl={{antialias:true}} camera={{fov:35,position:[0,0,5]}}><color attach="background" args={['#101a22']}/><hemisphereLight args={['#e9f1ff','#c1a7a2',2.1]}/><directionalLight position={[3,5,5]} intensity={2.2}/><directionalLight position={[-4,2,-3]} intensity={1.2}/><Anatomy plan={plan} frame={frame} overlay={overlay} probe={probe}/></ThreeCanvas><AbsoluteFill style={{pointerEvents:'none',background:'linear-gradient(180deg,#000 0%,rgba(0,0,0,.7) 20%,transparent 38%,transparent 64%,#000 88%)'}}/><svg width={W} height={H} style={{position:'absolute',inset:0}}><g ref={overlay}/></svg></>:<Organic plan={plan} frame={frame} probe={probe}/>}
 <div style={{position:'absolute',left:44,top:185,fontSize:30,fontWeight:900,letterSpacing:1}}>CORINGA <span style={{color:GOLD}}>EXPLICA</span></div><div style={{position:'absolute',left:44,top:230,width:120,height:4,background:GOLD}}/><div style={{position:'absolute',left:44,top:247,fontSize:27,fontWeight:900,padding:'7px 12px',borderLeft:'4px solid '+GOLD,background:'#14171B'}}>{plan.title}</div>
 {shot?.parts.length?<div style={{position:'absolute',left:44,top:300,fontSize:15,fontWeight:700,color:'#d1d9de'}}>ESTRUTURAS ISOLADAS</div>:null}
 <div style={{position:'absolute',left:44,top:946,width:620,fontSize:41,fontWeight:900,lineHeight:1.1,letterSpacing:-.8,textShadow:'0 2px 7px #000'}}>{text.split(' ').map((w,i)=><span key={i} style={{color:w.replace(/[.,]/g,'')===keyword?GOLD:'#fff'}}>{w}{' '}</span>)}</div>
 <div style={{position:'absolute',left:44,top:1070,fontSize:15,color:'#c5ced7'}}>{plan.kind==='anatomy'?'MODELO ANATÔMICO · HRA':'ILUSTRAÇÃO · MOVIMENTO ESQUEMÁTICO'}</div>
 </AbsoluteFill>;
};
