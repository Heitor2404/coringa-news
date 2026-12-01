import test from 'node:test';
import assert from 'node:assert/strict';
import {chartPresentation,chartEase} from '../src/formatos/chartPresentationE405.ts';
for(const duration of [1.4,2.225,3.3,6])test('anchored progression '+duration,()=>{
  assert.deepEqual(chartPresentation(-.1,duration),{fade:0,contextOpacity:1,progress:0});
  let last=0;
  for(let i=0;i<=100;i++){const x=chartPresentation(duration*i/100,duration);assert.ok(x.progress>=last&&x.progress<=1);assert.ok(x.contextOpacity===1||x.fade===1);last=x.progress}
  assert.equal(chartPresentation(duration-.05,duration).progress,1);
  assert.equal(chartPresentation(.12,duration).contextOpacity,1);
  assert.ok(chartPresentation(.12,duration).fade>0&&chartPresentation(.12,duration).fade<1);
});
test('smooth reveal keeps factual endpoint',()=>{assert.equal(chartEase(0,0,1),0);assert.equal(chartEase(.5,0,1),.5);assert.equal(chartEase(1,0,1),1);assert.throws(()=>chartPresentation(0,1))});
