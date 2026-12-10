const {test}=require('node:test');const assert=require('node:assert/strict');
const {focusViewport}=require('/tmp/e407-focus/focusViewportE407.js');
test('integral context and expanded uniform focus protect essential region',()=>{
 const r=[0,456,1080,1062],e=[.20,.22,.66,.74];
 assert.deepEqual(focusViewport(r,e,1.78,0).stage,r);
 const b=focusViewport(r,e,1.78,1);assert.ok(b.h>606&&b.stage[3]<=1320.00001);
 for(let i=0;i<=100;i++){
  const c=focusViewport(r,e,1.78,i/100);
  assert.ok((e[0]*1080-c.ox)*c.z>=-1e-6&&(e[2]*1080-c.ox)*c.z<=1080+1e-6);
  assert.ok((e[1]*606-c.oy)*c.z>=-1e-6&&(e[3]*606-c.oy)*c.z<=c.h+1e-6);
 }
});
test('full protected source cannot be cropped',()=>{
 const r=[0,456,1080,1062],c=focusViewport(r,[0,0,1,1],1.9,1);
 assert.deepEqual(c.stage,r);assert.equal(c.z,1);
});
