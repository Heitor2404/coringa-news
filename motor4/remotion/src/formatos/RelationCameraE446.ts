// E446: a stable label relative to a source-bound point. No arbitrary leader,
// no per-frame collision-solver direction switching, no route or perspective.
export type Side = 'above'|'below'|'left'|'right';
export type RelationRequest = {schema:string;mode:string;publish:false;names:string[];sides:Record<string,Side>;duration:number};
export type LabelBox = {x:number;y:number;w:number;h:number};
export function relationBox(name:string,p:{x:number;y:number},side:Side):LabelBox{
  const w=Math.max(108,Array.from(name.toUpperCase()).length*27+24),h=48,g=28;
  if(side==='above')return {x:p.x-w/2,y:p.y-g-h,w,h};
  if(side==='below')return {x:p.x-w/2,y:p.y+g,w,h};
  if(side==='left')return {x:p.x-g-w,y:p.y-h/2,w,h};
  if(side==='right')return {x:p.x+g,y:p.y-h/2,w,h};
  throw Error('E446-RELATION-LABEL-SIDE');
}
