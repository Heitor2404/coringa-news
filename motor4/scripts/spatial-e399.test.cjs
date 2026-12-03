const assert=require('node:assert/strict');const {Group,Vector3}=require('three');const {bindTimeline,poseAt}=require(process.argv[2]);const p=require(process.argv[3]);const root=new Group();for(const n of ['joint','slider']){let a=new Group();a.name=n;root.add(a);}
const b=bindTimeline(root,p,p.asset_sha256);const j=root.getObjectByName('joint'),s=root.getObjectByName('slider');
poseAt(b,.75);assert(Math.abs(new Vector3(1,0,0).applyQuaternion(j.quaternion).y-Math.sin(.5))<1e-6);
poseAt(b,2.5);assert(Math.abs(s.position.z-.25)<1e-6);
poseAt(b,4.5);assert(Math.abs(s.position.z-.5)<1e-6);assert(Math.abs(j.quaternion.z)<1e-6);
poseAt(b,0);assert.equal(s.position.z,0);assert.equal(j.quaternion.z,0);
poseAt(b,2.5);assert(Math.abs(s.position.z-.25)<1e-6);
assert.throws(()=>bindTimeline(root,p,'b'.repeat(64)));const broken=JSON.parse(JSON.stringify(p));broken.tracks[0].segments[0].to=100;assert.throws(()=>bindTimeline(root,broken,p.asset_sha256));
console.log('E399 cross-language timeline, seek, bounds and asset identity PASS');
