import React,{useEffect,useLayoutEffect,useMemo,useState,useRef} from 'react';
import {AbsoluteFill,Composition,registerRoot,staticFile,delayRender,continueRender,cancelRender,useCurrentFrame} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import {Box3,Vector3,Group,Mesh,PerspectiveCamera,PMREMGenerator,CanvasTexture,Quaternion,Object3D} from 'three';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {KTX2Loader} from 'three/examples/jsm/loaders/KTX2Loader.js';
import {MeshoptDecoder} from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';
import {cruise} from './formatos/GlobalMapMotionE396D';
import {corners,type Bounds,type V3} from './formatos/SpatialDirectorE397B';
type Kind='ship'|'wind';
type Props={kind:Kind};
const W=720,H=1280,FPS=30,N=360;
const mix=(a:number,b:number,t:number)=>a+(b-a)*t;
function fit(box:Box3,yaw:number,elev:number){
 const target=box.getCenter(new Vector3()),dir=new Vector3(Math.sin(yaw)*Math.cos(elev),Math.sin(elev),Math.cos(yaw)*Math.cos(elev));
 const bounds:Bounds={min:box.min.toArray() as V3,max:box.max.toArray() as V3};
 const cam=new PerspectiveCamera(36,W/H,.05,1000);
 let lo=.1,hi=300;
 const ok=(d:number)=>{cam.position.copy(target).addScaledVector(dir,d);cam.lookAt(target);cam.updateMatrixWorld(true);cam.updateProjectionMatrix();return corners(bounds).every(p=>{const v=new Vector3(...p).project(cam);return Math.abs(v.x)<.90&&Math.abs(v.y)<.70&&v.z>=-1&&v.z<=1;});};
 if(!ok(hi))throw Error('E397E-FIT');
 for(let i=0;i<32;i++){const d=(lo+hi)/2;if(ok(d))hi=d;else lo=d;}
 return {target,distance:hi+.03,dir};
}
function Studio(){
 const {gl,scene}=useThree();
 useLayoutEffect(()=>{const pmrem=new PMREMGenerator(gl);const room=new RoomEnvironment();const target=pmrem.fromScene(room,.08);scene.environment=target.texture;scene.environmentIntensity=.62;return()=>{scene.environment=null;target.dispose();room.dispose();pmrem.dispose();};},[gl,scene]);
 return null;
}
type Loaded={wrapper:Group;whole:Box3;detail:Box3;rotor:Object3D|null;initial:Quaternion;axis:Vector3};
function Asset({kind}:Props){
 const {gl,camera,scene}=useThree(),frame=useCurrentFrame(),t=frame/FPS;
 const [handle]=useState(()=>delayRender('E397E validated GLB'));
 const [loaded,setLoaded]=useState<Loaded|null>(null);
 const released=useRef(false);
 useEffect(()=>{
  let active=true;
  const ktx=new KTX2Loader().setTranscoderPath(staticFile('e397d/basis/')).detectSupport(gl);
  const loader=new GLTFLoader().setKTX2Loader(ktx).setMeshoptDecoder(MeshoptDecoder);
  loader.loadAsync(staticFile('e397d/'+kind+'.glb')).then(gltf=>{
   if(!active)return;
   const root=gltf.scene;root.updateMatrixWorld(true);
   const size=new Box3().setFromObject(root).getSize(new Vector3());
   if(!Number.isFinite(size.length())||size.length()<.01)throw Error('E397E invalid bounds');
   const wrapper=new Group();wrapper.add(root);wrapper.scale.setScalar((kind==='ship'?30:15)/Math.max(size.x,size.y,size.z));wrapper.updateMatrixWorld(true);
   const b=new Box3().setFromObject(wrapper),c=b.getCenter(new Vector3());wrapper.position.set(-c.x,-b.min.y,-c.z);wrapper.updateMatrixWorld(true);
   const rotor=kind==='wind'?root.getObjectByName('rotor')??null:null;
   if(kind==='wind'&&(!rotor||!rotor.parent||!['blade_1','blade_2','blade_3'].every(n=>rotor.getObjectByName(n))))throw Error('E397E-ROTOR-HIERARCHY');
   // Model supplier declares +Z forward; axis transformed to rotor parent coordinates.
   const axis=new Vector3(0,0,1).applyQuaternion(root.getWorldQuaternion(new Quaternion())).applyQuaternion(rotor?.parent?.getWorldQuaternion(new Quaternion()).invert()??new Quaternion()).normalize();
   const initial=rotor?.quaternion.clone()??new Quaternion();
   const whole=new Box3();
   for(let i=0;i<36;i++){if(rotor)rotor.quaternion.copy(new Quaternion().setFromAxisAngle(axis,i*Math.PI/18).multiply(initial));wrapper.updateMatrixWorld(true);whole.union(new Box3().setFromObject(wrapper));}
   if(rotor)rotor.quaternion.copy(initial);wrapper.updateMatrixWorld(true);
   const focus=root.getObjectByName(kind==='ship'?'containers':'rotor');
   if(!focus)throw Error('E397E-DETAIL');
   const p=kind==='ship'?new Box3().setFromObject(focus).getCenter(new Vector3()):focus.getWorldPosition(new Vector3());
   const d=kind==='ship'?new Vector3(5,3.6,6.6):new Vector3(4.4,3.6,3.5);
   const detail=new Box3(p.clone().sub(d),p.clone().add(d));
   root.traverse(o=>{if(o instanceof Mesh){o.castShadow=false;o.receiveShadow=false;}});
   setLoaded({wrapper,whole,detail,rotor,initial,axis});
  }).catch(e=>cancelRender(e instanceof Error?e:new Error(String(e))));
  return()=>{active=false;ktx.dispose();};
 },[kind,gl]);
 useLayoutEffect(()=>{
  if(!loaded)return;
  const {wrapper,whole,detail,rotor,initial,axis}=loaded;
  if(rotor)rotor.quaternion.copy(new Quaternion().setFromAxisAngle(axis,.44*t).multiply(initial));
  wrapper.updateMatrixWorld(true);
  const weight=cruise((t-1.1)/2.6)*(1-cruise((t-5.0)/3.0));
  const orbit=cruise(t/11.9);
  const yaw=kind==='ship'?mix(.43,.68,orbit):mix(.29,-.23,orbit),elev=kind==='ship'?mix(.77,.61,orbit):mix(.12,.18,orbit);
  const a=fit(whole,yaw,elev),b=fit(detail,yaw,elev);
  const target=a.target.clone().lerp(b.target,weight),distance=mix(a.distance,Math.min(a.distance*.83,b.distance),weight);
  camera.position.copy(target).addScaledVector(a.dir,distance);camera.lookAt(target);camera.updateMatrixWorld(true);(camera as PerspectiveCamera).updateProjectionMatrix();
  scene.updateMatrixWorld(true);gl.render(scene,camera);
  if(!released.current){released.current=true;requestAnimationFrame(()=>{scene.updateMatrixWorld(true);gl.render(scene,camera);continueRender(handle);});}
 },[loaded,camera,handle,kind,gl,scene,t]);
 return loaded?<primitive object={loaded.wrapper}/>:null;
}
function Ground({kind}:Props){
 const tex=useMemo(()=>{const c=document.createElement('canvas');c.width=c.height=256;const ctx=c.getContext('2d')!;const g=ctx.createRadialGradient(128,128,0,128,128,128);g.addColorStop(0,'rgba(0,0,0,.48)');g.addColorStop(.4,'rgba(0,0,0,.24)');g.addColorStop(1,'rgba(0,0,0,0)');ctx.fillStyle=g;ctx.fillRect(0,0,256,256);return new CanvasTexture(c);},[]);
 return <><mesh rotation={[-Math.PI/2,0,0]} position={[0,-.06,0]}><planeGeometry args={[400,400]}/><meshStandardMaterial color="#394651" roughness={.98}/></mesh><mesh position={[0,-.035,0]} rotation={[-Math.PI/2,0,0]}><planeGeometry args={kind==='ship'?[12,32]:[7,7]}/><meshBasicMaterial map={tex} transparent depthWrite={false}/></mesh></>;
}
const Preview:React.FC<Props>=({kind})=>{
 const t=useCurrentFrame()/FPS,detail=cruise((t-2.5)/.45)*(1-cruise((t-5.1)/.45)),end=cruise((t-8.5)/.5);
 return <AbsoluteFill style={{background:'#263440',color:'#F7F5EF',fontFamily:'Arial,sans-serif'}}>
 <ThreeCanvas width={W} height={H} camera={{position:[20,20,35],fov:36,near:.05,far:1000}}>
  <color attach="background" args={['#263440']}/><fog attach="fog" args={['#263440',48,150]}/><Studio/>
  <hemisphereLight args={['#F4F7FF','#46505C',.46]}/>
  <directionalLight position={[-14,22,13]} color="#FFF1DC" intensity={1.45}/>
  <directionalLight position={[12,10,-15]} color="#BFDFFF" intensity={.75}/>
  <Ground kind={kind}/><Asset kind={kind}/>
 </ThreeCanvas>
 <div style={{position:'absolute',left:48,top:68,fontSize:20,letterSpacing:2,color:'#E9BA72'}}>CORINGA EXPLICA · LABORATÓRIO 3D</div>
 <div style={{position:'absolute',left:48,top:103,fontSize:40,fontWeight:700,maxWidth:620}}>{kind==='ship'?'Navio porta-contêineres':'Turbina eólica'}</div>
 <div style={{position:'absolute',left:48,bottom:115,fontSize:26,fontWeight:700,opacity:detail,textShadow:'0 2px 8px #18252D'}}>{kind==='ship'?'Contêineres empilhados':'Rotor e pás em movimento'}</div>
 <div style={{position:'absolute',left:48,bottom:115,fontSize:26,fontWeight:700,opacity:end,textShadow:'0 2px 8px #18252D'}}>{kind==='ship'?'Visão geral da embarcação':'Visão geral da estrutura'}</div>
 <div style={{position:'absolute',left:48,bottom:68,fontSize:16,color:'#D4DDE4'}}>Modelo genérico · Tevy · demonstração ilustrativa</div>
 </AbsoluteFill>;
};
registerRoot(()=> <>{(['ship','wind'] as Kind[]).map(kind=><Composition key={kind} id={'SpatialE397E-'+kind} component={Preview} durationInFrames={N} fps={FPS} width={W} height={H} defaultProps={{kind}}/>)}</>);
