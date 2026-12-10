/** Shared reviewed focus camera. No source distortion or unreviewed crop.
 *  Use available vertical space during detail, retain integral context otherwise. */
export function focusViewport(rect:readonly number[],essential:readonly number[],zoom:number,p:number){
  const [x,y,r,b]=rect,w=r-x,h=b-y;
  const [l,t,rr,bb]=essential;
  const maxHeight=Math.min(1320-y,h*1.55);
  const maxZoom=Math.min(zoom,.86/(rr-l),maxHeight/h*.86/(bb-t));
  const z=1+(Math.max(1,maxZoom)-1)*p;
  const height=Math.min(h*z,h+(maxHeight-h)*p);
  const cw=w/z,ch=height/z;
  const ox=Math.max(0,Math.min(w-cw,(l+rr)*w/2-cw/2));
  const oy=Math.max(0,Math.min(h-ch,(t+bb)*h/2-ch/2));
  return {x,y,w,h:height,z,ox,oy,stage:[x,y,r,y+height]};
}
