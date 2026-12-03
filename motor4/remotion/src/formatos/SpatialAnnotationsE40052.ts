import {Box3,Object3D,PerspectiveCamera,Quaternion,Raycaster,Vector3} from 'three';
import {drawBounds} from './SpatialDrawBoundsE4005';
import {exactPart} from './SpatialGrammarE397F';
export type Annotation={id:string;kind:'callout'|'rotation';part:string;anchor:string;shot:number;start_frame:number;end_frame:number;fact_id:string;label:string;lane:'left'|'right';evidence:string;axis?:[number,number,number];sign?:number;surfaceLock?:SurfaceLock;region?:{reference:string;group:string;radius_factor:number;evidence:string}};
type P={x:number;y:number};
type SurfaceLock={mesh:string;local:[number,number,number]};
const W=720,H=1280;
export function project(p:Vector3,cam:PerspectiveCamera):P|null{
 const q=p.clone().project(cam);if(![q.x,q.y,q.z].every(Number.isFinite)||q.z< -1||q.z>1||Math.abs(q.x)>.98||Math.abs(q.y)>.98)return null;
 return {x:(q.x+1)*W/2,y:(1-q.y)*H/2};
}
function under(node:Object3D,ancestor:Object3D){for(let n:Object3D|null=node;n;n=n.parent)if(n===ancestor)return true;return false;}
export function visibleAnchor(root:Object3D,part:Object3D,anchor:Object3D,cam:PerspectiveCamera,region?:Annotation['region'],lock?:SurfaceLock){
 const b=drawBounds(region?exactPart(root,region.reference):anchor),c=b.getCenter(new Vector3()),s=b.getSize(new Vector3());
 if(region){const group=exactPart(root,region.group);if(!under(part,group)||!under(exactPart(root,region.reference),group)||region.radius_factor<1||region.radius_factor>4)throw Error('REGION_UNVERIFIED');s.setScalar(Math.max(s.x,s.y,s.z)*2*region.radius_factor);}if(b.isEmpty())return null;
 // First surface hit must belong to the declared semantic target. Fixed deterministic candidates.
 const offsets=[[0,0,0],[.25,0,0],[-.25,0,0],[0,.25,0],[0,-.25,0],[0,0,.25],[0,0,-.25],...[-.38,0,.38].flatMap(x=>[-.38,0,.38].flatMap(y=>[-.38,0,.38].map(z=>[x,y,z])))];
 if(region){for(const x of [-.45,-.30,-.15,0,.15,.30,.45])for(const y of [-.3,0,.3])for(const z of [-.45,-.3,-.15,0,.15,.3,.45])offsets.push([x,y,z]);}
 const ray=new Raycaster();
 if(lock){
  const mesh=exactPart(root,lock.mesh);if(!under(mesh,part)||!lock.local.every(Number.isFinite))throw Error('SURFACE_LOCK_INVALID');
  const p=mesh.localToWorld(new Vector3(...lock.local)),dir=p.clone().sub(cam.position);
  if(dir.lengthSq()<1e-10||region&&p.distanceTo(c)>s.x*.5)return null;
  ray.set(cam.position,dir.normalize());ray.near=cam.near;ray.far=cam.far;
  const hit=ray.intersectObject(root,true)[0];
  // A fixed local surface point, not the first available point from an arbitrary ray.
  if(!hit||hit.object!==mesh||hit.point.distanceTo(p)>Math.max(1e-5,dir.length()*.0001))return null;
  const q=project(p,cam);if(!q||q.x<30||q.x>660||q.y<315||q.y>900)return null;
  return {q,hit:mesh.name,surfaceLock:lock};
 }
 for(const o of offsets){const p=c.clone().add(new Vector3(o[0]*s.x,o[1]*s.y,o[2]*s.z));const dir=p.clone().sub(cam.position);if(dir.lengthSq()<1e-10)continue;ray.set(cam.position,dir.normalize());ray.near=cam.near;ray.far=cam.far;const hit=ray.intersectObject(root,true)[0];if(!hit||!under(hit.object,part)||region&&hit.point.distanceTo(c)>s.x*.5)continue;const q=project(hit.point,cam);if(q&&q.x>=30&&q.x<=660&&q.y>=315&&q.y<=900)return {q,hit:hit.object.name,surfaceLock:{mesh:hit.object.name,local:hit.object.worldToLocal(hit.point.clone()).toArray() as [number,number,number]}};}
 return null;
}
export function rotationSign(axis:Vector3,center:Vector3,cam:PerspectiveCamera,sign:number){
 // Project two ordered directions in the physical rotation plane. SVG y increases downward.
 const a=Math.abs(axis.y)<.9?new Vector3(0,1,0):new Vector3(1,0,0);
 a.addScaledVector(axis,-a.dot(axis)).normalize();const b=axis.clone().cross(a).multiplyScalar(sign);
 const d=cam.position.distanceTo(center)*.015;const p=project(center,cam),u=project(center.clone().addScaledVector(a,d),cam),v=project(center.clone().addScaledVector(b,d),cam);
 if(!p||!u||!v)return 0;const cross=(u.x-p.x)*(v.y-p.y)-(u.y-p.y)*(v.x-p.x);return Math.abs(cross)<.1?0:Math.sign(cross);
}
function svg(tag:string,attrs:Record<string,string|number>,text?:string){
 const e=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,String(v));if(text)e.textContent=text;return e;
}
export function paintAnnotation(host:SVGGElement,root:Object3D,cam:PerspectiveCamera,items:Annotation[],frame:number){
 host.replaceChildren();const active=items.filter(a=>frame>=a.start_frame&&frame<a.end_frame);const rows=[];
 for(const a of active){
  const part=exactPart(root,a.part),anchor=exactPart(root,a.anchor),v=visibleAnchor(root,part,anchor,cam,a.region,a.surfaceLock);
  const row:{id:string;status:string;reason?:string;x?:number;y?:number;hit?:string;direction?:number;labelBox?:number[];surfaceLock?:SurfaceLock}={id:a.id,status:'HIDDEN'};
  rows.push(row);if(!v){row.reason='NO_VISIBLE_TARGET_IN_SAFE_REGION';continue;}const {q,hit}=v;row.x=q.x;row.y=q.y;row.hit=hit;row.surfaceLock=v.surfaceLock;
  // A short leader on a reserved side. Labels do not enter the title or caption lanes.
  const width=Math.max(126,a.label.length*15+30),height=46;
  const y0=Math.max(340,Math.min(820,q.y-(a.kind==='rotation'?148:92)));
  const positions=[a.lane,a.lane==='left'?'right':'left'].flatMap(lane=>[y0,Math.max(340,y0-65),Math.min(820,y0+110)].map(y=>({lane,y,x:lane==='left'?44:660-width})));
  const pos=positions.find(p=>!(q.x>=p.x-15&&q.x<=p.x+width+15&&q.y>=p.y-15&&q.y<=p.y+height+15));
  if(!pos){row.reason='NO_LABEL_POSITION';continue;}
  const {x,y,lane}=pos;
  row.labelBox=[x,y,width,height];
  const endX=lane==='left'?x+width:x,endY=y+height/2;
  const g=svg('g',{});
  if(a.kind==='rotation'){
   if(!a.axis||!part.parent||!a.sign){row.reason='NO_ROTATION_AXIS';continue;}
   const axis=new Vector3(...a.axis).applyQuaternion(part.parent.getWorldQuaternion(new Quaternion())).normalize();
   const center=part.getWorldPosition(new Vector3()),p=project(center,cam),direction=rotationSign(axis,center,cam,a.sign);if(!p||!direction){row.reason='ROTATION_PLANE_EDGE_ON';continue;}
   const radius=80;if(p.x-radius<30||p.x+radius>680||p.y-radius<315||p.y+radius>910){row.reason='ROTATION_OUTSIDE_SAFE_REGION';continue;}
   const angles=Array.from({length:25},(_,i)=>-.9+direction*i/24*2.35);
   const points=angles.map(t=>({x:p.x+radius*Math.cos(t),y:p.y+radius*Math.sin(t)}));
   const last=points.at(-1)!,prev=points.at(-2)!;const dx=last.x-prev.x,dy=last.y-prev.y,len=Math.hypot(dx,dy),ux=dx/len,uy=dy/len;
   const d=points.map((p,i)=>(i?'L':'M')+' '+p.x+' '+p.y).join(' ');
   g.append(svg('path',{d,fill:'none',stroke:'#101820','stroke-width':10,'stroke-linecap':'round'}),svg('path',{d,fill:'none',stroke:'#FFD21F','stroke-width':5,'stroke-linecap':'round'}),svg('polygon',{points:`${last.x},${last.y} ${last.x-13*ux+7*uy},${last.y-13*uy-7*ux} ${last.x-13*ux-7*uy},${last.y-13*uy+7*ux}`,fill:'#FFD21F'}));row.direction=direction;
  }
  const d=`M ${q.x} ${q.y} L ${endX} ${endY}`;
  g.append(svg('path',{d,stroke:'#101820','stroke-width':5,fill:'none'}),svg('path',{d,stroke:'#FFD21F','stroke-width':3,fill:'none'}),svg('circle',{cx:q.x,cy:q.y,r:4,fill:'#FFD21F',stroke:'#111','stroke-width':1}),svg('rect',{x,y,width,height,rx:3,fill:'#101820','fill-opacity':.88}),svg('text',{x:x+14,y:y+31,fill:'#fff','font-size':24,'font-weight':800,'font-family':'Arial,sans-serif'},a.label));
  host.append(g);row.status='VISIBLE';
 }
 console.log('E4004_FRAME '+JSON.stringify({frame,rows}));
}
