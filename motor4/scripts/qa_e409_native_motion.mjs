// Render actual clean native segments (not the isolated still composition).
import assert from 'node:assert/strict';
import {readFileSync,mkdirSync} from 'node:fs';
import {resolve} from 'node:path';
import {spawnSync} from 'node:child_process';
import {bundle} from '@remotion/bundler';
import {selectComposition,renderMedia} from '@remotion/renderer';
const data=JSON.parse(readFileSync(resolve('remotion/src/formatos/altitude-comparison-e409-fixture.json'),'utf8'));
const out=resolve('../qa_e409_native_motion');mkdirSync(out,{recursive:true});
const serveUrl=await bundle({entryPoint:resolve('remotion/src/e409-dados-index.tsx'),publicDir:resolve('remotion/public')});
const browserExecutable=process.env.REMOTION_CHROME;
for(let i=0;i<5;i++){
  const offset=data.frames[i],frames=data.frames[i+1]-offset;
  const inputProps={data,offset,frames,source:data.sources[0]};
  const composition=await selectComposition({serveUrl,id:'DadosAltitudeE409',inputProps,browserExecutable});
  assert.equal(composition.durationInFrames,frames);
  await renderMedia({serveUrl,composition,inputProps,browserExecutable,codec:'h264',crf:20,concurrency:2,outputLocation:resolve(out,'segmento-'+i+'.mp4')});
}
const result=spawnSync('python',['-c',`
from pathlib import Path
from scripts.complemento_autonomo_e405 import technical
import json,sys
p=Path(sys.argv[1]); f=json.loads(sys.argv[2]); rows=[]
for i in range(5):
    try:
        q=technical(p/('segmento-'+str(i)+'.mp4'),f[i+1]-f[i])
        rows.append({'beat':i,'status':'PASS','movement':q.get('movimento_palco')})
    except ValueError as e:rows.append({'beat':i,'status':'FAIL','reason':str(e)})
print('E409 actual native segments: '+json.dumps(rows),flush=True)
assert all(x['status']=='PASS' for x in rows)
`,out,JSON.stringify(data.frames)],{cwd:resolve('..'),stdio:'inherit'});assert.equal(result.status,0);
