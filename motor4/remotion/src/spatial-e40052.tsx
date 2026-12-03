import React,{useEffect,useLayoutEffect,useRef,useState,useMemo} from 'react';
import {AbsoluteFill,Composition,registerRoot,staticFile,delayRender,continueRender,cancelRender,useCurrentFrame} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import {Box3,Vector3,Group,Mesh,PerspectiveCamera,PMREMGenerator,ShaderMaterial,ShadowMaterial,Raycaster,Object3D,MeshStandardMaterial,Color,SphereGeometry,CapsuleGeometry,Quaternion,CanvasTexture,RepeatWrapping,SRGBColorSpace,MeshBasicMaterial} from 'three';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {KTX2Loader} from 'three/examples/jsm/loaders/KTX2Loader.js';
import {MeshoptDecoder} from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';
import {checkedScale,points,exactPart,bindMotion,animate,type Motion} from './formatos/SpatialGrammarE397F';
import {bindTimeline,poseAt,type Timeline} from './formatos/SpatialTimelineE399';
import {paintAnnotation,type Annotation} from './formatos/SpatialAnnotationsE40052';
import {drawBounds} from './formatos/SpatialDrawBoundsE4005';
const W=720,H=1280,GOLD='#FFD21F';
const FPS=30,N=360;
const ease=(x:number)=>{x=Math.max(0,Math.min(1,x));return x*x*(3-2*x);};
const mix=(a:number,b:number,t:number)=>a+(b-a)*t;
type Beat={mode:'overview'|'detail'|'scale';part?:string;caption:string;yellow:string;yaw:number;elev:number;padding?:number;select?:string};
type Variant='baseline'|'depth'|'diffuse';
type Perf='reference'|'optimized';
type NarrativeShot={start:number;end:number;part:string;highlights:{part:string;start:number;end:number}[];speech:string;fact_ids:string[]};
type NarrativeTimeline=Timeline & {shots:NarrativeShot[]};
type ArtPlan={annotations?:Annotation[];timeline?:NarrativeTimeline;axisEvidence?:Motion[];publish?:false;id:string;title:string;support?:{part:string;surface:'min'|'top';exposedMetres?:number};environment:'sea'|'field'|'worksite';beats:Beat[];motion?:Motion[]};
import raw from '../../../benchmarks/e397m/plans.json';
const PLANS=raw.plans as ArtPlan[];
function beatAt(plan:ArtPlan,t:number){if(!plan.timeline)return Math.min(plan.beats.length-1,Math.floor(t/4));const i=plan.timeline.shots.findIndex(x=>t>=x.start&&t<x.end);return i<0?plan.beats.length-1:i;}
function Studio(){const {gl,scene}=useThree();useLayoutEffect(()=>{const pm=new PMREMGenerator(gl),room=new RoomEnvironment(),rt=pm.fromScene(room,.08);scene.environment=rt.texture;scene.environmentIntensity=.45;return()=>{scene.environment=null;rt.dispose();room.dispose();pm.dispose();};},[gl,scene]);return null;}
// Original illustrative sea material. No assertion of measured ocean conditions.
function Water({t}:{t:number}){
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
 +.006*sin(dot(q,vec2(8.2,6.3))+noise(q*1.7)*5.);
 }
 void main(){
 vec2 p=wp.xz;float h=waves(p);float e=.04;
 vec3 n=normalize(vec3(-(waves(p+vec2(e,0))-h)*.40/e,1.,-(waves(p+vec2(0,e))-h)*.40/e));
 vec3 v=normalize(cameraPosition-wp);vec3 l=normalize(vec3(-.6,.8,.35));
 float fres=pow(1.-max(0.,dot(n,v)),3.);
 float glint=pow(max(0.,dot(n,normalize(v+l))),12.);
 float mottled=noise(p*.16+uTime*.012)*.52+noise(p*.51)*.30+noise(p*1.8)*.18;
 vec3 c=mix(vec3(.016,.052,.073),vec3(.027,.105,.128),mottled);
 c+=vec3(.014,.030,.034)*max(dot(n,l),0.)+vec3(.018,.032,.039)*glint;
 c=mix(c,vec3(.058,.125,.16),fres*.40);
 float edge=smoothstep(20.,95.,length(cameraPosition-wp));c=mix(c,vec3(.055,.12,.145),edge);
 gl_FragColor=vec4(c,1.);
 #include <tonemapping_fragment>
 #include <colorspace_fragment>
 }`}),[]);
 mat.uniforms.uTime.value=t;
 return <><mesh rotation={[-Math.PI/2,0,0]} position={[0,0,0]} material={mat}><planeGeometry args={[700,700]}/></mesh></>;
}
function fit(box:Box3,yaw:number,elev:number,fill:number){
 const target=box.getCenter(new Vector3()),dir=new Vector3(Math.sin(yaw)*Math.cos(elev),Math.sin(elev),Math.cos(yaw)*Math.cos(elev));
 const cam=new PerspectiveCamera(37,W/H,.003,1200);let lo=.02,hi=500;
 function set(d:number){cam.position.copy(target).addScaledVector(dir,d);cam.lookAt(target);cam.updateMatrixWorld(true);cam.updateProjectionMatrix();}
 function ok(d:number){set(d);return points(box).every(p=>{const q=p.project(cam);return Math.abs(q.x)<=fill&&Math.abs(q.y)<=.65&&q.z>=-1&&q.z<=1;});}
 if(!ok(hi))throw Error('ART-FIT');
 for(let i=0;i<40;i++){const d=(lo+hi)/2;if(ok(d))hi=d;else lo=d;}set(hi+.004);return cam;
}
// Context families, not replicas of actual sites. Shared contact plane and directional lighting.
function Land({environment}:{environment:'field'|'worksite'}){
 const mat=useMemo(()=>new ShaderMaterial({uniforms:{base:{value:new Color(environment==='field'?'#687B54':'#88745E')},sky:{value:new Color(environment==='field'?'#829DA8':'#9C9B90')}},
 vertexShader:`varying vec3 wp;void main(){vec4 w=modelMatrix*vec4(position,1.);wp=w.xyz;gl_Position=projectionMatrix*viewMatrix*w;}`,
 fragmentShader:`varying vec3 wp;uniform vec3 base;uniform vec3 sky;
 float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
 float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);}
 void main(){vec2 p=wp.xz;float v=.62*n(p*.37)+.27*n(p*1.1)+.11*n(p*3.0);
 vec3 c=base*(.88+.24*v);c=mix(c,sky,smoothstep(38.,180.,length(cameraPosition-wp)));
 gl_FragColor=vec4(c,1.);
 #include <tonemapping_fragment>
 #include <colorspace_fragment>
 }`}),[environment]);
 return <mesh rotation={[-Math.PI/2,0,0]} position={[0,0,0]} material={mat}><planeGeometry args={[2000,2000]}/></mesh>;
}
// Stable, analytic contact shading. No shadow-map boundaries or self-shadow acne.
// It is a stylized ambient-contact approximation, not a physical solar shadow.
function contact(box:Box3,opacity:number){
 const mat=new ShaderMaterial({transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-1,polygonOffsetUnits:-1,uniforms:{opacity:{value:opacity}},
 vertexShader:`varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
 fragmentShader:`varying vec2 vUv;uniform float opacity;void main(){vec2 q=abs(vUv*2.-1.);float a=1.-smoothstep(.16,1.,pow(q.x,2.)+pow(q.y,2.));gl_FragColor=vec4(.015,.025,.027,a*opacity);}`});
 const mesh=new Mesh(new (PlaneGeometry)(1,1),mat);mesh.rotation.x=-Math.PI/2;mesh.renderOrder=1;
 const c=box.getCenter(new Vector3()),size=box.getSize(new Vector3());mesh.position.set(c.x,.0015,c.z);mesh.scale.set(Math.max(.01,size.x*1.55),Math.max(.01,size.z*1.35),1);return mesh;
}
import {PlaneGeometry} from 'three';
// Original neutral scale silhouette: smooth connected volumes, nominal height 1.75 m.
function human(){
 const g=new Group(),mat=new MeshStandardMaterial({color:'#DAD5CA',roughness:.88,metalness:0});
 const ball=(p:number[],s:number[])=>{const m=new Mesh(new SphereGeometry(1,20,16),mat);m.position.set(p[0],p[1],p[2]);m.scale.set(s[0],s[1],s[2]);m.castShadow=false;g.add(m);};
 const limb=(a:number[],b:number[],r:number)=>{const p=new Vector3(a[0],a[1],a[2]),q=new Vector3(b[0],b[1],b[2]),d=q.clone().sub(p);const m=new Mesh(new CapsuleGeometry(r,d.length(),6,12),mat);m.position.copy(p.add(q).multiplyScalar(.5));m.quaternion.setFromUnitVectors(new Vector3(0,1,0),d.normalize());m.castShadow=true;g.add(m);};
 ball([0,1.635,0],[.088,.115,.093]);limb([0,1.47,0],[0,1.55,0],.047);ball([0,1.28,0],[.166,.245,.095]);ball([0,1.04,0],[.135,.145,.09]);
 for(const side of [-1,1]){limb([side*.072,1.01,0],[side*.083,.55,0],.067);limb([side*.083,.55,0],[side*.085,.10,0],.045);ball([side*.085,.055,.05],[.052,.055,.112]);limb([side*.14,1.40,0],[side*.205,1.16,0],.046);limb([side*.205,1.16,0],[side*.211,.89,0],.036);ball([side*.211,.84,0],[.036,.063,.03]);}
 const b=new Box3().setFromObject(g);g.position.y=-b.min.y;return g;
}
type MatBinding={material:MeshStandardMaterial;original:Color;emissive:Color;intensity:number;node:Object3D};
type Loaded={wrapper:Group;root:Group;person:Group;factor:number;whole:Box3;motions:ReturnType<typeof bindMotion>[];timelineBindings:ReturnType<typeof bindTimeline>;materials:MatBinding[];groundShadow:Mesh;personShadow:Mesh};
function isUnder(node:Object3D,ancestor:Object3D){let o:Object3D|null=node;while(o){if(o===ancestor)return true;o=o.parent;}return false;}
function Asset({plan,measure,annotations,t,variant,perf,cleanEditorial=false}:{cleanEditorial?:boolean;plan:ArtPlan;measure:React.RefObject<SVGPathElement|null>;annotations:React.RefObject<SVGGElement|null>;t:number;variant:Variant;perf:Perf}){
 const {gl,camera,scene}=useThree(),released=useRef(false);
 const [handle]=useState(()=>delayRender('E397M validated GLB')), [loaded,setLoaded]=useState<Loaded|null>(null);
 useEffect(()=>{let active=true;const ktx=new KTX2Loader().setTranscoderPath(staticFile('e397f/basis/')).detectSupport(gl);const loader=new GLTFLoader().setKTX2Loader(ktx).setMeshoptDecoder(MeshoptDecoder);
 Promise.all([loader.loadAsync(staticFile('e397f/'+plan.id+'.glb')),fetch(staticFile('e397f/'+plan.id+'.asset.json')).then(r=>{if(!r.ok)throw Error('META');return r.json();})]).then(([gltf,meta])=>{
 if(!active)return;const root=gltf.scene;root.updateMatrixWorld(true);const initial=new Box3().setFromObject(root),factor=checkedScale(initial.getSize(new Vector3()),meta.provider_metadata);
 if(plan.environment==='sea'&&!String(meta.provider_metadata.description).toLowerCase().includes('waterline at the origin'))throw Error('WATERLINE');
 const wrapper=new Group();wrapper.add(root);wrapper.scale.setScalar(factor);wrapper.updateMatrixWorld(true);const box=new Box3().setFromObject(wrapper),c=box.getCenter(new Vector3());let datum=box.min.y;let supportBox=box.clone();if(plan.support){supportBox=new Box3().setFromObject(exactPart(root,plan.support.part));if(supportBox.isEmpty())throw Error('SUPPORT-EMPTY');datum=plan.support.surface==='top'?supportBox.max.y-(plan.support.exposedMetres??0)*factor:supportBox.min.y;}
 wrapper.position.set(-c.x,plan.environment==='sea'?0:-datum,-c.z);wrapper.updateMatrixWorld(true);
 const motions=(plan.motion??[]).map(m=>bindMotion(root,m)),whole=new Box3();
 const timelineBindings=plan.timeline?bindTimeline(root,plan.timeline,meta.sha256):[];
 if(plan.timeline){if(plan.motion?.length||plan.timeline.shots.length!==plan.beats.length)throw Error('E400-PLAN');for(const track of plan.timeline.tracks){if(track.channel!=='rotation')throw Error('E400-TRANSLATION-NOT-YET-VISUALLY-VALIDATED');const ev=plan.axisEvidence?.find(x=>x.part===track.part);if(!ev)throw Error('E400-MISSING-AXIS-PROOF');const actual=bindMotion(root,ev).axis;const expected=new Vector3(...track.segments[0].axis);if(actual.distanceTo(expected)>1e-5)throw Error('E400-AXIS-MISMATCH');}}
 const apply=(time:number)=>{if(plan.timeline)poseAt(timelineBindings,time);else animate(motions,time);};
 const samples=timelineBindings.length?72:perf==='optimized'&&motions.length===0?1:72;
 for(let i=0;i<samples;i++){apply(plan.timeline?plan.timeline.duration*i/Math.max(1,samples-1):i*.20);wrapper.updateMatrixWorld(true);whole.union(new Box3().setFromObject(wrapper));}apply(0);wrapper.updateMatrixWorld(true);whole.min.y=Math.max(0,whole.min.y);
 for(const beat of plan.beats){if(beat.part)exactPart(root,beat.part);if(beat.select)exactPart(root,beat.select);}
 const materials:MatBinding[]=[];root.traverse(o=>{if(o instanceof Mesh){o.castShadow=false;o.receiveShadow=false;const clone=(m:any)=>{const n=m.clone();if(n instanceof MeshStandardMaterial){n.fog=false;n.roughness=Math.max(n.roughness,.48);n.envMapIntensity=Math.min(n.envMapIntensity,.65);if(n.normalMap)n.normalScale.multiplyScalar(.8);if(variant==='diffuse'){n.metalness=0;n.roughness=1;n.envMapIntensity=0;n.normalMap=null;n.roughnessMap=null;n.metalnessMap=null;n.needsUpdate=true;}materials.push({material:n,original:n.color.clone(),emissive:n.emissive.clone(),intensity:n.emissiveIntensity,node:o});}return n;};o.material=Array.isArray(o.material)?o.material.map(clone):clone(o.material);}});
 for(const beat of plan.beats){if(beat.select&&!materials.some(m=>isUnder(m.node,exactPart(root,beat.select!))))throw Error('E397L-SELECT-NO-MATERIAL '+beat.select);}
 const person=human(),height=new Box3().setFromObject(person).getSize(new Vector3()).y;person.scale.setScalar(factor*1.75/height);person.visible=false;
 const foot=plan.support?new Box3().setFromObject(exactPart(root,plan.support.part)):whole.clone();const groundShadow=contact(foot,plan.environment==='sea'?.26:.42);const personShadow=contact(new Box3().setFromObject(person),.45);personShadow.visible=false;
 if(plan.timeline)for(const shot of plan.timeline.shots){exactPart(root,shot.part);for(const h of shot.highlights){const node=exactPart(root,h.part);if(!materials.some(m=>isUnder(m.node,node)))throw Error('E400-HIGHLIGHT-EMPTY');}}
 setLoaded({wrapper,root,person,factor,whole,motions,timelineBindings,materials,groundShadow,personShadow});
 }).catch(e=>cancelRender(e instanceof Error?e:new Error(String(e))));return()=>{active=false;ktx.dispose();};},[plan,gl,variant,perf]);
 useLayoutEffect(()=>{if(!loaded)return;const {wrapper,root,person,factor,whole,motions,timelineBindings,materials,personShadow}=loaded;if(plan.timeline)poseAt(timelineBindings,t);else animate(motions,t);wrapper.updateMatrixWorld(true);
 const i=beatAt(plan,t),beat=plan.beats[i],shot=plan.timeline?.shots[i],local=t-(shot?.start??i*4),duration=shot?shot.end-shot.start:4;
 let box=whole.clone();person.visible=beat.mode==='scale';personShadow.visible=person.visible;if(measure.current)measure.current.style.opacity='0';
 const part=beat.part?exactPart(root,beat.part):null;
 if(part){const pb=beat.mode==='detail'?drawBounds(part):new Box3().setFromObject(part),c=pb.getCenter(new Vector3()),sz=pb.getSize(new Vector3());
 if(beat.mode==='detail'){const h=sz.multiplyScalar((beat.padding??1.6)*.5);h.x=Math.max(h.x,.25);h.y=Math.max(h.y,.25);h.z=Math.max(h.z,.25);box=new Box3(c.clone().sub(h),c.clone().add(h));}
 if(beat.mode==='scale'){
 // Feet use the same ground datum as the asset, not the component center.
 person.position.set(pb.max.x+.55*factor,0,c.z);person.updateMatrixWorld(true);const first=new Box3().setFromObject(person);person.position.y-=first.min.y;person.updateMatrixWorld(true);
 const p=new Box3().setFromObject(person);const pc=p.getCenter(new Vector3());personShadow.position.set(pc.x,.0022,pc.z);box=p.clone();box.expandByPoint(new Vector3(pb.max.x,0,c.z));box.expandByPoint(new Vector3(pb.min.x,Math.max(0,Math.min(pb.max.y,2.2*factor)),c.z));const size=box.getSize(new Vector3()),center=box.getCenter(new Vector3());size.multiplyScalar(.72);box=new Box3(center.clone().sub(size),center.clone().add(size));
 }
 }
 const selectedParts=shot?shot.highlights.filter(h=>t>=h.start&&t<h.end).map(h=>exactPart(root,h.part)):beat.select?[exactPart(root,beat.select)]:[];
 const emphasis=selectedParts.length?1:0; // constant throughout each deliberate shot; no emissive pulse
 for(const b of materials){const own=selectedParts.some(node=>isUnder(b.node,node));b.material.color.copy(b.original).multiplyScalar(1-(own?0:.27)*emphasis);b.material.emissive.copy(b.emissive);b.material.emissiveIntensity=b.intensity;}
 const yaw=beat.yaw+(local/duration-.5)*.29,elev=beat.elev+(local/duration-.5)*.09;
 const cam=fit(box,yaw,elev,.95);if(beat.mode==='detail'){const target=box.getCenter(new Vector3());cam.position.lerp(target,.07*ease(local/duration));cam.lookAt(target);cam.updateMatrixWorld(true);}camera.position.copy(cam.position);camera.quaternion.copy(cam.quaternion);const pcamera=camera as PerspectiveCamera;pcamera.fov=37;if(variant!=='baseline'){const dir=cam.getWorldDirection(new Vector3());const nearest=Math.min(...points(whole).map(p=>p.clone().sub(cam.position).dot(dir)));pcamera.near=Math.max(.03,Math.min(2,nearest*.15));}else pcamera.near=.003;pcamera.far=1200;pcamera.updateProjectionMatrix();camera.updateMatrixWorld(true);scene.updateMatrixWorld(true);
 if(beat.mode==='detail'&&part){const original=new Box3().setFromObject(part),corrected=drawBounds(part);console.log('E4005_CAMERA '+JSON.stringify({frame:Math.round(t*FPS),part:part.name,yaw,elev,rawSize:original.getSize(new Vector3()).toArray(),drawSize:corrected.getSize(new Vector3()).toArray(),near:pcamera.near,distance:pcamera.position.distanceTo(corrected.getCenter(new Vector3()))}));}
 if(annotations.current)paintAnnotation(annotations.current,root,pcamera,plan.annotations??[],Math.round(t*FPS));
 if(beat.mode==='scale'&&measure.current){
 const pb=new Box3().setFromObject(person),c=pb.getCenter(new Vector3());const p1=new Vector3(pb.max.x+.12*factor,pb.min.y,c.z).project(camera),p2=new Vector3(pb.max.x+.12*factor,pb.max.y,c.z).project(camera);
 const x1=(p1.x+1)*W/2,y1=(1-p1.y)*H/2,x2=(p2.x+1)*W/2,y2=(1-p2.y)*H/2;
 if([x1,x2].every(x=>x>44&&x<675)&&[y1,y2].every(y=>y>320&&y<920)){measure.current.setAttribute('d',`M ${x1-8} ${y1} h 16 M ${x1} ${y1} L ${x2} ${y2} M ${x2-8} ${y2} h 16`);measure.current.style.opacity='1';}
 }
 if(cleanEditorial&&annotations.current){const b=annotations.current.getBBox();console.log('E403_SPATIAL_GEOMETRY '+JSON.stringify({frame:Math.round(t*FPS),bbox:[b.x,b.y,b.width,b.height],measureVisible:measure.current?.style.opacity==='1'}));}
 scene.updateMatrixWorld(true);if(perf==='reference'||!released.current)gl.render(scene,camera);if(!released.current){released.current=true;requestAnimationFrame(()=>{scene.updateMatrixWorld(true);gl.render(scene,camera);continueRender(handle);});}
 },[loaded,t,plan,camera,gl,scene,handle,measure,annotations,variant,perf,cleanEditorial]);
 return loaded?<><primitive object={loaded.wrapper}/><primitive object={loaded.person}/><primitive object={loaded.groundShadow}/><primitive object={loaded.personShadow}/></>:null;
}
const Preview:React.FC<{plan:ArtPlan;variant:Variant;perf:Perf;freeze?:boolean;cleanEditorial?:boolean}>=({plan,variant,perf,freeze,cleanEditorial=false})=>{const frame=useCurrentFrame(),t=freeze?5.5:frame/FPS,beat=plan.beats[beatAt(plan,t)],measure=useRef<SVGPathElement>(null),annotations=useRef<SVGGElement>(null);
 const sky=plan.environment==='sea'?'#163743':plan.environment==='field'?'#829DA8':'#9C9B90';
 return <AbsoluteFill style={{background:'#000',color:'#fff',fontFamily:'Arial,sans-serif'}}>
 <ThreeCanvas width={W} height={H} gl={{antialias:true}} camera={{position:[12,18,23],fov:37,near:.003,far:1200}}>
 <color attach="background" args={[sky]}/>
 <hemisphereLight args={['#DCEAF7','#A5A8A2',1.05]}/>
 <directionalLight position={[-14,22,9]} color="#FFF0D8" intensity={2.15}/>
 <directionalLight position={[10,9,-15]} color="#C4E6F4" intensity={1.15}/><directionalLight position={[3,8,18]} color="#E7E7E7" intensity={.45}/>
 {plan.environment==='sea'?<Water t={t}/>:<Land environment={plan.environment}/>}<Asset plan={plan} measure={measure} annotations={annotations} t={t} variant={variant} perf={perf} cleanEditorial={cleanEditorial}/>
 </ThreeCanvas>
 <AbsoluteFill style={{pointerEvents:'none',background:'linear-gradient(180deg,rgba(0,0,0,.53),rgba(0,0,0,.14) 23%,transparent 38%,transparent 62%,rgba(0,0,0,.56) 84%,rgba(0,0,0,.85))'}}/>
 {!cleanEditorial&&<><div style={{position:'absolute',left:44,top:185,fontSize:28,fontWeight:800,letterSpacing:1.4,textShadow:'0 1px 4px #000'}}>CORINGA EXPLICA</div>
 <div style={{position:'absolute',left:44,top:230,width:120,height:4,background:GOLD}}/>
 <div style={{position:'absolute',left:44,top:247,fontSize:25,fontWeight:900,lineHeight:1.1,padding:'7px 12px',borderLeft:'4px solid '+GOLD,background:'rgba(6,12,22,.84)'}}>{plan.title}</div></>}
 <svg width={W} height={H} style={{position:'absolute',inset:0}}><path ref={measure} d="" stroke={GOLD} strokeWidth={3} fill="none" opacity={0}/><g ref={annotations}/></svg>
 {!cleanEditorial&&<><div style={{position:'absolute',left:44,top:946,width:620,fontSize:41,fontWeight:900,lineHeight:1.08,letterSpacing:-1,textShadow:'0 2px 9px #000'}}>{beat.caption.split(' ').map((w,i)=><span key={i} style={{color:w===beat.yellow?GOLD:'#fff'}}>{w}{' '}</span>)}</div>
 <div style={{position:'absolute',left:44,top:1070,fontSize:12,letterSpacing:.6,color:'#D1D9DE'}}>RECONSTRUÇÃO ILUSTRATIVA</div></>}
 </AbsoluteFill>;};
registerRoot(()=> <Composition id="SpatialE40052" component={Preview} durationInFrames={300} fps={FPS} width={W} height={H} defaultProps={{plan:PLANS.find(p=>p.id==='wind')!,variant:'depth',perf:'optimized'}} calculateMetadata={({props})=>{const p=props.plan;if(props.cleanEditorial&&props.freeze)throw Error('E403-CLEAN-FREEZE');if(!p.timeline||!p.annotations?.length||p.publish!==false)throw Error('E400-NARRATIVE-REQUIRED');const frames=p.timeline.duration*FPS;if(Math.abs(frames-Math.round(frames))>1e-6)throw Error('E400-FRAME-DURATION');return {durationInFrames:Math.round(frames)};}}/>);
