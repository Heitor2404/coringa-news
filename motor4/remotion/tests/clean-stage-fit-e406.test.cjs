const test=require('node:test');
const assert=require('node:assert/strict');
const C=require('/tmp/e406-art/SceneGraphCoreE201.js');
const state=(t,x,y,angle=0)=>({t,x,y,scale:1,angle,opacity:1,sx:1,sy:1,sat:1,draw:1,tint:0});
const actor=(id,size,states,label)=>({id,view:[0,0,100,100],size,states,layer:'essencial',shapes:[{d:'M0 0 L100 0 L100 100 Z',fill:'#ffffff'}],origem:'fixture',label});
const graph=actors=>({actors,camera:[{t:0,x:540,y:980,zoom:1},{t:4,x:540,y:980,zoom:1}]});
function verify(f){
  const [l,t,r,b]=f.bounds,[a,c,d,e]=f.target;
  assert.ok(l*f.scale+f.x>=a-1e-6&&r*f.scale+f.x<=d+1e-6);
  assert.ok(t*f.scale+f.y>=c-1e-6&&b*f.scale+f.y<=e+1e-6);
}
test('small actor gains space without changing timing or shape',()=>{
  const g=graph([actor('a',160,[state(0,540,980),state(4,640,980)],'Agente')]);
  const original=JSON.stringify(g),f=C.cleanStageFit(g,120);
  assert.ok(f.scale>.92);verify(f);assert.equal(JSON.stringify(g),original);
  assert.deepEqual(C.cleanStageFit(g,120),f);
});
test('wide multi-actor action preserves entire visible envelope and labels',()=>{
  const g=graph([actor('a',300,[state(0,190,790),state(4,320,1000)],'Origem'),actor('b',300,[state(0,860,1050),state(4,760,1170,45)],'Destino')]);
  const f=C.cleanStageFit(g,120);verify(f);
  assert.ok(f.bounds[0]<100&&f.bounds[2]>950);
});
test('empty graph fails rather than certifying a blank stage',()=>assert.throws(()=>C.cleanStageFit(graph([]),120),/NO-VISIBLE-STAGE/));
