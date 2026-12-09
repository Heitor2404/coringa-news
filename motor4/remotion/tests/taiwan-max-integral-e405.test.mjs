import test from 'node:test';
import assert from 'node:assert/strict';
import {maximumIntegralStage,maximumChartLayout} from '../src/formatos/taiwanProtectedLayout.ts';
const intersect=(a,b)=>a[0]<b[2]&&a[2]>b[0]&&a[1]<b[3]&&a[3]>b[1];
for(const dims of [[1920,1080],[3300,2550],[1500,1500],[4000,1000],[1010,1000]]) {
  test('maximal integral viewport '+dims.join('x'),()=>{
    for(const credit of [true,false]){
      const a=maximumIntegralStage(dims,credit);
      assert.ok(a);const [x,y,r,b]=a.media;
      assert.ok(Math.abs((r-x)/(b-y)-dims[0]/dims[1])<1e-8);
      assert.ok(r-x>=1079.99||b-y>=897.99);
      assert.ok(y>=450&&b<=1348.001);
      for(const key of ['brand','section','subtitle',...(credit?['source']:[])])assert.ok(!intersect(a.media,a.slots[key]));
    }
    const chart=maximumChartLayout(dims);
    assert.ok(chart);assert.deepEqual(chart.context,maximumIntegralStage(dims,false).media);
    assert.ok(!intersect(chart.context,chart.slots.subtitle)&&!intersect(chart.chart,chart.slots.subtitle));
    assert.ok(chart.chart[2]-chart.chart[0]>839);
  });
}
test('preserve native portrait and refuse unknown dimensions',()=>{
  for(const dims of [[720,1280],[0,0],[],[Infinity,1]])assert.equal(maximumChartLayout(dims),null);
});


import {maximumObservedViewport,contextualFactSlot} from '../src/formatos/taiwanProtectedLayout.ts';
test('larger reviewed viewport survives typography without blind crop',()=>{
  const baseline=[0,450,1080,1057.5];
  const r=maximumObservedViewport(1350,baseline,s=>[[500,s[1]+450,750,s[1]+700]],false,true);
  assert.ok(r);assert.equal(r.stage[3]-r.stage[1],1350);
  for(const b of r.protected)for(const key of ['brand','section','subtitle'])assert.ok(!intersect(b,r.slots[key]));
  assert.equal(maximumObservedViewport(1350,baseline,()=>null,false,true),null);
  assert.equal(maximumObservedViewport(1350,baseline,()=>[[0,0,1080,1920]],false,true),null);
  assert.equal(maximumObservedViewport(1080,[0,0,1080,1350],()=>[[500,600,700,800]],false,true),null);
});
test('contextual motion preserves evidence and media geometry',()=>{
  const slots={brand:[64,300,520,342],section:[64,370,1008,440],subtitle:[64,1190,906,1340],source:[64,1350,906,1438]};
  const media=[0,450,1080,1150],roi=[[0,550,420,1050]];
  const x=contextualFactSlot(media,roi,slots,true,false);
  assert.ok(x);assert.equal(x.mode,'OVER_MEDIA');
  assert.ok(!intersect(x.rect,roi[0])&&!intersect(x.rect,slots.subtitle));
  const y=contextualFactSlot(media,[],slots,false,false);
  if(y){assert.equal(y.mode,'ADJACENT');assert.ok(!intersect(y.rect,media));}
  const z=contextualFactSlot([0,0,1080,1920],[],slots,false,false);
  assert.equal(z,null);
  assert.equal(contextualFactSlot(media,[[0,0,NaN,800]],slots,true,false),null);
});

test('full-size contextual media retains adjacent quantity without overlap',()=>{
 const a=maximumChartLayout([1920,1080]);
 const slot=contextualFactSlot(a.context,[],a.slots,false,false);
 assert.deepEqual(slot?.rect,[576,1065,996,1245]);
 assert.equal(slot?.mode,'ADJACENT');
 const dense=maximumChartLayout([3300,2550]);
 assert.equal(contextualFactSlot(dense.context,[],dense.slots,false,false),null);
});


import {adaptiveTaiwanCaption} from '../src/formatos/taiwanProtectedLayout.ts';
test('caption follows the actual edge without changing the Taiwan header or image size',()=>{
  const original=maximumIntegralStage([1920,1080],false);
  const adjusted=maximumIntegralStage([1920,1080],false,true);
  assert.deepEqual(adjusted.media,original.media);
  assert.deepEqual(adjusted.slots.brand,original.slots.brand);
  assert.deepEqual(adjusted.slots.section,original.slots.section);
  assert.ok(adjusted.slots.subtitle[0]===original.slots.subtitle[0]);
  assert.ok(adjusted.slots.subtitle[1]-adjusted.media[3]>=36&&adjusted.slots.subtitle[1]-adjusted.media[3]<37);
  assert.ok(!intersect(adjusted.slots.subtitle,adjusted.media));
});
test('observed overlay only when adjacent space does not fit and evidence stays visible',()=>{
  const base=maximumIntegralStage([1920,1080],false).slots;
  const full=[0,0,1080,1920],roi=[[150,510,900,1050]];
  const adjusted=adaptiveTaiwanCaption(full,roi,base,false,true);
  assert.ok(intersect(adjusted.subtitle,full));
  assert.ok(!intersect(adjusted.subtitle,roi[0]));
  assert.deepEqual(adaptiveTaiwanCaption(full,[full],base,false,true),base);
  assert.deepEqual(adaptiveTaiwanCaption(full,[],base,false,true),base);
});


import {unifiedTaiwanSlots} from '../src/formatos/taiwanProtectedLayout.ts';
test('unified brand is larger, caption adjacent, credit fixed, no loss of integral media',()=>{
  const a=maximumIntegralStage([1920,1080],true);
  const u=unifiedTaiwanSlots(a.media,[a.media],a.slots,true);
  assert.ok(u.brand[3]-u.brand[1]>a.slots.brand[3]-a.slots.brand[1]);
  assert.ok(u.subtitle[1]-a.media[3]>=0&&u.subtitle[1]-a.media[3]<=13);
  assert.deepEqual(u.source,[64,1520,906,1580]);
  for(const k of ['brand','section','subtitle','source'])assert.ok(!intersect(a.media,u[k]));
});
test('unified slots never overwrite a protected portrait or invent safe area',()=>{
  const a=maximumIntegralStage([1920,1080],true),full=[0,0,1080,1920];
  assert.deepEqual(unifiedTaiwanSlots(full,[full],a.slots,true),a.slots);
  const roi=[[150,480,900,1080]];
  const u=unifiedTaiwanSlots(full,roi,a.slots,false,true);
  for(const k of ['brand','section','subtitle'])assert.ok(!intersect(roi[0],u[k]));
});


test('brand underline is outside its own box and protects actual rendered pixels',()=>{
  const a=maximumIntegralStage([1920,1080],true);
  const b=a.slots.brand,line=[b[0],b[3]+4,b[0]+140,b[3]+9];
  assert.ok(!intersect(b,line));
  assert.ok(!intersect(line,a.slots.section));
});
