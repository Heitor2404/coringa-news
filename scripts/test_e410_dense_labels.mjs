import assert from 'node:assert/strict';
import {solveMapLabels} from '../motor4/remotion/src/formatos/MapLabelLayoutE409.ts';
// A tall label lane, clustered points, and long labels. Nearby slots alone
// cannot place all labels without covering pins. The full lane can.
const safe={esq:150,topo:400,base:1420,dir_max:770,direita:[]};
const pins=[{x:450,y:800},{x:450,y:870},{x:450,y:940},{x:450,y:1010}];
const boxes=pins.map(p=>({x:p.x+30,y:p.y-28,w:580,h:56}));
const q=solveMapLabels(boxes,pins,safe);
assert(q,'expanded safe lane must solve a dense cluster');
for(const [i,r] of q.entries()){
  assert(r.x>=safe.esq&&r.x+r.w<=safe.dir_max&&r.y>=safe.topo&&r.y+r.h<=safe.base);
  assert(!pins.some(p=>p.x>=r.x-28&&p.x<=r.x+r.w+28&&p.y>=r.y-28&&p.y<=r.y+r.h+28));
  assert(q.every((b,j)=>i===j||r.x+r.w+8<b.x||r.x-8>b.x+b.w||r.y+r.h+8<b.y||r.y-8>b.y+b.h));
}
assert.equal(solveMapLabels([{x:0,y:0,w:1000,h:56}],[pins[0]],safe),null);
console.log('E410 LABELS: all labels and pins clear; impossible geometry still refused');
