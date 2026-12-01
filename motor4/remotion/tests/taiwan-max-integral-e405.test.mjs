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
