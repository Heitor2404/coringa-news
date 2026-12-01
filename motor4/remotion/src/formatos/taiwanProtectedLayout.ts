/** E403: Typography lanes are independent of the source viewport.
 * Never move or obscure an observed protected region to fit the brand.
 * Geometry is a private candidate, not platform or editorial approval.
 */
type Rect=readonly number[];
export type TaiwanSlots={brand:Rect;section:Rect;subtitle:Rect;source:Rect};
const intersects=(a:Rect,b:Rect)=>a[0]<b[2]&&a[2]>b[0]&&a[1]<b[3]&&a[3]>b[1];
export function protectedTaiwanSlots(protectedBoxes:readonly Rect[],credit:boolean):TaiwanSlots|null{
  if(protectedBoxes.some(b=>b.length!==4||!b.every(Number.isFinite)||b[0]>=b[2]||b[1]>=b[3]))return null;
  const head={brand:[64,300,520,342],section:[64,370,1008,440]};
  const lanes=[{subtitle:[64,1190,906,1340],source:[64,1350,906,1438]},
    {subtitle:[64,1360,906,1510],source:[64,1520,906,1580]},
    {subtitle:[64,1100,906,1250],source:[64,1260,906,1348]}];
  for(const lane of lanes){
    const slots={...head,...lane};
    const rects=[slots.brand,[64,346,204,351],slots.section,slots.subtitle,...(credit?[slots.source]:[])];
    if(rects.every(r=>protectedBoxes.every(b=>!intersects(r,b)))&&rects.every((r,i)=>rects.slice(i+1).every(b=>!intersects(r,b))))return slots;
  }
  return null;
}
export function denseReferenceStage(dims:Rect):{stage:Rect;media:Rect;slots:TaiwanSlots}|null{
  if(dims.length!==2||!dims.every(v=>Number.isFinite(v)&&v>0))return null;
  // Only for explicitly protected dense reference pages; never ordinary media.
  const stage=[0,450,1080,1348],scale=Math.min(1080/dims[0],898/dims[1]);
  const w=dims[0]*scale,h=dims[1]*scale;
  const media=[(1080-w)/2,899-h/2,(1080+w)/2,899+h/2];
  const slots=protectedTaiwanSlots([media],true);
  return slots?{stage,media,slots}:null;
}

/** E405: maximize complete original within the Taiwan header and the latest
 * reserved caption lane. No crop, no distortion; portrait real media uses
 * its existing full-canvas route, not this constrained landscape stage. */
export function maximumIntegralStage(dims:Rect,credit:boolean):{stage:Rect;media:Rect;slots:TaiwanSlots}|null{
  if(dims.length!==2||!dims.every(v=>Number.isFinite(v)&&v>0)||dims[0]<dims[1])return null;
  const scale=Math.min(1080/dims[0],898/dims[1]),w=dims[0]*scale,h=dims[1]*scale;
  const media=[(1080-w)/2,450,(1080+w)/2,450+h];
  const slots=protectedTaiwanSlots([media],credit);
  return slots?{stage:media,media,slots}:null;
}
export const MAX_CHART_RECT=[36,450,1044,1248] as const;
export function maximumChartLayout(dims:Rect){
  const context=maximumIntegralStage(dims,false);
  if(!context)return null;
  const slots=protectedTaiwanSlots([context.media,MAX_CHART_RECT],false);
  return slots?{context:context.media,chart:MAX_CHART_RECT,slots}:null;
}
