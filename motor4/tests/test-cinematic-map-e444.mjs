import {test} from 'node:test';
import assert from 'node:assert/strict';
import {cameraAngles,validRequest,viewportCovered,selectStrength,projectedBounds,wrapNear} from '../remotion/src/formatos/CinematicMapCameraE444.ts';
const q={schema:'coringa.cartography.camera.e444.v1',start:0,duration:5,pitch:18,bearing:-12,
  names:['A','B'],scope:'CAMERA_STYLE_NOT_TRAJECTORY',publication:false,fallback:'PLANAR_IF_ANY_FRAME_INVALID'};
test('smooth path is flat at cuts and bounded in the middle',()=>{
  assert.equal(validRequest(q),true);
  assert.equal(validRequest({...q,pitch:90}),false);
  assert.equal(cameraAngles(q,0,1).pitch,0);
  assert.equal(cameraAngles(q,5,1).pitch,0);
  assert.ok(cameraAngles(q,2.5,1).pitch>14);
  assert.ok(cameraAngles(q,2.5,1).bearing< -9);
  const frames=Array.from({length:150},(_,i)=>cameraAngles(q,i/30,1));
  assert.ok(frames.every(a=>a.pitch>=0&&a.pitch<=18&&a.bearing>=-12&&a.bearing<=0));
  assert.ok(frames.slice(1).every((a,i)=>Math.abs(a.pitch-frames[i].pitch)<1));
});
test('one strength for all frames, deterministic fallback',()=>{
  let calls=0;assert.equal(selectStrength(150,(a,f)=>{calls++;return a<=.65||f<137}),.65);
  assert.ok(calls>=150);assert.equal(selectStrength(150,()=>false),0);
});
test('viewport footprint detects raster holes and date-line wrap, no false scale',()=>{
  const r=(west,east)=>({cantos:[[west,20],[east,20],[east,-20],[west,-20]]});
  const viewport={unproject:([x,y])=>({lng:170+x/10,lat:10-y/10}),project:()=>({x:0,y:0})};
  assert.equal(wrapNear(-175,175),185);
  assert.equal(viewportCovered(viewport,[r(160,180),r(-180,-160)],4,200,200),true);
  assert.equal(viewportCovered(viewport,[r(160,179),r(-180,-160)],4,200,200),false);
  assert.equal(viewportCovered(viewport,[r(160,180),r(-180,-160)],7,200,200),false);
  assert.equal(viewportCovered(viewport,[{...r(160,180),de:6},r(-180,-160)],4,200,200),false);
});
test('all projected corners contribute to ROI not only diagonal',()=>{
  assert.deepEqual(projectedBounds([{x:4,y:1},{x:9,y:4},{x:6,y:12},{x:0,y:8}]),{x:0,y:1,w:9,h:11});
});
