import {Object3D,Quaternion,Vector3} from 'three';
import {exactPart} from './SpatialGrammarE397F';
export type Segment={start:number;end:number;from:number;to:number;axis:[number,number,number];min:number;max:number;max_rate:number};
export type Track={part:string;channel:'rotation'|'translation';segments:Segment[]};
export type Timeline={schema:string;asset_sha256:string;duration:number;tracks:Track[];publish:false};
type Bound={part:Object3D;channel:Track['channel'];segments:Segment[];position:Vector3;quaternion:Quaternion;axis:Vector3};
export function bindTimeline(root:Object3D,plan:Timeline,assetSha:string):Bound[]{
 if(plan.schema!=='coringa.spatial.timeline.v1'||plan.publish!==false||plan.asset_sha256!==assetSha||!/^[a-f0-9]{64}$/.test(assetSha)||!Number.isFinite(plan.duration)||plan.duration<=0)throw Error('SPATIAL-CONTRACT');
 const seen=new Set<string>();return plan.tracks.map(track=>{
  if(!['rotation','translation'].includes(track.channel)||!track.segments.length)throw Error('SPATIAL-CHANNEL');
  const key=track.part+'|'+track.channel;if(seen.has(key))throw Error('SPATIAL-DUPLICATE');seen.add(key);
  const part=exactPart(root,track.part);if(!part.parent)throw Error('SPATIAL-PARENT');
  const axis=new Vector3(...track.segments[0].axis);if(Math.abs(axis.length()-1)>1e-5||!Number.isFinite(axis.length()))throw Error('SPATIAL-AXIS');
  let end=0,value=0;
  for(const s of track.segments){
   if(![s.start,s.end,s.from,s.to,s.min,s.max,s.max_rate,...s.axis].every(Number.isFinite)||s.start<end-1e-8||s.end<=s.start||s.end>plan.duration+1e-8||Math.abs(s.from-value)>1e-8||s.min>0||s.max<0||s.min>=s.max||s.from<s.min||s.from>s.max||s.to<s.min||s.to>s.max||s.max_rate<=0||Math.abs(s.to-s.from)/(s.end-s.start)>s.max_rate+1e-8||new Vector3(...s.axis).distanceTo(axis)>1e-8)throw Error('SPATIAL-SEGMENT');
   end=s.end;value=s.to;
  }
  return {part,channel:track.channel,segments:track.segments,position:part.position.clone(),quaternion:part.quaternion.clone(),axis};
 });
}
export function poseAt(bound:Bound[],time:number){
 if(!Number.isFinite(time)||time<0)throw Error('SPATIAL-TIME');
 for(const b of bound){
  let v=0;
  for(const s of b.segments){if(time<s.start)break;if(time>=s.end){v=s.to;continue;}v=s.from+(s.to-s.from)*(time-s.start)/(s.end-s.start);break;}
  if(b.channel==='translation')b.part.position.copy(b.position).addScaledVector(b.axis,v);
  else b.part.quaternion.copy(new Quaternion().setFromAxisAngle(b.axis,v).multiply(b.quaternion));
 }
}
