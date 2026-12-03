import {PerspectiveCamera,Vector3} from 'three';
import {cruise} from './GlobalMapMotionE396D';
import {MODELS as BASE,DETAIL as BASE_DETAIL,fitCamera,corners,center,project,W,H,FPS,DURATION,type V3,type Bounds,type CaseId} from './SpatialDirectorE397B';
export {corners,center,project,W,H,FPS,DURATION,type V3,type Bounds,type CaseId};
// General shot grammar: recognizable context -> explanatory detail -> comparison -> settled overview.
export const MODELS={...BASE,ship:{...BASE.ship,bounds:{min:[-2.85,-.60,-15],max:[2.5,4.55,15]} as Bounds,detail:{min:[-1.05,1.36,-4.85],max:[1.05,2.72,-2.65]} as Bounds},wind:{...BASE.wind,detail:{min:[.70,-.01,.16],max:[1.26,.48,.72]} as Bounds}};
export const DETAIL={...BASE_DETAIL,ship:{...BASE_DETAIL.ship,measure:[[0,2.20,-4.61],[0,2.20,-3.39]] as [V3,V3]}};
const mix=(a:number,b:number,t:number)=>a+(b-a)*t;
const mix3=(a:V3,b:V3,t:number)=>a.map((v,i)=>mix(v,b[i],t)) as V3;
export const shotGrammar=(t:number)=>({detailWeight:cruise((t-.65)/2.35)*(1-cruise((t-4.15)/3.25)),detailOpacity:cruise((t-2.8)/.45)*(1-cruise((t-4.05)/.45)),measureOpacity:cruise((t-7.55)/.65)});
export function shotAt(id:CaseId,t:number){
 const m=MODELS[id],g=shotGrammar(t),a=g.detailWeight,b=cruise((t-7.4)/4.2);
 const yaw=id==='ship'?mix(.24,.40,b):mix(.20,-.15,b);
 const elev=id==='ship'?mix(.68,.77,b):mix(.12,.18,b);
 const detail=fitCamera(m.detail,yaw,elev,.83),whole=fitCamera(m.bounds,yaw,elev,.92);
 const target=mix3(whole.target,detail.target,a),distance=mix(whole.distance,detail.distance,a);
 const dir=new Vector3(Math.sin(yaw)*Math.cos(elev),Math.sin(elev),Math.cos(yaw)*Math.cos(elev));
 const position=new Vector3(...target).addScaledVector(dir,distance).toArray() as V3;
 const camera=new PerspectiveCamera(36,W/H,.05,1000);camera.position.set(...position);camera.lookAt(...target);camera.updateMatrixWorld();camera.updateProjectionMatrix();
 return {camera,position,target,whole:a<.0001,phase:a>.999?'detail':'overview',measureOpacity:g.measureOpacity,detailOpacity:g.detailOpacity};
}
