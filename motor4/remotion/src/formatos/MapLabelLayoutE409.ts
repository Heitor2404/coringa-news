// E409: solve all visible map label rectangles together, including safe-lane
// constraints, instead of clamping a layout AFTER collision resolution.
export type Rect = {x:number;y:number;w:number;h:number};
export type Pin = {x:number;y:number};
export type Safe = {esq:number;topo:number;base:number;dir_max:number;direita:{de_y:number;ate_y:number;x:number}[]};
const intersects=(a:Rect,b:Rect,pad=8)=>!(a.x+a.w+pad<b.x||a.x-pad>b.x+b.w||a.y+a.h+pad<b.y||a.y-pad>b.y+b.h);
export function solveMapLabels(boxes:Rect[],pins:Pin[],safe:Safe):Rect[]|null{
  if(boxes.length!==pins.length||boxes.length>12)return null;
  const opts=boxes.map((box,i)=>{
    const p=pins[i], all:{rect:Rect;cost:number}[]=[];
    const right=(y:number)=>Math.min(safe.dir_max,...safe.direita.filter(d=>y+box.h>d.de_y&&y<d.ate_y).map(d=>d.x));
    for(const dy of [0,-56,56,-100,100,-150,150,-210,210]){
      const y=Math.max(safe.topo,Math.min(safe.base-box.h,Math.round(p.y-box.h/2+dy)));
      const r=right(y);
      for(const x0 of [p.x+34,p.x-box.w-34,p.x-box.w/2,box.x]){
        const x=Math.max(safe.esq,Math.min(r-box.w,Math.round(x0)));
        const rect={...box,x,y};
        if(x+box.w>r||y+box.h>safe.base||pins.some(q=>q.x>=x-28&&q.x<=x+box.w+28&&q.y>=y-28&&q.y<=y+box.h+28))continue;
        const dx=Math.max(x-p.x,0,p.x-(x+box.w)),dd=Math.max(y-p.y,0,p.y-(y+box.h));
        all.push({rect,cost:Math.hypot(dx,dd)+Math.abs(dy)*.15});
      }
    }
    return all.sort((a,b)=>a.cost-b.cost||a.rect.y-b.rect.y||a.rect.x-b.rect.x).filter((a,j,v)=>v.findIndex(b=>a.rect.x===b.rect.x&&a.rect.y===b.rect.y)===j);
  });
  const order=opts.map((_,i)=>i).sort((a,b)=>opts[a].length-opts[b].length||a-b);
  const selected=new Map<number,Rect>();let attempts=0;
  const search=(k:number):boolean=>{
    if(k===order.length)return true;
    if(++attempts>20000)return false;
    const i=order[k];
    for(const {rect} of opts[i]){
      if([...selected.values()].some(q=>intersects(q,rect)))continue;
      selected.set(i,rect);if(search(k+1))return true;selected.delete(i);
    }
    return false;
  };
  return search(0)?boxes.map((_,i)=>selected.get(i)!):null;
}
