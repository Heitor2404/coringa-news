import React,{useEffect,useLayoutEffect,useRef,useState,useMemo} from 'react';
import {AbsoluteFill,Composition,registerRoot,staticFile,delayRender,continueRender,cancelRender,useCurrentFrame} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import {Box3,Vector3,Group,Mesh,PerspectiveCamera,PMREMGenerator,ShaderMaterial,ShadowMaterial,Raycaster,Object3D,PCFSoftShadowMap} from 'three';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {KTX2Loader} from 'three/examples/jsm/loaders/KTX2Loader.js';
import {MeshoptDecoder} from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';
import {checkedScale,points} from './formatos/SpatialGrammarE397F';
const W=720,H=1280,GOLD='#FFD21F';
type Mode='hero'|'detail'|'deck';
const FPS=30,N=360;
const ease=(x:number)=>{x=Math.max(0,Math.min(1,x));return x*x*(3-2*x);};
const phase=(t:number):Mode=>t<3.1?'hero':t<7.9?'detail':'deck';
const mix=(a:number,b:number,t:number)=>a+(b-a)*t;
const frames:Record<Mode,{words:string[];highlight:number}>={hero:{words:['Como cabe tanta','carga?'],highlight:1},detail:{words:['Contêineres empilhados','em camadas.'],highlight:0},deck:{words:['Fileiras ao longo','do convés.'],highlight:0}};
function Studio(){const {gl,scene}=useThree();useLayoutEffect(()=>{const pm=new PMREMGenerator(gl),room=new RoomEnvironment(),rt=pm.fromScene(room,.08);scene.environment=rt.texture;scene.environmentIntensity=.45;return()=>{scene.environment=null;rt.dispose();room.dispose();pm.dispose();};},[gl,scene]);return null;}
// Original illustrative sea material. No assertion of measured ocean conditions.
function Water(){
 const t=useCurrentFrame()/FPS;
 const mat=useMemo(()=>new ShaderMaterial({uniforms:{uTime:{value:0}},vertexShader:`
 varying vec3 wp;
 void main(){vec4 w=modelMatrix*vec4(position,1.);wp=w.xyz;gl_Position=projectionMatrix*viewMatrix*w;}`,
 fragmentShader:`
 varying vec3 wp;
 uniform float uTime;
 float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
 float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);}
 float waves(vec2 p){
 vec2 drift=vec2(uTime*.16,-uTime*.10);
 vec2 q=p+drift;
 vec2 warp=vec2(noise(q*.53),noise(q*.49+13.2))-.5;
 q+=warp*.8;
 return .10*sin(dot(q,vec2(3.1,1.7))+noise(q*.38)*5.)
 +.045*sin(dot(q,vec2(-5.8,7.1))+noise(q*.86)*5.)
 +.018*sin(dot(q,vec2(11.5,9.2))+noise(q*1.7)*5.);
 }
 void main(){
 vec2 p=wp.xz;float h=waves(p);float e=.04;
 vec3 n=normalize(vec3(-(waves(p+vec2(e,0))-h)*.40/e,1.,-(waves(p+vec2(0,e))-h)*.40/e));
 vec3 v=normalize(cameraPosition-wp);vec3 l=normalize(vec3(-.6,.8,.35));
 float fres=pow(1.-max(0.,dot(n,v)),3.);
 float glint=pow(max(0.,dot(n,normalize(v+l))),24.);
 float mottled=noise(p*.16+uTime*.012)*.52+noise(p*.51)*.30+noise(p*1.8)*.18;
 vec3 c=mix(vec3(.016,.052,.073),vec3(.027,.105,.128),mottled);
 c+=vec3(.014,.030,.034)*max(dot(n,l),0.)+vec3(.047,.075,.083)*glint;
 c=mix(c,vec3(.058,.125,.16),fres*.40);
 float edge=smoothstep(20.,95.,length(cameraPosition-wp));c=mix(c,vec3(.055,.12,.145),edge);
 gl_FragColor=vec4(c,1.);
 #include <tonemapping_fragment>
 #include <colorspace_fragment>
 }`}),[]);
 const shadow=useMemo(()=>new ShadowMaterial({opacity:.15,depthWrite:false}),[]);
 mat.uniforms.uTime.value=t;
 return <><mesh rotation={[-Math.PI/2,0,0]} position={[0,0,0]} material={mat}><planeGeometry args={[700,700]}/></mesh><mesh rotation={[-Math.PI/2,0,0]} position={[0,.006,0]} receiveShadow material={shadow}><planeGeometry args={[100,100]}/></mesh></>;
}
function fit(box:Box3,yaw:number,elev:number,fill:number){
 const target=box.getCenter(new Vector3()),dir=new Vector3(Math.sin(yaw)*Math.cos(elev),Math.sin(elev),Math.cos(yaw)*Math.cos(elev));
 const cam=new PerspectiveCamera(37,W/H,.003,1200);let lo=.02,hi=500;
 function set(d:number){cam.position.copy(target).addScaledVector(dir,d);cam.lookAt(target);cam.updateMatrixWorld(true);cam.updateProjectionMatrix();}
 function ok(d:number){set(d);return points(box).every(p=>{const q=p.project(cam);return Math.abs(q.x)<=fill&&Math.abs(q.y)<=.64&&q.z>=-1&&q.z<=1;});}
 if(!ok(hi))throw Error('ART-FIT');
 for(let i=0;i<40;i++){const d=(lo+hi)/2;if(ok(d))hi=d;else lo=d;}set(hi+.004);return cam;
}
function Ship({marker}:{marker:React.RefObject<SVGPathElement|null>}){
 const {gl,camera,scene}=useThree();const t=useCurrentFrame()/FPS;const released=useRef(false);const [handle]=useState(()=>delayRender('art proof validated GLB'));const [model,setModel]=useState<{wrapper:Group;root:Group;part:Object3D;box:Box3}|null>(null);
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
 useLayoutEffect(()=>{if(!model)return;
 const {box,part,root}=model;const pb=new Box3().setFromObject(part),c=pb.getCenter(new Vector3()),sz=pb.getSize(new Vector3());
 const h=new Vector3(Math.max(sz.x*2.4,.6),Math.max(sz.y*1.8,.6),Math.max(sz.z*1.8,1.2));
 const close=new Box3(c.clone().sub(h),c.clone().add(h));
 const a=ease((t-1.1)/2.7),b=ease((t-6.4)/3.2),w=a*(1-b);
 const yaw=mix(mix(.53,.65,a),.42,b),elev=mix(mix(.77,.86,a),1.20,b);
 const wide=fit(box,yaw,elev,.95),detail=fit(close,yaw,elev,.95);
 const target=box.getCenter(new Vector3()).lerp(c,w);
 const pos=wide.position.clone().lerp(detail.position,w);
 camera.position.copy(pos);camera.lookAt(target);
 (camera as PerspectiveCamera).fov=37;(camera as PerspectiveCamera).updateProjectionMatrix();camera.updateMatrixWorld(true);scene.updateMatrixWorld(true);
 // Overlay bracket follows the visible top of the selected component.
 if(marker.current){marker.current.style.opacity='0';
 if(w>.86){
 const p=c.clone();p.y=pb.max.y+.012;
 const hits=new Raycaster(camera.position,p.clone().sub(camera.position).normalize()).intersectObject(root,true);
 let visible=false;if(hits.length){let obj:Object3D|null=hits[0].object;while(obj){if(obj===part){visible=true;break;}obj=obj.parent;}}
 const q=p.clone().project(camera),x=(q.x+1)*W/2,y=(1-q.y)*H/2;
 const projected=points(pb).map(v=>v.project(camera));const rw=Math.max(24,Math.min(65,(Math.max(...projected.map(v=>v.x))-Math.min(...projected.map(v=>v.x)))*W*.22));
 const rh=Math.max(18,Math.min(42,(Math.max(...projected.map(v=>v.y))-Math.min(...projected.map(v=>v.y)))*H*.18));
 if(visible&&x>80&&x<640&&y>310&&y<830){const k=14;marker.current.setAttribute('d',`M ${x-rw} ${y-rh+k} v -${k} h ${k} M ${x+rw} ${y-rh+k} v -${k} h -${k} M ${x-rw} ${y+rh-k} v ${k} h ${k} M ${x+rw} ${y+rh-k} v ${k} h -${k}`);marker.current.style.opacity=String(ease((w-.86)/.12));}
 }}
 scene.updateMatrixWorld(true);gl.render(scene,camera);
 if(!released.current){released.current=true;requestAnimationFrame(()=>{scene.updateMatrixWorld(true);gl.render(scene,camera);continueRender(handle);});}
 },[model,t,camera,gl,scene,handle,marker]);
 return model?<primitive object={model.wrapper}/>:null;
}
const Preview:React.FC=()=>{const t=useCurrentFrame()/FPS,mode=phase(t),marker=useRef<SVGPathElement>(null),f=frames[mode];
 return <AbsoluteFill style={{background:'#000',color:'#fff',fontFamily:'Arial,sans-serif'}}>
 <ThreeCanvas width={W} height={H} shadows onCreated={({gl})=>{gl.shadowMap.type=PCFSoftShadowMap;}} camera={{position:[12,18,23],fov:37,near:.003,far:1200}}>
 <color attach="background" args={['#163743']}/><Studio/>
 <hemisphereLight args={['#DCEAF7','#214550',.50]}/>
 <directionalLight position={[-14,22,9]} color="#FFF0D8" intensity={1.9} castShadow shadow-mapSize-width={2048} shadow-mapSize-height={2048} shadow-camera-left={-18} shadow-camera-right={18} shadow-camera-top={18} shadow-camera-bottom={-18} shadow-camera-far={80} shadow-bias={-.0003} shadow-normalBias={.025} shadow-radius={4}/>
 <directionalLight position={[10,9,-15]} color="#C4E6F4" intensity={.65}/>
 <Water/><Ship marker={marker}/>
 </ThreeCanvas>
 <AbsoluteFill style={{pointerEvents:'none',background:'linear-gradient(180deg,rgba(0,0,0,.53),rgba(0,0,0,.14) 23%,transparent 38%,transparent 62%,rgba(0,0,0,.56) 84%,rgba(0,0,0,.85))'}}/>
 <div style={{position:'absolute',left:44,top:194,fontSize:25,fontWeight:800,letterSpacing:1.4,textShadow:'0 1px 4px #000'}}>CORINGA EXPLICA</div>
 <div style={{position:'absolute',left:44,top:230,width:120,height:4,background:GOLD}}/>
 <div style={{position:'absolute',left:44,top:247,fontSize:25,fontWeight:900,lineHeight:1.1,padding:'7px 12px',borderLeft:'4px solid '+GOLD,background:'rgba(6,12,22,.84)'}}>NAVIO PORTA-CONTÊINERES</div>
 <svg width={W} height={H} style={{position:'absolute',inset:0}}><path ref={marker} d="" stroke={GOLD} strokeWidth={3} fill="none" opacity={0}/></svg>
 <div style={{position:'absolute',left:44,top:944,width:620,fontSize:41,fontWeight:900,lineHeight:1.08,letterSpacing:-1,textShadow:'0 2px 9px #000'}}>{f.words.map((line,i)=><div key={i}>{line.split(' ').map((w,j)=><span key={j} style={{color:i===f.highlight&&j===0?GOLD:'#fff'}}>{w}{j<line.split(' ').length-1?' ':''}</span>)}</div>)}</div>
 <div style={{position:'absolute',left:44,top:1070,fontSize:12,letterSpacing:.6,color:'#D1D9DE'}}>RECONSTRUÇÃO ILUSTRATIVA</div>
 </AbsoluteFill>;};
registerRoot(()=> <Composition id='SpatialE397K' component={Preview} durationInFrames={N} fps={FPS} width={W} height={H}/>);
