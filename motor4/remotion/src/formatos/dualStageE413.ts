/** E413: full technical frame on top, synchronous reviewed detail below.
 * Nothing is cropped away: the overview always shows the complete source. */
import {SURFACE_STAGE} from './surfacePresentationE410';
export type Dual={sha256:string;janela:number[];topo_px:number;detalhe_px:number};
export function dualGeometry(d:Dual,dims:readonly number[],asset:string){
  const [w,h]=dims,[L,T,R,B]=SURFACE_STAGE,W=R-L,j=d.janela;
  if(!(/^[0-9a-f]{64}$/).test(d.sha256)||!asset.startsWith('film_editorial/'+d.sha256+'.')||!(w>h&&h>=600)||j.length!==4||
    !j.every(v=>Number.isFinite(v)&&v>=0&&v<=1)||j[0]>=j[2]||j[1]>=j[3]||d.topo_px!==Math.round(W*h/w)||d.detalhe_px<380||d.topo_px+6+d.detalhe_px!==B-T)return null;
  const scale=W/((j[2]-j[0])*w);
  if(scale>1.2501||Math.abs(d.detalhe_px/((j[3]-j[1])*h)-scale)>.01)return null;
  const top=T+d.topo_px+6;
  return {overview:[L,T,R,T+d.topo_px],detail:[L,top,R,B],
    mark:[L+j[0]*W,T+j[1]*d.topo_px,L+j[2]*W,T+j[3]*d.topo_px],
    detailSource:[-j[0]*w*scale,-j[1]*h*scale,w*scale,h*scale]};
}
