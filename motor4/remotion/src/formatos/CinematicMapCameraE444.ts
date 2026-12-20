/** Camera-only motion. All vectors/labels remain projected by MapLibre; no
 * route, distance, terrain, perspective-dependent scale or geography inferred.
 */
export type CinematicRequest={
  schema:'coringa.cartography.camera.e444.v1';start:number;duration:number;
  pitch:number;bearing:number;names:string[];scope:'CAMERA_STYLE_NOT_TRAJECTORY';
  publication:false;fallback:'PLANAR_IF_ANY_FRAME_INVALID';
};
export type XY={x:number;y:number};
type LngLat={lng:number;lat:number};
type RasterFootprint={cantos:[number,number][];de?:number|null;ate?:number|null};
type MapProjection={
  project:(coordinate:[number,number])=>XY;
  unproject:(point:[number,number])=>LngLat;
};
const clamp01=(v:number)=>Math.max(0,Math.min(1,v));
const smoother=(v:number)=>{const x=clamp01(v);return x*x*x*(x*(x*6-15)+10);};
export function cameraAngles(q:CinematicRequest,t:number,strength:number){
  // Flat first/last frame, no angular discontinuity at editorial cuts.
  const u=(t-q.start)/q.duration;
  const a=smoother((u-.10)/.38)*smoother((.96-u)/.40)*strength;
  return {pitch:q.pitch*a,bearing:q.bearing*a};
}
export function validRequest(q:CinematicRequest){
  return q.schema==='coringa.cartography.camera.e444.v1'&&q.scope==='CAMERA_STYLE_NOT_TRAJECTORY'
   &&q.publication===false&&q.fallback==='PLANAR_IF_ANY_FRAME_INVALID'
   &&Number.isFinite(q.start)&&q.start===0&&Number.isFinite(q.duration)&&q.duration>=3.5&&q.duration<=8
   &&Number.isFinite(q.pitch)&&q.pitch>0&&q.pitch<=18&&Number.isFinite(q.bearing)&&Math.abs(q.bearing)<=12
   &&q.names.length===2&&q.names.every(n=>typeof n==='string'&&n.length>0)&&q.names[0]!==q.names[1];
}
export function wrapNear(lon:number,center:number){return lon+360*Math.round((center-lon)/360);}
// Props contain verified axis-aligned Mercator raster subdivisions. Guard
// rendered camera against leaving a visible source footprint, incl. Pacific wrap.
export function rasterCovers(p:LngLat,rasters:RasterFootprint[],zoom:number){
  return Number.isFinite(p.lng)&&Number.isFinite(p.lat)&&rasters.some(r=>{
    if(r.cantos.length!==4||r.cantos.some(c=>c.length!==2||!c.every(Number.isFinite)))return false;
    if(r.de!=null&&clamp01((zoom-(r.de-.5))/.8)<.98)return false;
    if(r.ate!=null&&clamp01(((r.ate+.3)-zoom)/.8)<.98)return false;
    const xs=r.cantos.map(c=>c[0]),ys=r.cantos.map(c=>c[1]);
    const west=Math.min(...xs),east=Math.max(...xs);
    if(east-west>180.00001)return false;
    const lon=wrapNear(p.lng,(west+east)/2);
    return lon>=west-1e-6&&lon<=east+1e-6&&p.lat>=Math.min(...ys)-1e-6&&p.lat<=Math.max(...ys)+1e-6;
  });
}
export function viewportCovered(map:MapProjection,rasters:RasterFootprint[],zoom:number,w:number,h:number){
  if(zoom>=6.5)return false; // the existing planar scale bar must remain truthful
  // Planar perspective over Mercator has a quadrilateral ground footprint.
  // Its axis-aligned bounds are conservative. Partition those bounds at every
  // verified raster edge and demand coverage of each cell (no sampling holes).
  const center=map.unproject([w/2,h/2]);
  const corners=[[0,0],[w,0],[w,h],[0,h]].map(([x,y])=>map.unproject([x,y]));
  if(!Number.isFinite(center.lng)||corners.some(c=>!Number.isFinite(c.lng)||!Number.isFinite(c.lat)))return false;
  const xs=corners.map(c=>wrapNear(c.lng,center.lng)),ys=corners.map(c=>c.lat);
  const west=Math.min(...xs),east=Math.max(...xs),south=Math.min(...ys),north=Math.max(...ys);
  if(east-west>=180||south>=north)return false; // ambiguous wrapping
  const xcuts=[west,east],ycuts=[south,north];
  for(const r of rasters){
    for(const [lng,lat] of r.cantos){
      const x=wrapNear(lng,center.lng);
      if(x>west&&x<east)xcuts.push(x);
      if(lat>south&&lat<north)ycuts.push(lat);
    }
  }
  const intervals=(values:number[])=>[...new Set(values)].sort((a,b)=>a-b).flatMap((v,i,a)=>i+1<a.length?[(v+a[i+1])/2]:[]);
  for(const lng of intervals(xcuts))for(const lat of intervals(ycuts)){
    if(!rasterCovers({lng,lat},rasters,zoom))return false;
  }
  return corners.every(p=>rasterCovers(p,rasters,zoom));
}
export function selectStrength(frames:number,check:(strength:number,frame:number)=>boolean){
  for(const strength of [1,.65,.35]){
    let ok=true;
    for(let f=0;f<frames;f++)if(!check(strength,f)){ok=false;break;}
    if(ok)return strength;
  }
  return 0;
}
export function projectedBounds(corners:XY[]){
  if(!corners.length||corners.some(p=>!Number.isFinite(p.x)||!Number.isFinite(p.y)))return null;
  const x=Math.min(...corners.map(p=>p.x)),y=Math.min(...corners.map(p=>p.y));
  const right=Math.max(...corners.map(p=>p.x)),bottom=Math.max(...corners.map(p=>p.y));
  return{x,y,w:right-x,h:bottom-y};
}
