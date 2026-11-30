import React,{useEffect,useLayoutEffect,useMemo,useRef,useState} from 'react';
import {AbsoluteFill,Composition,registerRoot,staticFile,delayRender,continueRender,cancelRender,useCurrentFrame} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import {Box3,Vector3,Group,Mesh,PerspectiveCamera,PMREMGenerator,CanvasTexture,Object3D,MeshStandardMaterial,Raycaster} from 'three';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {KTX2Loader} from 'three/examples/jsm/loaders/KTX2Loader.js';
import {MeshoptDecoder} from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';
import {W,H,VIEW_H,VIEW_TOP,FPS,SHOT_FRAMES,exactPart,checkedScale,padded,cameraFor,projectPoint,shotAt,bindMotion,animate,type Plan} from './formatos/SpatialGrammarE397F';
import plans from '../../../benchmarks/e397f/plans.json';
type Props={plan:Plan};
const PLAN=plans.plans as Plan[];
// Anatomical shorthand, original geometry, neutral stance. Exact 1.75 m nominal height.
function human(){
 const g=new Group(),mat=new MeshStandardMaterial({color:'#C6AD86',roughness:.88,metalness:0});
 const ell=(p:number[],s:number[])=>{const m=new Mesh(new SphereGeometry(1,24,16),mat);m.position.set(p[0],p[1],p[2]);m.scale.set(s[0],s[1],s[2]);g.add(m);};
 ell([0,1.635,0],[.087,.115,.09]);ell([0,1.49,0],[.045,.065,.045]);ell([0,1.27,0],[.167,.23,.09]);ell([0,1.01,0],[.132,.15,.092]);
 for(const side of [-1,1]){ell([side*.075,.76,0],[.067,.27,.064]);ell([side*.078,.34,0],[.052,.24,.052]);ell([side*.078,.065,.045],[.052,.065,.115]);ell([side*.181,1.24,0],[.049,.17,.05]);ell([side*.205,.97,0],[.037,.135,.037]);ell([side*.205,.82,0],[.036,.065,.032]);}
 return g;
}
import {SphereGeometry} from 'three';

