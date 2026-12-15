import assert from 'node:assert/strict';
import {solveMapLabels} from '../remotion/src/formatos/MapLabelLayoutE409.ts';
const safe={esq:72,topo:310,base:1450,dir_max:960,direita:[{de_y:800,ate_y:1100,x:850}]};
const pins=[{x:486,y:850},{x:319,y:600},{x:786,y:590},{x:920,y:880}];
const boxes=pins.map(p=>({x:p.x+30,y:p.y-28,w:270,h:56}));
const r=solveMapLabels(boxes,pins,safe);
assert.ok(r);assert.equal(r.length,4);
for(let i=0;i<r.length;i++){
 const a=r[i];
 assert.ok(a.x>=safe.esq&&a.y>=safe.topo&&a.x+a.w<=safe.dir_max&&a.y+a.h<=safe.base);
 if(a.y+56>800&&a.y<1100)assert.ok(a.x+a.w<=850);
 assert.ok(pins.every(p=>p.x<a.x-28||p.x>a.x+a.w+28||p.y<a.y-28||p.y>a.y+a.h+28));
 for(const b of r.slice(0,i))assert.ok(a.x+a.w+8<b.x||a.x-8>b.x+b.w||a.y+a.h+8<b.y||a.y-8>b.y+b.h);
}
assert.deepEqual(solveMapLabels(boxes,pins,safe),r);
assert.equal(solveMapLabels([{x:0,y:0,w:2000,h:56}],[pins[0]],safe),null);
console.log('E409 canonical map label solver: 4 labels, safe UI lane, determinism, impossible layout rejection PASS');
