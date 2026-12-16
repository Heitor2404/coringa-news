/** E410: shared square presentation of a reviewed divisible source surface.
 * The source viewport is inside the reviewed ROI, not the other way round.
 * No object or relational crop is authorized by this component.
 */
export type Surface={roi:number[];sha256:string;position:number[];height:number;travessia?:number[]};
export const SURFACE_STAGE=[0,120,1080,1200];
export const SURFACE_SLOTS={brand:[64,1216,550,1258],section:[64,1270,906,1318],subtitle:[64,1330,906,1480],source:[64,1520,906,1580]};
export function surfaceGeometry(s:Surface,dims:readonly number[],asset:string){
  if(s.height!==1080||!(/^[0-9a-f]{64}$/).test(s.sha256)||!asset.startsWith('film_editorial/'+s.sha256+'.')||
    dims.length!==2||!dims.every(v=>Number.isFinite(v)&&v>=600)||s.roi.length!==4||
    !s.roi.every(Number.isFinite)||s.position.length!==2||!s.position.every(v=>Number.isFinite(v)&&v>=0&&v<=1))return null;
  const [x,y,r,b]=s.roi,[w,h]=dims,scale=Math.max(1080/w,1080/h);
  if(!(0<=x&&x<r&&r<=1&&0<=y&&y<b&&b<=1)||scale>1.25+1e-8)return null;
  const vw=1080/(w*scale),vh=1080/(h*scale),left=(1-vw)*s.position[0],top=(1-vh)*s.position[1],eps=2e-6;
  if(s.travessia){
    // E413: reviewed evidence wider than the window, traversed end to end.
    // The union of all frames must contain the whole ROI at full height.
    const t=s.travessia;
    if(t.length!==2||!t.every(v=>Number.isFinite(v)&&v>=0&&v<=1)||w/h<=1.15||vh<1-eps||t[0]<=s.position[0])return null;
    if(left>x+eps||(1-vw)*t[0]+vw<r-eps)return null;
    return {stage:SURFACE_STAGE,slots:SURFACE_SLOTS,from:s.position,to:t,scale};
  }
  if(left<x-eps||top<y-eps||left+vw>r+eps||top+vh>b+eps)return null;
  // A small editorial camera translation across the same observed surface.
  // Start and end inside the intersection; no assertion of subject movement.
  const dx=Math.min(.05,Math.max(0,(r-x-vw)/4)),dy=Math.min(.05,Math.max(0,(b-y-vh)/4));
  const next=[vw>=1?0.5:Math.min(r-vw,Math.max(x,left+dx))/(1-vw),
    vh>=1?0.5:Math.min(b-vh,Math.max(y,top+dy))/(1-vh)];
  return {stage:SURFACE_STAGE,slots:SURFACE_SLOTS,from:s.position,to:next,scale};
}
