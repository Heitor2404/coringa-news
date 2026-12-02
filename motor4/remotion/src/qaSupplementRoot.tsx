// Separate entrypoint, never registered in src/index.ts or production catalog.
// The fixture is visibly marked QA. No production shot has a supplement or
// artificial word timings. Reuse the exact canonical film and overlay component.
import React from 'react';
import {AbsoluteFill,Composition,registerRoot,useCurrentFrame,useVideoConfig} from 'remotion';
import {FilmeEditorial,MotionSupplement} from './formatos/FilmeEditorial';
import {selectChart} from './formatos/MotionChartCoreE3883';
type Film=React.ComponentProps<typeof FilmeEditorial>;
type Shot=React.ComponentProps<typeof MotionSupplement>['shot'];
type Overlay=NonNullable<Shot['documentary_motion_supplement']>;
type Props={film:Film;overlay:Overlay|null;qa_only:true};
const Proof:React.FC<Props>=({film,overlay,qa_only})=>{
 const now=useCurrentFrame()/useVideoConfig().fps;
 if(qa_only!==true||film.preview!==true||film.private_review_only!==true||film.documentary_contract_version!=='coringa.aderencia.e405.v1'||film.documentary_media_preview!==true||film.scene_narration_asset||film.cad_narration_asset||film.shots.length!==1||film.shots.some(s=>s.documentary_motion_supplement))throw Error('E405-PIXEL-QA-ONLY');
 if(!['TEMPOS_EDITORIAIS_QA_SEM_VOZ','TEMPOS_EDITORIAIS_QA_CARTOGRAFIA_E405'].includes(film.documentary_caption_origin||''))throw Error('E405-PIXEL-QA-CAPTION');
 const s=film.shots[0];
 if(overlay&&(overlay.claim.fixture!==true||overlay.claim.source!==null||overlay.claim.scope!=='QA · valor fictício'||overlay.asset!==s.asset||overlay.kind!==s.type||overlay.publish!==false||!['atlas_map','animation_clip'].includes(s.type)||overlay.window.from<.35||overlay.window.until>film.duracao+1e-8||overlay.window.until-overlay.window.from<1.4))throw Error('E405-PIXEL-QA-FIXTURE');
 if(overlay)selectChart(overlay.claim);
 return <AbsoluteFill><FilmeEditorial {...film}/>{overlay&&<MotionSupplement shot={{...s,documentary_motion_supplement:overlay}} now={now} probe={true}/>}</AbsoluteFill>;
};
const Root=()=> <Composition id="E405SupplementPixelQA" component={Proof as any} width={1080} height={1920} fps={30} durationInFrames={90} calculateMetadata={({props}:any)=>({durationInFrames:Math.round(props.film.duracao*30)})} defaultProps={{qa_only:true,overlay:null,film:{duracao:3,shots:[],preview:true,private_review_only:true}} as any}/>;
registerRoot(Root);
