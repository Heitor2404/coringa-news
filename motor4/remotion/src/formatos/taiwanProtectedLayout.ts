/** E403: Typography lanes are independent of the source viewport.
 * Never move or obscure an observed protected region to fit the brand.
 * Geometry is a private candidate, not platform or editorial approval.
 */
type Rect=readonly number[];
export type TaiwanSlots={brand:Rect;section:Rect;subtitle:Rect;source:Rect};
const intersects=(a:Rect,b:Rect)=>a[0]<b[2]&&a[2]>b[0]&&a[1]<b[3]&&a[3]>b[1];
export function protectedTaiwanSlots(protectedBoxes:readonly Rect[],credit:boolean):TaiwanSlots|null{
  if(protectedBoxes.some(b=>b.length!==4||!b.every(Number.isFinite)||b[0]>=b[2]||b[1]>=b[3]))return null;
  const head={brand:[64,300,690,356],section:[64,370,1008,440]};
  const lanes=[{subtitle:[64,1190,906,1340],source:[64,1350,906,1438]},
    {subtitle:[64,1360,906,1510],source:[64,1520,906,1580]},
    {subtitle:[64,1100,906,1250],source:[64,1260,906,1348]}];
  for(const lane of lanes){
    const slots={...head,...lane};
    const rects=[slots.brand,[slots.brand[0],slots.brand[3]+4,slots.brand[0]+140,slots.brand[3]+9],slots.section,slots.subtitle,...(credit?[slots.source]:[])];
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
/** Place captions relative to actual displayed media, never relative to an
 * empty padded canvas. Preserve the Taiwan header and 150px caption lane.
 * Prefer the adjacent black area when it fits; otherwise consider a safe
 * overlay ONLY for explicitly observed critical regions. No media shrink. */
export function adaptiveTaiwanCaption(media:Rect,protectedBoxes:readonly Rect[],slots:TaiwanSlots,credit:boolean,allowObservedOverlay=false):TaiwanSlots{
  if(!goodRect(media)||!protectedBoxes.every(goodRect)||!Object.values(slots).every(goodRect))return slots;
  const height=slots.subtitle[3]-slots.subtitle[1],left=slots.subtitle[0],right=slots.subtitle[2];
  const creditHeight=slots.source[3]-slots.source[1];
  const header=[slots.brand,slots.section,[slots.brand[0],slots.brand[3]+4,slots.brand[0]+140,slots.brand[3]+9]];
  const tryAt=(top:number,overlay:boolean)=>{
    const subtitle=[left,top,right,top+height],source=[slots.source[0],top+height+10,slots.source[2],top+height+10+creditHeight];
    if(!goodRect(subtitle)||subtitle[3]>1510||subtitle[1]<450||(credit&&(!goodRect(source)||source[3]>1580)))return null;
    const boxes=[subtitle,...(credit?[source]:[])];
    if(boxes.some(b=>[...header,...protectedBoxes].some(q=>intersects(b,q))))return null;
    if(!overlay&&boxes.some(b=>intersects(b,media)))return null;
    if(overlay&&(!allowObservedOverlay||!protectedBoxes.length||!contains(media,subtitle)))return null;
    return {...slots,subtitle,source};
  };
  // 36 logical pixels is an initial gap, not a new identity or crop rule.
  // Prefer a stable, adjacent lane instead of overlaying content unnecessarily.
  const adjacent=tryAt(Math.ceil(media[3]+36),false);
  if(adjacent)return adjacent;
  if(allowObservedOverlay&&protectedBoxes.length){
    for(const top of [Math.min(1510-height,Math.floor(media[3]-36-height)),1190,1100]){
      const overlay=tryAt(top,true);if(overlay)return overlay;
    }
  }
  return slots;
}
export function maximumIntegralStage(dims:Rect,credit:boolean,adaptiveCaption=false):{stage:Rect;media:Rect;slots:TaiwanSlots}|null{
  if(dims.length!==2||!dims.every(v=>Number.isFinite(v)&&v>0)||dims[0]<dims[1])return null;
  const scale=Math.min(1080/dims[0],898/dims[1]),w=dims[0]*scale,h=dims[1]*scale;
  const media=[(1080-w)/2,450,(1080+w)/2,450+h];
  const slots=protectedTaiwanSlots([media],credit);
  return slots?{stage:media,media,slots:adaptiveCaption?adaptiveTaiwanCaption(media,[media],slots,credit):slots}:null;
}
export const MAX_CHART_RECT=[36,450,1044,1248] as const;
export function maximumChartLayout(dims:Rect){
  const context=maximumIntegralStage(dims,false);
  if(!context)return null;
  const slots=protectedTaiwanSlots([context.media,MAX_CHART_RECT],false);
  return slots?{context:context.media,chart:MAX_CHART_RECT,slots}:null;
}


/** E405 corrective A/B. Only compare already observed viewports, using the
 * same projection as the renderer. No unknown ROI becomes a crop license.
 * Coordinates are 1080x1920 logical pixels; UI review remains pending. */
const area=(r:Rect)=>(r[2]-r[0])*(r[3]-r[1]);
const goodRect=(r:Rect)=>r.length===4&&r.every(Number.isFinite)&&r[0]>=0&&r[1]>=0&&r[2]<=1080&&r[3]<=1920&&r[0]<r[2]&&r[1]<r[3];
const contains=(outer:Rect,inner:Rect)=>inner[0]>=outer[0]&&inner[1]>=outer[1]&&inner[2]<=outer[2]&&inner[3]<=outer[3];
export function maximumObservedViewport(height:number,baseline:Rect,project:(stage:Rect)=>Rect[]|null,credit:boolean,hasSection:boolean,cinema=false){
  if(![1080,1350,1920].includes(height)||!goodRect(baseline)||1080*height<area(baseline)-.01)return null;
  const out:{stage:Rect;protected:Rect[];slots:TaiwanSlots;score:number}[]=[];
  const center=(1920-height)/2;
  const offsets=[0,-30,30,-60,60,-90,90,-120,120,-150,150,-180,180];
  for(const offset of offsets){
    const y=center+offset,stage=[0,y,1080,y+height];
    if(!goodRect(stage))continue;
    const boxes=project(stage);
    if(!boxes?.length||!boxes.every(b=>goodRect(b)&&contains(stage,b)))continue;
    // E408: try the same identity in several safe lanes, not a smaller
    // viewport merely because a fixed text position collides with the ROI.
    const heads=[{brand:[64,300,906,374],section:[64,388,1008,447]},
      {brand:[64,300,690,356],section:[64,370,1008,440]},
      {brand:[64,900,906,974],section:[64,988,1008,1047]}];
    const compactHeads=cinema?[{brand:[64,300,550,342],section:[64,352,906,414]},...heads]:heads;
    const subs=cinema?[[64,1260,906,1410],[64,1190,906,1340],[64,1360,906,1510],[64,1100,906,1250],[64,480,906,630]]:[[64,1190,906,1340],[64,1360,906,1510],[64,1100,906,1250],[64,480,906,630]];
    for(const {brand,section} of compactHeads)for(const sub of subs){
      const slots={brand,section,subtitle:sub,source:[64,1520,906,1580]};
      const reserved=[brand,[brand[0],brand[3]+4,brand[0]+140,brand[3]+9],...(hasSection?[section]:[]),sub,...(credit?[slots.source]:[])];
      if(reserved.every(goodRect)&&reserved.every(r=>boxes.every(b=>!intersects(r,b)))&&reserved.every((r,i)=>reserved.slice(i+1).every(b=>!intersects(r,b)))){
        out.push({stage,protected:boxes,slots,score:Math.abs(y+height/2-930)});break;
      }
    }
  }
  out.sort((a,b)=>a.score-b.score);
  return out[0]??null;
}

/** B: a quantitative overlay must have enough readable space and cannot
 * cover unknown/fully protected evidence. Prefer within verified pixels,
 * otherwise an adjacent compact callout. Never shrink the base media. */
export function contextualFactSlot(media:Rect,protectedBoxes:readonly Rect[],slots:TaiwanSlots,observed:boolean,credit:boolean,hasSection=true){
  if(!goodRect(media)||protectedBoxes.some(b=>!goodRect(b))||!Object.values(slots).every(goodRect))return null;
  const reserved=[slots.brand,[slots.brand[0],slots.brand[3]+4,slots.brand[0]+140,slots.brand[3]+9],...(hasSection?[slots.section]:[]),slots.subtitle,...(credit?[slots.source]:[])];
  const blockers=observed&&protectedBoxes.length?protectedBoxes:[media];
  // Compact single-value/range, not a full timeline or chart squeezed small.
  const width=420,height=180;
  const candidates:{rect:Rect;mode:'OVER_MEDIA'|'ADJACENT';score:number}[]=[];
  for(let y=450;y+height<=1510;y+=15)for(let x=36;x+width<=1044;x+=36){
    const rect=[x,y,x+width,y+height];
    if([...reserved,...blockers].some(b=>intersects(rect,b)))continue;
    const inside=contains(media,rect),outside=!intersects(media,rect);
    if(!inside&&!outside)continue;
    if(inside&&(!observed||!protectedBoxes.length))continue;
    candidates.push({rect,mode:inside?'OVER_MEDIA':'ADJACENT',score:(inside?0:10000)+Math.abs(y+height/2-(media[1]+media[3])/2)+Math.abs(x+width/2-800)*.1});
  }
  candidates.sort((a,b)=>a.score-b.score);
  return candidates[0]??null;
}


/** Shared E407 typography solver: maximize hierarchy and bring the caption
 * to the real edge, without reducing media or moving a reviewed camera.
 * Only known safe rectangles are eligible; unknown/collision cases keep
 * the previous composition. A fixed footer is preferable to floating credits.
 * These are private candidate lanes, not platform-safe certification. */
export function unifiedTaiwanSlots(media:Rect,protectedBoxes:readonly Rect[],base:TaiwanSlots,credit:boolean,hasSection=true,allowOverlay=false):TaiwanSlots{
  if(!goodRect(media)||!protectedBoxes.every(goodRect)||!Object.values(base).every(goodRect))return base;
  const blockers=protectedBoxes.length?protectedBoxes:[media];
  const underline=(r:Rect)=>[r[0],r[3]+4,r[0]+140,r[3]+9];
  const heads=[
    {brand:[64,300,906,376],section:[64,390,1008,447]},
    {brand:[64,300,906,365],section:[64,380,1008,447]},
    {brand:base.brand,section:base.section}
  ];
  const height=150, left=64,right=906;
  const adjacent=Math.ceil(media[3]+12);
  const tops=[adjacent,Math.min(1360,Math.floor(media[3]-height-12)),1190,1100,1360,base.subtitle[1]];
  const candidates:{slots:TaiwanSlots;score:number}[]=[];
  for(const head of heads)for(const top of [...new Set(tops)]){
    const subtitle=[left,top,right,top+height];
    if(top<450||subtitle[3]>1510||!goodRect(subtitle))continue;
    const source=[64,1520,906,1580];
    const slots={...head,subtitle,source};
    const used=[head.brand,underline(head.brand),...(hasSection?[head.section]:[]),subtitle,...(credit?[source]:[])];
    if(used.some(r=>!goodRect(r)||blockers.some(b=>intersects(r,b)))||used.some((r,i)=>used.slice(i+1).some(q=>intersects(r,q))))continue;
    if(intersects(subtitle,media)&&(!allowOverlay||!protectedBoxes.length))continue;
    if(credit&&intersects(source,media)&&(!allowOverlay||!protectedBoxes.length))continue;
    const headHeight=head.brand[3]-head.brand[1];
    const gap=intersects(subtitle,media)?8:Math.abs(subtitle[1]-media[3]);
    // Keep a large brand, then minimize the separation of text and media.
    candidates.push({slots,score:-headHeight*15+gap+(intersects(subtitle,media)?20:0)});
  }
  candidates.sort((a,b)=>a.score-b.score);
  return candidates[0]?.slots??base;
}
