import {Box3,PerspectiveCamera,Vector3,Group,Object3D,Quaternion} from 'three';
export const W=720,H=1280,VIEW_TOP=180,VIEW_H=900,FPS=30,SHOT_FRAMES=120;
export type V3=[number,number,number];
export type Shot={mode:'overview'|'detail'|'scale';part?:string;caption:string;yaw:number;elev:number;padding?:number};
export type Motion={part:string;axis:V3;speed:number;children?:string[]};
export type Plan={id:string;title:string;environment:string;asset:{id:string;slug:string;version:number;sha256:string;bytes:number};shots:Shot[];motion?:Motion[]};
export function exactPart(root:Object3D,name:string){const matches:Object3D[]=[];root.traverse(o=>{if(o.name===name)matches.push(o);});if(matches.length!==1)throw Error('E397F-PART '+name+' '+matches.length);return matches[0];}
export function checkedScale(size:Vector3,meta:{units:string;dimensions:{x:number;y:number;z:number}}){
 if(meta.units!=='meters'||![size.x,size.y,size.z].every((v,i)=>Number.isFinite(v)&&v>0&&Math.abs(v-[meta.dimensions.x,meta.dimensions.y,meta.dimensions.z][i])<=Math.max(.1,v*.12)))throw Error('E397F-UNITS-OR-DIMENSIONS');
 return 20/Math.max(size.x,size.y,size.z);
}
export function padded(box:Box3,padding:number){const c=box.getCenter(new Vector3()),h=box.getSize(new Vector3()).multiplyScalar(padding*.5);return new Box3(c.clone().sub(h),c.clone().add(h));}
export function points(box:Box3){return [box.min.x,box.max.x].flatMap(x=>[box.min.y,box.max.y].flatMap(y=>[box.min.z,box.max.z].map(z=>new Vector3(x,y,z))));}
export function cameraFor(box:Box3,yaw:number,elev:number){
 if(box.isEmpty())throw Error('E397F-EMPTY-BOX');
 const target=box.getCenter(new Vector3()),dir=new Vector3(Math.sin(yaw)*Math.cos(elev),Math.sin(elev),Math.cos(yaw)*Math.cos(elev));
 const cam=new PerspectiveCamera(36,W/VIEW_H,.005,1000);let lo=.01,hi=300;
 const set=(d:number)=>{cam.position.copy(target).addScaledVector(dir,d);cam.lookAt(target);cam.updateMatrixWorld(true);cam.updateProjectionMatrix();};
 const fits=(d:number)=>{set(d);return points(box).every(p=>{const q=p.project(cam);return Math.abs(q.x)<=.90&&Math.abs(q.y)<=.90&&q.z>=-1&&q.z<=1;});};
 if(!fits(hi))throw Error('E397F-CAMERA');
 for(let i=0;i<32;i++){const d=(lo+hi)/2;if(fits(d))hi=d;else lo=d;}set(hi+.002);
 return {cam,target};
}
export function projectPoint(p:Vector3,cam:PerspectiveCamera){const q=p.clone().project(cam);return {x:(q.x+1)*W/2,y:(1-q.y)*VIEW_H/2+VIEW_TOP,visible:Math.abs(q.x)<.96&&Math.abs(q.y)<.96&&q.z>=-1&&q.z<=1};}
export function shotAt(plan:Plan,frame:number){const i=Math.min(plan.shots.length-1,Math.max(0,Math.floor(frame/SHOT_FRAMES)));const local=(frame-i*SHOT_FRAMES)/(SHOT_FRAMES-1);return {shot:plan.shots[i],index:i,local};}
export function bindMotion(root:Object3D,m:Motion){
 const part=exactPart(root,m.part);if(!part.parent)throw Error('E397F-MOTION-PARENT');
 for(const name of m.children??[]){if(!part.getObjectByName(name))throw Error('E397F-MOTION-HIERARCHY '+name);}
 const axis=new Vector3(...m.axis).applyQuaternion(root.getWorldQuaternion(new Quaternion())).applyQuaternion(part.parent.getWorldQuaternion(new Quaternion()).invert()).normalize();
 const initial=part.quaternion.clone();return {part,axis,initial,speed:m.speed};
}
export function animate(bindings:ReturnType<typeof bindMotion>[],t:number){for(const b of bindings)b.part.quaternion.copy(new Quaternion().setFromAxisAngle(b.axis,b.speed*t).multiply(b.initial));}
