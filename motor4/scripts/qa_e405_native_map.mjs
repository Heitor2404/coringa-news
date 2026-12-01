import {bundle} from '@remotion/bundler';
import {selectComposition,renderMedia} from '@remotion/renderer';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
const root=resolve(process.argv[2]),inputProps=JSON.parse(readFileSync(resolve(root,'props_atlas_formato.json'),'utf8'));
const browserExecutable=process.env.REMOTION_CHROME;
const serveUrl=await bundle({entryPoint:resolve('remotion/src/index.ts'),publicDir:resolve('remotion/public')});
const composition=await selectComposition({serveUrl,id:'Formato',inputProps,browserExecutable});
await renderMedia({serveUrl,composition,inputProps,browserExecutable,codec:'h264',crf:22,concurrency:1,outputLocation:resolve(root,'mapa.mp4'),logLevel:'info'});
