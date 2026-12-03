import React,{useEffect,useLayoutEffect,useMemo,useState} from 'react';
import {AbsoluteFill,Composition,registerRoot,staticFile,delayRender,continueRender,cancelRender} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import {Box3,Vector3,Group,Mesh,MeshStandardMaterial,PerspectiveCamera,PMREMGenerator,CanvasTexture} from 'three';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {KTX2Loader} from 'three/examples/jsm/loaders/KTX2Loader.js';
import {MeshoptDecoder} from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';
import {fitCamera,type Bounds,type V3} from './formatos/SpatialDirectorE397B';
type Kind='ship'|'wind';type Look='original'|'clay';
type Props={kind:Kind;look:Look};
const W=720,H=1280;
function StudioEnvironment(){
 const {gl,scene}=useThree();
 useEffect(()=>{const pmrem=new PMREMGenerator(gl);const room=new RoomEnvironment();const target=pmrem.fromScene(room,.06);scene.environment=target.texture;return()=>{scene.environment=null;target.dispose();room.dispose();pmrem.dispose();};},[gl,scene]);
 return null;
}
function Asset({kind,look}:Props){
 const {gl,camera,scene}=useThree();
 const [handle]=useState(()=>delayRender('Loading validated local GLB'));
 const [model,setModel]=useState<Group|null>(null);
 useEffect(()=>{
  let active=true;
  const ktx=new KTX2Loader().setTranscoderPath(staticFile('e397d/basis/') ).detectSupport(gl);
  const loader=new GLTFLoader().setKTX2Loader(ktx).setMeshoptDecoder(MeshoptDecoder);
  loader.loadAsync(staticFile('e397d/'+kind+'.glb')).then(gltf=>{
   if(!active)return;
   const root=gltf.scene;root.updateMatrixWorld(true);
   const original=new Box3().setFromObject(root),size=original.getSize(new Vector3());
   if(!Number.isFinite(size.length())||size.length()<.01)throw Error('E397D invalid bounds');
   // Preserve proportions, normalize by longest dimension for comparable studio framing.
   // No physical measurement claims are drawn from normalized display geometry.
   const factor=(kind==='ship'?30:15)/Math.max(size.x,size.y,size.z);
   const wrapper=new Group();wrapper.add(root);wrapper.scale.setScalar(factor);
   wrapper.updateMatrixWorld(true);
   const b=new Box3().setFromObject(wrapper),c=b.getCenter(new Vector3());
   wrapper.position.set(-c.x,-b.min.y,-c.z);
   root.traverse(o=>{if(o instanceof Mesh){o.castShadow=false;o.receiveShadow=false;if(look==='clay')o.material=new MeshStandardMaterial({color:kind==='ship'?'#B9C9D0':'#D8D9D2',roughness:.47,metalness:.12});}});
   wrapper.updateMatrixWorld(true);setModel(wrapper);
  }).catch(e=>cancelRender(e instanceof Error?e:new Error(String(e))));
  return()=>{active=false;ktx.dispose();};
 },[kind,look,gl]);
 useLayoutEffect(()=>{
  if(!model)return;
  const b=new Box3().setFromObject(model);
  const bounds:Bounds={min:b.min.toArray() as V3,max:b.max.toArray() as V3};
  const s=fitCamera(bounds,kind==='ship'?.42:.36,kind==='ship'?.64:.14,.83);
  camera.position.set(...s.position);camera.lookAt(...s.target);camera.updateMatrixWorld();(camera as PerspectiveCamera).updateProjectionMatrix();
  scene.updateMatrixWorld(true);
  // ThreeCanvas is frame-driven: the async GLB load may finish after its initial seek.
  // Explicitly render the committed scene before releasing Remotion's delay handle.
  const id=requestAnimationFrame(()=>{scene.updateMatrixWorld(true);gl.render(scene,camera);continueRender(handle);});
  return()=>cancelAnimationFrame(id);
 },[model,camera,handle,kind,gl,scene]);
 return model?<primitive object={model}/>:null;
}
function Ground(){
 const tex=useMemo(()=>{const c=document.createElement('canvas');c.width=c.height=256;const ctx=c.getContext('2d')!;const g=ctx.createRadialGradient(128,128,0,128,128,128);g.addColorStop(0,'rgba(0,0,0,.42)');g.addColorStop(.4,'rgba(0,0,0,.20)');g.addColorStop(1,'rgba(0,0,0,0)');ctx.fillStyle=g;ctx.fillRect(0,0,256,256);return new CanvasTexture(c);},[]);
 return <mesh position={[0,-.025,0]} rotation={[-Math.PI/2,0,0]}><planeGeometry args={[34,34]}/><meshBasicMaterial map={tex} transparent depthWrite={false}/></mesh>;
}
const Preview:React.FC<Props>=({kind,look})=><AbsoluteFill style={{background:'#202C37',color:'#F7F5EF',fontFamily:'Arial,sans-serif'}}>
 <ThreeCanvas width={W} height={H} camera={{position:[20,20,35],fov:36,near:.05,far:1000}}>
  <color attach="background" args={['#263440']}/>
  <StudioEnvironment/>
  <hemisphereLight args={['#F4F7FF','#46505C',.8]}/>
  <directionalLight position={[-14,22,13]} color="#FFF1DC" intensity={2.2}/>
  <directionalLight position={[12,10,-15]} color="#BFDFFF" intensity={1.6}/>
  <Ground/><Asset kind={kind} look={look}/>
 </ThreeCanvas>
 <div style={{position:'absolute',left:48,top:75,fontSize:20,letterSpacing:2,color:'#E9BA72'}}>CORINGA EXPLICA · LABORATÓRIO 3D</div>
 <div style={{position:'absolute',left:48,top:112,fontSize:42,fontWeight:700,maxWidth:620}}>{kind==='ship'?'Navio porta-contêineres':'Turbina eólica'}</div>
 <div style={{position:'absolute',left:48,bottom:105,fontSize:23,color:'#D5DCE2'}}>{look==='clay'?'Estudo de material · monocromático':'Materiais originais · luz de estúdio'}</div>
 <div style={{position:'absolute',left:48,bottom:68,fontSize:16,color:'#B3BEC7'}}>Modelo genérico · Tevy · CC0 declarado · prova privada</div>
 </AbsoluteFill>;
registerRoot(()=> <>{(['ship','wind'] as Kind[]).flatMap(kind=>(['original','clay'] as Look[]).map(look=><Composition key={kind+look} id={kind+'-'+look} component={Preview} durationInFrames={1} fps={30} width={W} height={H} defaultProps={{kind,look}}/>))}</>);
