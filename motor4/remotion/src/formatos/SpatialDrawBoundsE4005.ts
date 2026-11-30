import {Box3,BufferGeometry,Mesh,Object3D,Vector3} from 'three';
const cache=new WeakMap<BufferGeometry,Box3>();
// A GLB primitive can share a position accessor with other primitives. Its index
// stream, not every vertex in that accessor, determines the rendered bounds.
export function localDrawBounds(g:BufferGeometry):Box3{
 const prior=cache.get(g);if(prior)return prior.clone();
 const a=g.getAttribute('position'),index=g.getIndex(),b=new Box3();
 if(!a)throw Error('DRAW_BOUNDS_POSITION');
 const total=index?index.count:a.count,lo=Math.max(0,g.drawRange.start),hi=Math.min(total,lo+g.drawRange.count);
 if(!Number.isInteger(lo)||!Number.isInteger(hi)||hi<=lo)throw Error('DRAW_BOUNDS_RANGE');
 const p=new Vector3();
 for(let i=lo;i<hi;i++){const k=index?index.getX(i):i;if(!Number.isInteger(k)||k<0||k>=a.count)throw Error('DRAW_BOUNDS_INDEX');p.set(a.getX(k),a.getY(k),a.getZ(k));if(![p.x,p.y,p.z].every(Number.isFinite))throw Error('DRAW_BOUNDS_NONFINITE');b.expandByPoint(p);}
 cache.set(g,b.clone());return b;
}
export function drawBounds(root:Object3D):Box3{
 const b=new Box3();root.traverse(o=>{if(o instanceof Mesh){
  if((o as any).isSkinnedMesh||(o as any).isInstancedMesh||o.morphTargetInfluences?.some(x=>x!==0))throw Error('DRAW_BOUNDS_DEFORMATION_UNSUPPORTED');
  b.union(localDrawBounds(o.geometry).applyMatrix4(o.matrixWorld));
 }});
 if(b.isEmpty())throw Error('DRAW_BOUNDS_EMPTY');return b;
}
