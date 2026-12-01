/** Private quantitative presentation timing. Progress reveals known data, never interpolates facts. */
export const clamp01=(x:number)=>Math.max(0,Math.min(1,x));
export const chartEase=(p:number,at:number,len:number)=>{const x=clamp01((p-at)/len);return x*x*(3-2*x);};
export function chartPresentation(elapsed:number,remaining:number){
  if(!Number.isFinite(elapsed)||!Number.isFinite(remaining)||remaining<1.4)throw Error('E405-CHART-PRESENTATION-TIME');
  const transition=.24;
  const fade=chartEase(elapsed,0,transition);
  const duration=Math.max(.5,remaining-.35-transition);
  return {fade,contextOpacity:elapsed<transition?1:0,progress:clamp01((elapsed-transition)/duration)};
}
