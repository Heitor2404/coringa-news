import type {TaiwanSlots} from './taiwanProtectedLayout';
// No caption when there is no audio; no inferred ROI. Full source and credit.
export function silentIntegralLayoutE411(dims:readonly number[],opening:boolean):{stage:number[];slots:TaiwanSlots}|null{
  if(dims.length!==2||!dims.every(v=>Number.isFinite(v)&&v>0)||dims[0]<dims[1])return null;
  const top=opening?450:180, bottom=1480;
  const scale=Math.min(1080/dims[0],(bottom-top)/dims[1]);
  const w=dims[0]*scale,h=dims[1]*scale;
  const center=Math.max(top+h/2,Math.min(960,bottom-h/2));
  const stage=[(1080-w)/2,center-h/2,(1080+w)/2,center+h/2];
  const slots={brand:[64,300,690,356],section:[64,370,1008,440],subtitle:[64,1350,906,1490],source:[64,1520,906,1580]};
  if(stage[1]<top-.001||stage[3]>bottom+.001)return null;
  return {stage,slots};
}
