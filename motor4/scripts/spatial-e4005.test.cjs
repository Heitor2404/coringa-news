const assert=require('node:assert/strict');const {BufferGeometry,Float32BufferAttribute,Mesh,MeshBasicMaterial,Group}=require('three');
const {localDrawBounds,drawBounds}=require(process.argv[2]);
const g=new BufferGeometry();g.setAttribute('position',new Float32BufferAttribute([0,0,0,1,0,0,0,1,0,100,100,100],3));g.setIndex([0,1,2]);
assert.deepEqual(localDrawBounds(g).max.toArray(),[1,1,0]);g.computeBoundingBox();assert.deepEqual(g.boundingBox.max.toArray(),[100,100,100]);
const root=new Group(),mesh=new Mesh(g,new MeshBasicMaterial());mesh.position.set(3,4,5);root.add(mesh);root.updateMatrixWorld(true);
assert.deepEqual(drawBounds(root).max.toArray(),[4,5,5]);
console.log('E4005 indexed primitive bounds, unused accessor vertex, world transform PASS');