function Studio(){const {gl,scene}=useThree();useLayoutEffect(()=>{const pm=new PMREMGenerator(gl),room=new RoomEnvironment(),rt=pm.fromScene(room,.08);scene.environment=rt.texture;scene.environmentIntensity=.48;return()=>{scene.environment=null;rt.dispose();room.dispose();pm.dispose();};},[gl,scene]);return null;}
type AnchorRef=React.RefObject<SVGCircleElement|null>;
type LineRef=React.RefObject<SVGLineElement|null>;
type Loaded={wrapper:Group;root:Group;person:Group;factor:number;whole:Box3;motions:ReturnType<typeof bindMotion>[]};
function Asset({plan,dot,line}:{plan:Plan;dot:AnchorRef;line:LineRef}){
 const {gl,camera,scene}=useThree(),frame=useCurrentFrame(),[handle]=useState(()=>delayRender('E397F load and validate asset'));
 const [loaded,setLoaded]=useState<Loaded|null>(null),released=useRef(false);
 useEffect(()=>{let active=true;const ktx=new KTX2Loader().setTranscoderPath(staticFile('e397f/basis/')).detectSupport(gl);const loader=new GLTFLoader().setKTX2Loader(ktx).setMeshoptDecoder(MeshoptDecoder);
 Promise.all([loader.loadAsync(staticFile('e397f/'+plan.id+'.glb')),fetch(staticFile('e397f/'+plan.id+'.asset.json')).then(r=>{if(!r.ok)throw Error('E397F-META');return r.json();})]).then(([gltf,meta])=>{
 if(!active)return;const root=gltf.scene;root.updateMatrixWorld(true);
 const factor=checkedScale(new Box3().setFromObject(root).getSize(new Vector3()),meta.provider_metadata);
 const wrapper=new Group();wrapper.add(root);wrapper.scale.setScalar(factor);wrapper.updateMatrixWorld(true);
 const b=new Box3().setFromObject(wrapper),c=b.getCenter(new Vector3());wrapper.position.set(-c.x,-b.min.y,-c.z);wrapper.updateMatrixWorld(true);
 const motions=(plan.motion??[]).map(m=>bindMotion(root,m));const whole=new Box3();
 for(let i=0;i<72;i++){animate(motions,i*.20);wrapper.updateMatrixWorld(true);whole.union(new Box3().setFromObject(wrapper));}animate(motions,0);wrapper.updateMatrixWorld(true);
 for(const s of plan.shots)if(s.part)exactPart(root,s.part);
 const person=human();person.scale.setScalar(factor);person.visible=false;
 setLoaded({wrapper,root,person,factor,whole,motions});
 }).catch(e=>cancelRender(e instanceof Error?e:new Error(String(e))));return()=>{active=false;ktx.dispose();};},[plan,gl]);
 useLayoutEffect(()=>{if(!loaded)return;const {wrapper,root,person,factor,whole,motions}=loaded;
 const {shot,local}=shotAt(plan,frame);animate(motions,frame/FPS);wrapper.updateMatrixWorld(true);
 person.visible=shot.mode==='scale';let box=whole.clone(),anchor:Vector3|null=null;
 if(shot.part){const part=exactPart(root,shot.part),partBox=new Box3().setFromObject(part);if(partBox.isEmpty())throw Error('E397F-PART-EMPTY');anchor=partBox.getCenter(new Vector3());
 if(shot.mode==='detail'){box=padded(partBox,shot.padding??1.5);}
 else if(shot.mode==='scale'){const p=partBox.getCenter(new Vector3());person.position.set(partBox.max.x+.55*factor,0,p.z);person.updateMatrixWorld(true);const pb=new Box3().setFromObject(person);anchor=pb.getCenter(new Vector3());box=pb.clone();box.expandByPoint(new Vector3(partBox.max.x,Math.min(partBox.max.y,2.4*factor),p.z));box=padded(box,1.5);}
 }
 const {cam,target}=cameraFor(box,shot.yaw+(local-.5)*.12,shot.elev);camera.position.copy(cam.position);camera.lookAt(target);camera.updateMatrixWorld(true);(camera as PerspectiveCamera).updateProjectionMatrix();
 const p=anchor?projectPoint(anchor,camera as PerspectiveCamera):null;
 // Do not place a marker on an occluded 3D point; a center anchor inside
 // its own component is allowed only if the first hit belongs to it.
 let visible=!!p?.visible;
 if(visible&&anchor&&shot.mode==='detail'&&shot.part){const node=exactPart(root,shot.part),dir=anchor.clone().sub(camera.position).normalize(),ray=new Raycaster(camera.position,dir);const hits=ray.intersectObject(root,true);if(hits.length){let o:Object3D|null=hits[0].object;let own=false;while(o){if(o===node){own=true;break;}o=o.parent;}visible=own;}}
 if(dot.current&&line.current){dot.current.style.opacity=line.current.style.opacity=visible?'1':'0';if(p&&visible){dot.current.setAttribute('cx',String(p.x));dot.current.setAttribute('cy',String(p.y));line.current.setAttribute('x1',String(p.x));line.current.setAttribute('y1',String(p.y));}}
 scene.updateMatrixWorld(true);gl.render(scene,camera);if(!released.current){released.current=true;requestAnimationFrame(()=>{scene.updateMatrixWorld(true);gl.render(scene,camera);continueRender(handle);});}
 },[loaded,plan,frame,camera,gl,scene,handle,dot,line]);
 return loaded?<><primitive object={loaded.wrapper}/><primitive object={loaded.person}/></>:null;
}
function Ground(){return <mesh rotation={[-Math.PI/2,0,0]} position={[0,-.018,0]}><planeGeometry args={[300,300]}/><meshStandardMaterial color="#293843" roughness={1}/></mesh>;}
const Preview:React.FC<Props>=({plan})=>{const frame=useCurrentFrame(),{shot}=shotAt(plan,frame),dot=useRef<SVGCircleElement>(null),line=useRef<SVGLineElement>(null);
 return <AbsoluteFill style={{background:'#202D37',color:'#F7F5EF',fontFamily:'Arial,sans-serif'}}>
 <div style={{position:'absolute',top:VIEW_TOP,left:0,width:W,height:VIEW_H,overflow:'hidden'}}>
 <ThreeCanvas width={W} height={VIEW_H} camera={{position:[20,20,35],fov:36,near:.005,far:1000}}>
 <color attach="background" args={['#293843']}/><fog attach="fog" args={['#293843',26,100]}/><Studio/>
 <hemisphereLight args={['#E4EDF6','#28333A',.40]}/><directionalLight position={[-12,16,10]} color="#FFF0D7" intensity={1.6}/><directionalLight position={[12,7,-9]} color="#B6D9F0" intensity={1.0}/>
 <Ground/><Asset plan={plan} dot={dot} line={line}/>
 </ThreeCanvas></div>
 <div style={{position:'absolute',left:44,top:54,fontSize:21,letterSpacing:1.8,color:'#E9BA72'}}>CORINGA EXPLICA · LABORATÓRIO 3D</div>
 <div style={{position:'absolute',left:44,top:93,fontSize:41,fontWeight:750}}>{plan.title}</div>
 <svg width={W} height={H} style={{position:'absolute',inset:0,pointerEvents:'none'}}><line ref={line} x1={0} y1={0} x2={48} y2={1092} stroke="#E9BA72" strokeWidth={2} opacity={0}/><circle ref={dot} cx={0} cy={0} r={6} fill="#E9BA72" stroke="#263440" strokeWidth={2} opacity={0}/></svg>
 <div style={{position:'absolute',left:44,top:1100,fontSize:27,fontWeight:700,maxWidth:630}}>{shot.caption}</div>
 <div style={{position:'absolute',left:44,top:1193,fontSize:17,color:'#C7D3DC'}}>Modelo ilustrativo · Tevy · prova privada</div>
 </AbsoluteFill>;};
registerRoot(()=> <>{PLAN.map(plan=><Composition key={plan.id} id={'SpatialE397F-'+plan.id} component={Preview} durationInFrames={plan.shots.length*SHOT_FRAMES} fps={FPS} width={W} height={H} defaultProps={{plan}}/>)}</>);
