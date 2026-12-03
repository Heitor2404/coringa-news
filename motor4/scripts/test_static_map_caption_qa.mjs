import assert from 'node:assert/strict';
import {staticMapCaptionQA as allowed} from '../remotion/src/formatos/staticMapCaptionQA.ts';
const shot={type:'photo',asset:'film_editorial/'+'a'.repeat(64)+'.png',photo_framing:'integral',start:0,end:3.8};
const p={preview:true,private_review_only:true,legacyQA:false,documentary_media_preview:true,documentary_text_probe:true,shots:[shot],documentary_captions:[{start:0,end:3.8,words:[{w:'Mapa'}]}]};
assert.equal(allowed(p),true);
for(const patch of [{preview:false},{private_review_only:false},{legacyQA:true},{scene_narration_asset:'fake.wav'},{cad_narration_asset:'fake.wav'},{documentary_text_probe:false},{documentary_media_preview:false},{documentary_captions:[]},{documentary_captions:[{start:0,end:4,words:[{w:'Mapa'}]}]}])assert.equal(allowed({...p,...patch}),false);
for(const patch of [{type:'video'},{photo_framing:undefined},{asset:'unverified.png'},{photo_crop_preview:{}},{documentary_static_reveal:{}},{documentary_comparison_panel:{}},{documentary_chart_trial:{}}])assert.equal(allowed({...p,shots:[{...shot,...patch}]}),false);
console.log('E403 STATIC MAP CAPTION QA: 17 checks passed');

const atlas={type:'atlas_map',asset:'film_editorial/'+'b'.repeat(64)+'.mp4',documentary_atlas_layout:true,documentary_atlas_taiwan:true,start:0,end:3.8};
assert.equal(allowed({...p,shots:[atlas]}),false);
assert.equal(allowed({...p,shots:[atlas],allowCanonicalAtlas:true}),true);
assert.equal(allowed({...p,shots:[{...atlas,documentary_atlas_taiwan:false}],allowCanonicalAtlas:true}),false);
