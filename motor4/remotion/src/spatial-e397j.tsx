import React,{useEffect,useLayoutEffect,useRef,useState,useMemo} from 'react';
import {AbsoluteFill,Composition,registerRoot,staticFile,delayRender,continueRender,cancelRender} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import {Box3,Vector3,Group,Mesh,PerspectiveCamera,PMREMGenerator,ShaderMaterial,ShadowMaterial,Raycaster,Object3D} from 'three';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {KTX2Loader} from 'three/examples/jsm/loaders/KTX2Loader.js';
import {MeshoptDecoder} from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';
import {checkedScale,points} from './formatos/SpatialGrammarE397F';
const W=720,H=1280,GOLD='#FFD21F';
type Mode='hero'|'detail'|'deck';
type Props={mode:Mode};
const frames:Record<Mode,{words:string[];highlight:number}>={hero:{words:['Como cabe','tanta carga?'],highlight:1},detail:{words:['Contêineres','em camadas.'],highlight:1},deck:{words:['Fileiras ao longo','do convés.'],highlight:0}};
function Studio(){const {gl,scene}=useThree();useLayoutEffect(()=>{const pm=new PMREMGenerator(gl),room=new RoomEnvironment(),rt=pm.fromScene(room,.08);scene.environment=rt.texture;scene.environmentIntensity=.45;return()=>{scene.environment=null;rt.dispose();room.dispose();pm.dispose();};},[gl,scene]);return null;}
// Original illustrative sea material. No assertion of measured ocean conditions.
function Water(){
 const mat=useMemo(()=>new ShaderMaterial({vertexShader:`
 varying vec3 wp;
 void main(){vec4 w=modelMatrix*vec4(position,1.);wp=w.xyz;gl_Position=projectionMatrix*viewMatrix*w;}`,
 fragmentShader:`
 varying vec3 wp;
 float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
 float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);}
 float waves(vec2 p){return .11*sin(dot(p,vec2(4.7,2.8))+noise(p*.7)*3.)+.045*sin(dot(p,vec2(-13.1,9.3))+noise(p*1.2)*4.)+.016*sin(dot(p,vec2(31.,-17.))+noise(p*3.)*4.);}
 void main(){
 vec2 p=wp.xz;float h=waves(p);float e=.025;
 vec3 n=normalize(vec3(-(waves(p+vec2(e,0))-h)*.48/e,1.,-(waves(p+vec2(0,e))-h)*.48/e));
 vec3 v=normalize(cameraPosition-wp);vec3 l=normalize(vec3(-.6,.8,.35));
 float fres=pow(1.-max(0.,dot(n,v)),3.);
 float glint=pow(max(0.,dot(n,normalize(v+l))),42.);
 float mottled=noise(p*.21)*.50+noise(p*.68)*.25+noise(p*2.2)*.15+noise(p*8.)*.10;
 vec3 c=mix(vec3(.019,.067,.082),vec3(.032,.125,.15),mottled);
 c+=vec3(.018,.046,.050)*max(dot(n,l),0.)+vec3(.13,.17,.17)*glint;
 c=mix(c,vec3(.08,.16,.20),fres*.48);
 float edge=smoothstep(20.,95.,length(cameraPosition-wp));c=mix(c,vec3(.055,.12,.145),edge);
 gl_FragColor=vec4(c,1.);
 #include <tonemapping_fragment>
 #include <colorspace_fragment>
 }`}),[]);
 return <><mesh rotation={[-Math.PI/2,0,0]} position={[0,0,0]} material={mat}><planeGeometry args={[700,700]}/></mesh><mesh rotation={[-Math.PI/2,0,0]} position={[0,.006,0]} receiveShadow material={new ShadowMaterial({opacity:.29,depthWrite:false})}><planeGeometry args={[100,100]}/></mesh></>;
}
function fit(box:Box3,yaw:number,elev:number,fill:number){
 const target=box.getCenter(new Vector3()),dir=new Vector3(Math.sin(yaw)*Math.cos(elev),Math.sin(elev),Math.cos(yaw)*Math.cos(elev));
 const cam=new PerspectiveCamera(37,W/H,.003,1200);let lo=.02,hi=500;
 function set(d:number){cam.position.copy(target).addScaledVector(dir,d);cam.lookAt(target);cam.updateMatrixWorld(true);cam.updateProjectionMatrix();}
 function ok(d:number){set(d);return points(box).every(p=>{const q=p.project(cam);return Math.abs(q.x)<=fill&&Math.abs(q.y)<=.55&&q.z>=-1&&q.z<=1;});}
 if(!ok(hi))throw Error('ART-FIT');
 for(let i=0;i<40;i++){const d=(lo+hi)/2;if(ok(d))hi=d;else lo=d;}set(hi+.004);return cam;
}
function Ship({mode,marker}:{mode:Mode;marker:React.RefObject<SVGPathElement|null>}){
 const {gl,camera,scene}=useThree();const [handle]=useState(()=>delayRender('art proof validated GLB'));const [model,setModel]=useState<{wrapper:Group;root:Group;part:Object3D;box:Box3}|null>(null);
 useEffect(()=>{let active=true;const ktx=new KTX2Loader().setTranscoderPath(staticFile('e397f/basis/')).detectSupport(gl);const loader=new GLTFLoader().setKTX2Loader(ktx).setMeshoptDecoder(MeshoptDecoder);
 Promise.all([loader.loadAsync(staticFile('e397f/ship.glb')),fetch(staticFile('e397f/ship.asset.json')).then(r=>{if(!r.ok)throw Error('ART-META');return r.json();})]).then(([gltf,meta])=>{
 if(!active)return;const root=gltf.scene;root.updateMatrixWorld(true);const initial=new Box3().setFromObject(root);const f=checkedScale(initial.getSize(new Vector3()),meta.provider_metadata);
 // Supplier description explicitly says waterline at origin. Preserve Y=0.
 if(!String(meta.provider_metadata.description).toLowerCase().includes('waterline at the origin'))throw Error('ART-WATERLINE-UNVERIFIED');
 const wrapper=new Group();wrapper.add(root);wrapper.scale.setScalar(f);wrapper.updateMatrixWorld(true);const bounds=new Box3().setFromObject(wrapper),center=bounds.getCenter(new Vector3());wrapper.position.set(-center.x,0,-center.z);wrapper.updateMatrixWorld(true);
 root.traverse(o=>{if(o instanceof Mesh){o.castShadow=true;o.receiveShadow=true;}});
 const parts:Object3D[]=[];root.traverse(o=>{if(/^container_\d+$/.test(o.name))parts.push(o);});
 if(!parts.length)throw Error('ART-NO-CONTAINERS');
 // Highest exposed container, with deterministic tie-break by name.
 parts.sort((a,b)=>new Box3().setFromObject(b).max.y-new Box3().setFromObject(a).max.y||a.name.localeCompare(b.name));
 const box=new Box3().setFromObject(wrapper);box.min.y=Math.max(0,box.min.y);
 setModel({wrapper,root,part:parts[0],box});
 }).catch(e=>cancelRender(e instanceof Error?e:new Error(String(e))));return()=>{active=false;ktx.dispose();};},[gl]);
 useLayoutEffect(()=>{if(!model)return;const {box,part,root}=model;let focus=box.clone(),yaw=.39,elev=.89,fill=.94;
 if(mode==='detail'){const pb=new Box3().setFromObject(part),c=pb.getCenter(new Vector3()),s=pb.getSize(new Vector3());const h=new Vector3(Math.max(s.x*2.4,.6),Math.max(s.y*1.8,.6),Math.max(s.z*1.8,1.2));focus=new Box3(c.clone().sub(h),c.clone().add(h));yaw=.54;elev=.85;}
 if(mode==='deck'){yaw=.13;elev=1.38;fill=.96;}
 const cam=fit(focus,yaw,elev,fill);camera.position.copy(cam.position);camera.quaternion.copy(cam.quaternion);(camera as PerspectiveCamera).fov=37;(camera as PerspectiveCamera).updateProjectionMatrix();camera.updateMatrixWorld(true);scene.updateMatrixWorld(true);
 if(marker.current&&mode==='detail'){
 const b=new Box3().setFromObject(part),p=b.getCenter(new Vector3());p.y=b.max.y+.012;
 const q=p.clone().project(camera);const hits=new Raycaster(camera.position,p.clone().sub(camera.position).normalize()).intersectObject(root,true);
 let visible=false;if(hits.length){let obj:Object3D|null=hits[0].object;while(obj){if(obj===part){visible=true;break;}obj=obj.parent;}}
 const x=(q.x+1)*W/2,y=(1-q.y)*H/2;
 if(visible&&x>60&&x<660&&y>310&&y<830){marker.current.setAttribute('d',`M ${x-24} ${y-12} v -12 h 12 M ${x+24} ${y-12} v -12 h -12 M ${x-24} ${y+12} v 12 h 12 M ${x+24} ${y+12} v 12 h -12`);marker.current.style.opacity='1';}
 }
 const id=requestAnimationFrame(()=>{scene.updateMatrixWorld(true);gl.render(scene,camera);continueRender(handle);});return()=>cancelAnimationFrame(id);
 },[model,mode,camera,gl,scene,handle,marker]);
 return model?<primitive object={model.wrapper}/>:null;
}
const Preview:React.FC<Props>=({mode})=>{const marker=useRef<SVGPathElement>(null),f=frames[mode];
 return <AbsoluteFill style={{background:'#000',color:'#fff',fontFamily:'Arial,sans-serif'}}>
 <ThreeCanvas width={W} height={H} shadows camera={{position:[12,18,23],fov:37,near:.003,far:1200}}>
 <color attach="background" args={['#163743']}/><Studio/>
 <hemisphereLight args={['#DCEAF7','#214550',.50]}/>
 <directionalLight position={[-14,22,9]} color="#FFF0D8" intensity={2.2} castShadow shadow-mapSize-width={2048} shadow-mapSize-height={2048} shadow-camera-left={-18} shadow-camera-right={18} shadow-camera-top={18} shadow-camera-bottom={-18} shadow-camera-far={80} shadow-bias={-.0003} shadow-normalBias={.02}/>
 <directionalLight position={[10,9,-15]} color="#C4E6F4" intensity={.65}/>
 <Water/><Ship mode={mode} marker={marker}/>
 </ThreeCanvas>
 <AbsoluteFill style={{pointerEvents:'none',background:'linear-gradient(180deg,rgba(0,0,0,.53),rgba(0,0,0,.14) 23%,transparent 38%,transparent 62%,rgba(0,0,0,.56) 84%,rgba(0,0,0,.85))'}}/>
 <div style={{position:'absolute',left:44,top:200,fontSize:19,fontWeight:800,letterSpacing:1.4,textShadow:'0 1px 4px #000'}}>CORINGA EXPLICA</div>
 <div style={{position:'absolute',left:44,top:230,width:93,height:4,background:GOLD}}/>
 <div style={{position:'absolute',left:44,top:247,fontSize:25,fontWeight:900,lineHeight:1.1,padding:'7px 12px',borderLeft:'4px solid '+GOLD,background:'rgba(6,12,22,.84)'}}>NAVIO PORTA-CONTÊINERES</div>
 <svg width={W} height={H} style={{position:'absolute',inset:0}}><path ref={marker} d="" stroke={GOLD} strokeWidth={3} fill="none" opacity={0}/></svg>
 <div style={{position:'absolute',left:44,top:897,width:570,fontSize:41,fontWeight:900,lineHeight:1.08,letterSpacing:-1,textShadow:'0 2px 9px #000'}}>{f.words.map((w,i)=><div key={i} style={{color:i===f.highlight?GOLD:'#fff'}}>{w}</div>)}</div>
 <div style={{position:'absolute',left:44,top:1020,fontSize:14,letterSpacing:.6,color:'#D1D9DE'}}>RECONSTRUÇÃO ILUSTRATIVA</div>
 </AbsoluteFill>;};
registerRoot(()=> <>{(['hero','detail','deck'] as Mode[]).map(mode=><Composition key={mode} id={'ArtE397J-'+mode} component={Preview} durationInFrames={1} fps={30} width={W} height={H} defaultProps={{mode}}/>)}</>);
