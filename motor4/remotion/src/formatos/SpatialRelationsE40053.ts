
import {Object3D,PerspectiveCamera,Vector3,Raycaster} from 'three';
import {exactPart} from './SpatialGrammarE397F';
import {project} from './SpatialAnnotationsE40052';
import {geometry,type Relation,type P} from './ExplanatoryRelationsE40053';
type SpatialRelation={id:string;kind:Relation['kind'];label:string;labelAt:P;start_frame:number;end_frame:number;fact_id:string;representation:Relation['representation'];anchors:{mesh:string;part:string;local:[number,number,number]}[];value?:number;unit?:string;measurement_source?:string};
function under(n:Object3D,part:Object3D){for(let p:Object3D|null=n;p;p=p.parent)if(p===part)return true;return false;}
export function projectRelation(root:Object3D,cam:PerspectiveCamera,item:SpatialRelation,frame:number):Relation|null{
 if(frame<item.start_frame||frame>=item.end_frame)return null;
 const points:P[]=[];
 for(const a of item.anchors){
  const mesh=exactPart(root,a.mesh),part=exactPart(root,a.part);if(!under(mesh,part)||!a.local.every(Number.isFinite))throw Error('RELATION_BINDING');
  const point=mesh.localToWorld(new Vector3(...a.local)),q=project(point,cam);if(!q)return null;
  const dir=point.clone().sub(cam.position),dist=dir.length();if(dist<1e-7)return null;
  const ray=new Raycaster(cam.position,dir.normalize(),cam.near,cam.far);
  // Conservative: all endpoints must be fixed, visible, actual surfaces. Hidden endpoints require a diagram.
  const hit=ray.intersectObject(root,true)[0];if(!hit||hit.object!==mesh||hit.point.distanceTo(point)>Math.max(1e-5,dist*.0001))return null;
  points.push([q.x,q.y]);
 }
 const r:Relation={id:item.id,kind:item.kind,label:item.label,labelAt:item.labelAt,start:item.start_frame,end:item.end_frame,fact:item.fact_id,representation:item.representation,points,measurement:item.kind==='dimension'?{value:item.value!,unit:item.unit!,source:item.measurement_source!}:undefined};
 geometry(r,frame);return r;
}
