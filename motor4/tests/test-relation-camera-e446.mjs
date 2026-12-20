import {test} from 'node:test';
import assert from 'node:assert/strict';
import {relationBox} from '../remotion/src/formatos/RelationCameraE446.ts';
test('stable, nearby, readable label positions agree with Python plan',()=>{
  assert.deepEqual(relationBox('Hunga Tonga',{x:321.5,y:1011.5},'above'),{x:161,y:935.5,w:321,h:48});
  assert.deepEqual(relationBox('San Diego',{x:710,y:640},'left'),{x:415,y:616,w:267,h:48});
  assert.throws(()=>relationBox('X',{x:500,y:500},'invalid'));
});
