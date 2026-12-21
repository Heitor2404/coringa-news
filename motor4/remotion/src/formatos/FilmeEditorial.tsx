import {SignalsE444,validSignals,type SignalReceipt} from './SignalsE444';
import {silentIntegralLayoutE411} from './SilentIntegralLayoutE411';
import {surfaceGeometry, type Surface} from './surfacePresentationE410';
import {TelaE414, telaValida, type Tela} from './telaE414';
import {SourceStageView} from './SourceStageE389';
import {focusViewport} from './focusViewportE407';
import {chartPresentation} from './chartPresentationE405';
import {protectedTaiwanSlots,denseReferenceStage,maximumIntegralStage,maximumChartLayout,maximumObservedViewport,contextualFactSlot,adaptiveTaiwanCaption,unifiedTaiwanSlots} from './taiwanProtectedLayout';
import {validateSourceStage} from './SourceStageCoreE389';
/** FILME EDITORIAL — compositor visual-first independente do ATLAS de cartões.
 * Stage 0: documentação real preenchendo a tela; câmera e revelações de cada assunto.
 * Não há palco-mapa persistente, slots pequenos, nem fluxo de cards como ação.
 * Todos os títulos vêm do roteiro; o compositor não inventa fatos.
 */
import React from 'react';
import {SignatureBackground,signatureHasVisibleArea} from './SignatureBackground';
import {LockCausal} from './LockCausal';
import {LockCausalCycle} from './LockCausalCycle';
import {MotionEditorial, AttributedStat, EditorialChart, ContextualQuantity, type MotionEditorialData} from './MotionEditorial';
import {selectChart,areaRelation,type AreaRelation,type Claim} from './MotionChartCoreE3883';
import {SceneGraphE201, type SceneData, type SceneDataV2} from './SceneGraphE201';
import {OpticalProjection} from './OpticalProjection';
import safety from './safe-zones-vertical.json';
import animationPolicy from './animation-policy.json';
import {AbsoluteFill, Audio, Img, OffthreadVideo, Sequence, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';

export type Cue = {at: number; label: string; kind?: 'callout' | 'fact'; x?: number; y?: number; action?: 'closed' | 'water_enter' | 'rise' | 'equalize' | 'release' | 'enter' | 'seal' | 'valves' | 'open' | 'exit'};
export type FilmShot = {
  documentary_signals_e444?:SignalReceipt;
  documentary_silent_integral_e411?:true; // silent diagnostic only, preserve full source and credits
  visualizacao_de_dados?:boolean;
  documentary_tela_e414?:Tela; // E414 single vertical screen authority for real media
  documentary_surface_e410?:Surface; // verified contained source crop, not an event animation
  documentary_art_direction?:'E407_UNIFIED_PRIVATE';
  documentary_cinema_style?:true; // E409 compact private presentation; existing evidence contract unchanged
  id: string;
  start: number;
  end: number;
  type: 'photo' | 'video' | 'comparison' | 'mechanism' | 'atlas_map' | 'cad_preview' | 'scene_graph' | 'animation_clip';
  documentary_explanatory_focus?: {schema:'coringa.focus.postvoice.private.v1';publish:false;asset:string;sha256:string;rect:number[];bbox:number[];essential_bbox:number[];mark:'ellipse'|'pointer';zoom:number;start_frame:number;end_frame:number;anchor:{at:number;word:string;publish:false};review_id:string};
  documentary_additional_foci?: {schema:'coringa.focus.postvoice.private.v1';publish:false;asset:string;sha256:string;rect:number[];bbox:number[];essential_bbox:number[];mark:'ellipse'|'pointer';zoom:number;start_frame:number;end_frame:number;anchor:{at:number;word:string;publish:false};review_id:string}[];
  documentary_observed_focus?: {schema:'coringa.focus.observed.private.v1';publish:false;asset:string;sha256:string;anchor:{at:number;word:string;publish:false};review:{target_motion?:string;need_id:string;sha256:string};geometry:{rect:number[];target:number[];media:number[]};window:{from:number;until:number}};
  animation_proof?: {clean_layout?:string;schema:string;renderer:string;sha256:string;run:number;frames:number;fps:number;dimensions:number[];duration_s:number;status:string;publish:boolean;viewport:string;geometry_approval:string;acao:string;lacuna:string;motivo_lacuna:string;midia_adequada:boolean};
  scene_graph?: SceneData | SceneDataV2;
  cad_source_roi?: [number,number,number,number]; // private E28 stage ROI
  cad_phrase_captions?: {start:number;end:number;text:string}[]; // measured phrase-level audio, private QA
  cad_compact_panel?: boolean; // E46C private, preserve hero viewport
  cad_transmissao?: {schema:string;modo:string;razao:string;entrada:string;saida:string;publish:boolean};
  cad_warning?: string; // private CAD QA warning, never a publication clearance
  cad_reflow?: {schema:string;scale:number;tx:number;ty:number;viewport:number[];publish:boolean}; // E31 private
  asset?: string; // caminho relativo a motor4/remotion/public, verificado pelo preflight Python
  assetB?: string;
  source_in_seconds?: number; // corte verdadeiro dentro do master local do arquivo
  video_zoom?: number; // enquadramento dirigido para o portão, não zoom decorativo
  documentary_viewport?: '4:5' | '1:1'; // private adaptive review, never stretches source
  video_context_layout?: 'quadro_integral' | 'cena_integral' | 'recorte_relacional_seguro'; // inferido pelo preflight das bboxes de TODOS os referentes
  // Calculado pelo preflight Python a partir de ROIs observadas no original.
  // Posições normais CSS object-position, não pixels falsamente interpolados.
  framing_positions?: {at:number; position:[number,number]}[];
  graphic_original?: boolean; // Infografia autoral com dados embutidos, sem título duplicado
  documentary_chart_trial?: Claim; // E388.3 private graphic-original scene
  documentary_motion_supplement?: {schema:'coringa.motion.supplement.private.v1';publish:false;asset:string;kind:string;sha256:string;claim:Claim;anchor:{at:number;word:string;publish:false};review:unknown;geometry:{rect:number[];target:number[];media:number[];composition:'BALANCED_PRIVATE_CANDIDATE'};window:{from:number;until:number}};

  documentary_chart_anchor?: {schema:'coringa.motion.anchor.private.v1';at:number;word:string;publish:false};
  documentary_causal_stage?: import('./SourceStageCoreE389').SourceStage;
  documentary_chart_relation?: AreaRelation;
  documentary_chart_context?: {schema:'coringa.motion.context.private.v1';publish:false;asset:string;sha256:string;kind:'photo'|'video';sourceIn:number;credit:string;dimensions?:number[];presentation?:{mode:'ADJACENT'|'OVER_MEDIA_ATTACHED';rect:number[];target?:number[];media?:number[];crop?:number[];label?:string;review?:unknown;composition?:'BALANCED_PRIVATE_CANDIDATE'}};
  motion_graphic?: MotionEditorialData; // Dados editoriais animados; não cria fatos
  compareLabels?: [string, string]; // story-specific, never hard-code Taiwan into engine
  source: string;
  source_display?: string; // crédito curto em tela, URL integral nos props
  sourceB?: string;
  evidence: 'literal' | 'representative' | 'explainer';
  mechanism?: 'lock_filling' | 'lock_causal' | 'lock_cycle' | 'lock_cycle_standalone' | 'lock_explainer' | 'optical_projection';
  reference_asset?: string;
  reference_from_seconds?: number;
  subject: string;
  // O crop é uma escolha de DIREÇÃO: coordenadas normalizadas do objeto central.
  focus?: [number, number];
  photo_framing?: 'integral';
  photo_crop_preview?: {height:number;position:[number,number];status:string;essential_screen?:number[]}; // private geometric alternative
  documentary_roi_points?: {at:number;bbox:number[]}[]; // preflight validated source observations only
  documentary_detail_roi?: {bbox:number[];sha256:string;revisao_id:string;status:string};
  documentary_static_reveal?: {at:number;label:string;bbox:number[];sha256:string;revisao_id:string;status:string;detail_zoom?:boolean;detail_gain?:number;overview_gain?:number;panel_focus?:boolean;panel_kind?:'SCHEME'|'MAP'};
  documentary_observed_label?: {at:number;label:string;sha256:string;revisao_id:string;status:string};
  documentary_comparison_panel?: {schema:string;publish:boolean;criterion:string;scale_comparable:boolean;at:number;panels:{asset:string;sha256:string;crop:number[];label:string;credit:string;dimensions:number[]}[]};
  documentary_recovery_preview?: {asset:string;sha256:string;source_sha256:string;source_in_seconds:number;duration_s:number;protected_pixels:boolean;profile?:'strict'|'wan-regenerated';offset_s?:number;master?:true;coverage_credit:false;publish:false};
  documentary_integral_required?: boolean; // preflight explicit context protection
  documentary_atlas_layout?: boolean; // private ATLAS proof of native editorial reflow
  documentary_atlas_taiwan?: true; // E405 canonical editorial overlay on clean native map
  documentary_overlay_trial?: 60|63; // E388 private, existing media geometry only
  documentary_fact_motion_trial?: true; // E388 reuses E342 exact attributed fact
  documentary_clean_credit?: {placement:'POST_DESCRIPTION';private_only:true;credit:string;context_label?:string}; // E387
  documentary_taiwan_typography_trial?: boolean; // E386 private A/B only
  documentary_dense_reference?: true; // private full-source map/document review, no text on source pixels
  documentary_composition_v2?: boolean; // E328 private verified preflight
  documentary_observed_viewport_trial?: boolean; // E337 private exact-viewport comparison
  documentary_balance_trial?: boolean; // E340 private upper-center composition
  documentary_reported_fact?: {schema:'coringa.reported.fact.private.v1';publish:false;at:number;value:string;scope:string;authority:string;url:string;sha256:string};
  documentary_safe_trial?: boolean; // E303 browser QA only, never a production option
  source_dimensions?: [number,number]; // actual decoded dimensions; no assumed aspect ratio
  focusB?: [number, number];
  lead: string;
  documentary_opening_title?: string; // editorial title on the opening card; chapter stays in lead
  headline: string;
  highlight?: string;
  cues?: Cue[];
};
export type FilmProps = {
  duracao: number;
  shots: FilmShot[];
  label?: string;
  // Em prévia privada não há voz; o runtime pode acrescentar camada de narração
  // e legenda separadamente depois do plano aprovado.
  preview?: boolean;
  private_review_only?: boolean;
  reference_style_preview?: boolean; // SOMENTE QA privado: visual antigo para comparação; bloqueado para publicação
  portrait_experiment?: boolean; // flag privada; não trocar o padrão sem homologação estética
  safe_zone_debug?: boolean; // somente QA, nunca publicar o overlay vermelho
  subtitle_mode?: boolean; // quando a Camada de fala está presente, ela ocupa lane própria
  safe_area_profile?: 'MULTIPLATAFORMA_CONSERVADOR_V1';
  direitos_pendentes?: string[];
  cad_narration_asset?: string;
  // E202: narração privada medida (hash no nome), somente prévia privada com cenas declarativas
  scene_narration_asset?: string;
  documentary_captions?: {start:number;end:number;words:{w:string;hl?:boolean;display?:string;s?:number;e?:number}[]}[];
  animation_policy_mode?: 'EDITORIAL'|'LEGADO_REJEITADO_SOMENTE_QA';
  documentary_hide_closed_captions?: boolean; // keep measured timing for focus, hide continuous on-screen captions
  documentary_caption_origin?: 'PALAVRAS_MEDIDAS'|'FRASES_MEDIDAS_LAB'|'TEMPOS_EDITORIAIS_QA_SEM_VOZ'|'TEMPOS_EDITORIAIS_QA_MAPAS_SEM_VOZ'|'TEMPOS_EDITORIAIS_QA_CARTOGRAFIA_E405';
  documentary_media_preview?: boolean; // silent private QA uses the same documentary composition
  documentary_text_probe?: boolean; // private browser measurement, not visual approval
  documentary_frame_probe?: boolean; // E408 still sampling only
  documentary_contract_version?: string;
};

import {staticMapCaptionQA} from './staticMapCaptionQA';

const W = 1080, H = 1920;
const OFF_WHITE = '#F5F2EB', GOLD = '#FFD21F';

/** E409: stable phrase, source of active index remains the existing caption timeline.
 * No padding, weight, spacing or font changes as the highlight advances. Do
 * not manufacture a spoken-word highlight for groups with zero/multiple flags.
 * The existing measured text host still owns fit, overlay and protected ROI.
 */
type DocumentaryCaptionWord={w:string;hl?:boolean;display?:string;s?:number;e?:number};
const captionDisplay=(w:DocumentaryCaptionWord)=>w.display||w.w;
const documentaryCaptionWords=(words:DocumentaryCaptionWord[],markerEnabled:boolean,t:number,cinema=false)=>{
  const timed=markerEnabled&&words.every(w=>Number.isFinite(w.s)&&Number.isFinite(w.e)&&w.s!<w.e!);
  const active=timed?words.findIndex(w=>t>=w.s!&&t<w.e!):-1;
  const single=markerEnabled&&words.filter(w=>w.hl===true).length===1;
  return words.map((w,i)=>{
    const mark=timed?i===active:single&&w.hl===true;
    const emphasized=!timed&&w.hl===true;
    return <React.Fragment key={i}><span data-caption-active={mark?'true':undefined}
      style={mark?{color:'#111111',backgroundColor:GOLD,textShadow:'none',WebkitTextStroke:'0px transparent'}:
      {color:emphasized?GOLD:OFF_WHITE,...(cinema?{WebkitTextStroke:'5px #090E14',paintOrder:'stroke fill',textShadow:'0 3px 6px #000'}:{})}}>{captionDisplay(w)}</span>{i<words.length-1?' ':''}</React.Fragment>;
  });
};

const SAFE = safety.slots;
type SlotName = keyof typeof SAFE;
const safeSlot=(part: SlotName): React.CSSProperties => {
  const [left,top,right,bottom] = SAFE[part];
  return {position:'absolute',left,top,width:right-left,height:bottom-top};
};
const squareStage = safeSlot('visual');
/** O componente declara o enquadramento e as ações; o episódio só fornece cues.
 * Não confundir zoom editorial com validação pixel-a-pixel de personagens móveis.
 */
const MECH = safety.mechanism_layout;
const HERO = safety.cad_hero_private;
const BALANCED = safety.cad_hero_balanced_private;
const rectStyle = (r: readonly number[]):React.CSSProperties=>({
  position:'absolute',left:r[0],top:r[1],width:r[2]-r[0],height:r[3]-r[1],
});
const lerpRect=(a:readonly number[],b:readonly number[],p:number):number[] =>
  a.map((v,i)=>v+(b[i]-v)*p);
const mecanismoFoco=(shot:FilmShot,segundo:number):number[]=>{
  const catalog=MECH.focus as Record<string,Record<string,number[]>>;
  const camera=catalog[shot.mechanism||''] || {};
  const padrao=camera.default||MECH.default_bounds;
  const stages=(shot.cues||[]).filter(c=>c.action && camera[c.action])
    .slice().sort((a,b)=>a.at-b.at);
  const atual=stages.filter(c=>c.at<=segundo).slice(-1)[0];
  if(!atual?.action) return padrao;
  const idx=stages.indexOf(atual);
  const antes=idx>0 && stages[idx-1].action ? camera[stages[idx-1].action!] : camera[atual.action];
  const alvo=camera[atual.action];
  const trans=idx>0?ease((segundo-atual.at)/MECH.transition_seconds):1;
  return lerpRect(antes||padrao,alvo,trans);
};

const clamp = (n: number, a=0, b=1) => Math.max(a, Math.min(b, n));
const ease = (v: number) => 1 - Math.pow(1 - clamp(v), 3);

const enquadramentoNoTempo = (
  posicoes: {at:number;position:[number,number]}[] | undefined,
  segundo: number,
  padrao:[number,number],
):[number,number] => {
  if (!posicoes?.length) return padrao;
  if (segundo<=posicoes[0].at) return posicoes[0].position;
  for(let i=1;i<posicoes.length;i++){
    const anterior=posicoes[i-1], atual=posicoes[i];
    if (segundo<=atual.at){
      // Movimento da câmera apenas acompanha a área curada; não é
      // considerado progressão de conteúdo pelo fiscal.
      const frac=clamp((segundo-anterior.at)/Math.max(.001,atual.at-anterior.at));
      return [
        anterior.position[0]+(atual.position[0]-anterior.position[0])*frac,
        anterior.position[1]+(atual.position[1]-anterior.position[1])*frac
      ];
    }
  }
  return posicoes[posicoes.length-1].position;
};

const photograph = (asset: string, p: number, focus: [number,number], travel: number, side: 'full'|'left'|'right'='full') => {
  const zoom = 1.04 + ease(p)*0.13;
  // subject full-bleed, zoom subtly; the image NEVER becomes a 500px photo card.
  const cx = (focus[0] - 0.5) * 32 * ease(p);
  const cy = (focus[1] - 0.5) * 16 * ease(p);
  return <Img src={staticFile(asset)} style={{
    position:'absolute', left:0, top:0, width:'100%', height:'100%',
    objectFit:'cover', objectPosition:`${focus[0]*100}% ${focus[1]*100}%`,
    transform:`translate3d(${-cx}%,${-cy}%,0) scale(${zoom + travel}, ${zoom+travel})`,
    transformOrigin:`${focus[0]*100}% ${focus[1]*100}%`,
    filter:'brightness(.84) saturate(1.02) contrast(1.06)',
  }}/>;
};
/** Não é um vídeo da eclusa real: simulação ilustrativa do princípio de funcionamento.
 * Os movimentos SÃO o conteúdo: o nível de água sobe e arrasta o casco.
 */
const LockFilling: React.FC<{p:number}> = ({p}) => {
  const progress=ease((p-.11)/.74), waterY=1095-275*progress;
  const surfWave=Math.sin(p*37)*3;
  return <AbsoluteFill style={{background:'radial-gradient(ellipse at 50% 42%,#12273A,#06101D 75%)'}}>
    <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{fontFamily:'Inter, Arial, sans-serif'}} aria-label="Esquema ilustrativo: a água entra, sobe e eleva o navio dentro da eclusa">
      <defs>
        <linearGradient id="lock-water" x1="0" x2="0" y1="0" y2="1">
          <stop offset="0%" stopColor="#55C8E4" stopOpacity=".88"/>
          <stop offset="100%" stopColor="#145477" stopOpacity=".95"/>
        </linearGradient>
        <pattern id="lock-grid" width="62" height="62" patternUnits="userSpaceOnUse">
          <path d="M62 0H0V62" stroke="#5C829A" strokeOpacity=".14" fill="none" strokeWidth="1.7"/>
        </pattern>
      </defs>
      <rect width="1080" height="1920" fill="url(#lock-grid)"/>
      <text x="90" y="440" fill="#F3F2ED" fontSize="45" fontWeight="900">COMO FUNCIONA UMA ECLUSA</text>
      <rect x="130" y="595" width="820" height="610" fill="#08121F" stroke="#7A9BAE" strokeWidth="3"/>
      <rect x="180" y="670" width="720" height="510" fill="#091726"/>
      <rect x="180" y={waterY+surfWave} width="720" height={1180-waterY-surfWave} fill="url(#lock-water)"/>
      {Array.from({length:5},(_,i)=><path key={i} d={`M ${198+i*140} ${waterY+surfWave+25} h 68`}
        fill="none" stroke="#A3E6F1" strokeWidth="4" opacity={.45}/>)}
      <path d="M 170 595 V 1220 H 210 V 670 H 170 Z" fill="#7A8D9B"/>
      <path d="M 870 670 V 1220 H 910 V 595 H 870 Z" fill="#7A8D9B"/>
      <g transform={`translate(0,${waterY-90})`}>
        <path d="M 328 35 L 743 35 L 704 102 L 373 102 Z" fill="#D5DCE1" stroke="#ECF4F7" strokeWidth="4"/>
        <rect x="408" y="-38" width="270" height="72" rx="6" fill="#F4F3EF" stroke="#96B0BA" strokeWidth="3"/>
        <rect x="438" y="-70" width="205" height="30" rx="4" fill="#EDF1F2"/>
        <rect x="524" y="-116" width="14" height="47" fill="#C8E4EA"/>
        {Array.from({length:5},(_,i)=><rect key={i} x={445+i*44} y="-12" width="30" height="19" rx="3" fill="#1B4E68"/>)}
      </g>
      <path d={`M 280 ${1095} H 790`} stroke="#C4D8E0" strokeWidth="3" strokeDasharray="15 12" opacity=".24"/>
      <path d={`M 780 1095 V ${waterY}`} stroke="#FFD21F" strokeWidth="8" strokeDasharray="14 9" opacity={progress>.04?1:.1}/>
      <path d={`M 780 ${waterY-12} l -19 31 h 38 Z`} fill="#FFD21F" opacity={progress>.04?1:.1}/>
      {progress>.15 && <text x="540" y="550" fill="#FFD21F" fontSize="36" fontWeight="900" textAnchor="middle">NAVIO SOBE COM A ÁGUA</text>}
      <path d="M 210 1140 H 340" stroke="#FFD21F" strokeWidth="13" opacity=".83"/>
      <path d="M 345 1140 l-32 -21 v42 Z" fill="#FFD21F"/>

    </svg>
  </AbsoluteFill>;
};

// Private narrated real-media review: the picture is not a text-safe slot.
const realMedia=(s:FilmShot)=>s.type==='video'||(s.type==='photo'&&!s.graphic_original);
// E295: private editorial composition, NOT a new certified platform-safe profile.
// Anchor at x120 (largest configured left exclusion), maintain right x760.
// Lower lanes deliberately need real app UI review; legacy SAFE is unchanged.
const DOC_MEDIA={brand:[120,300,500,338],section:[120,347,760,397],subtitle:[120,1388,760,1478],source:[120,1486,760,1608]} as const;
// E290: same conservative text perimeter and same ROI; no new background design.
// A 16:9 integral source has room for its actual pixels between header and caption.
// Taller sources retain the previous maximum height (730px), not a blind crop.
const integralMediaRect=(shot:FilmShot):readonly number[]=>{
  const [w,h]=shot.source_dimensions||[16,9];
  return w/h<=1.15?[0,0,1080,1920]:w/h>=1080/610?[0,405,1080,1015]:[0,405,1080,1135];
};
const nativePortrait=(shot:FilmShot)=>Boolean(shot.source_dimensions&&
  shot.source_dimensions.every(v=>Number.isFinite(v)&&v>0)&&shot.source_dimensions[0]<shot.source_dimensions[1]);
const nativeIntegral=(shot:FilmShot)=>nativePortrait(shot)&&!shot.documentary_viewport&&
  !shot.framing_positions?.length&&shot.photo_crop_preview?.status!=='PRIVATE_CANDIDATE_REVIEW_PENDING';
const originalDocumentaryPixelRect=(shot:FilmShot):readonly number[]=>{
  if(nativeIntegral(shot))return containPixels([0,0,W,H],shot.source_dimensions!);
  if(shot.type==='video'&&shot.documentary_viewport)
    return [0,370,1080,370+(shot.documentary_viewport==='4:5'?1350:1080)];
  if(shot.type==='photo'&&shot.photo_crop_preview?.status==='PRIVATE_CANDIDATE_REVIEW_PENDING'&&
      [1080,1350].includes(shot.photo_crop_preview.height))
    return [0,0,1080,shot.photo_crop_preview.height];
  const integral=shot.type==='photo'?shot.photo_framing==='integral':
    ['cena_integral','quadro_integral'].includes(shot.video_context_layout||'');
  if(!integral)return [0,0,W,H];
  const [x,y,r,b]=integralMediaRect(shot),[w,h]=shot.source_dimensions||[16,9];
  if(!(w>0&&h>0))return [x,y,r,b];
  const scale=Math.min((r-x)/w,(b-y)/h);
  const dx=((r-x)-w*scale)/2,dy=((b-y)-h*scale)/2;
  return [x+dx,y+dy,r-dx,b-dy];
};
const intersects=(a:readonly number[],b:readonly number[])=>a[0]<b[2]&&a[2]>b[0]&&a[1]<b[3]&&a[3]>b[1];
type DocSlots={brand:readonly number[];section:readonly number[];subtitle:readonly number[];source:readonly number[]};
type DocLayout={surfacePosition?:number[];surfacePan?:{from:number[];to:number[]};photoMotion?:{origin:[number,number];gain:number;at:number;span:number};ordinaryOverlayReview?:boolean;subtitleFont?:number;taiwanTrialBlocked?:'SPECIALIZED_LANE'|'PROTECTED_REGION';slots:DocSlots;mode:'STANDARD'|'UPPER_TEXT'|'LOWER_TEXT'|'MIDDLE_TEXT'|'PORTRAIT_REVIEW'|'INTEGRAL_PROTECTED'|'CENTERED_INTEGRAL'|'CENTERED_CROP_REVIEW'|'CENTERED_CROP_OBSERVED'|'PAIR_REVIEW'|'DETAIL_ZOOM_REVIEW';media:readonly number[];protected:readonly number[][];roiStatus:'OBSERVED'|'FULL_SOURCE_PROTECTED'|'UNKNOWN_REVIEW';separateStage?:readonly number[];centeredStage?:readonly number[];centeredFit?:'contain'|'cover'};
const stackedDocSlots=(y:number):DocSlots=>({
  brand:[120,y,500,y+38],section:[120,y+43,760,y+93],
  subtitle:[120,y+101,760,y+191],source:[120,y+199,760,y+321],
});
const docRects=(slots:DocSlots)=>[slots.brand,slots.section,slots.subtitle,slots.source,
  [slots.brand[0],slots.brand[3]+1,slots.brand[0]+130,slots.brand[3]+4]];
const normalizedBox=(b:readonly number[])=>b.length===4&&b.every(Number.isFinite)&&
  0<=b[0]&&b[0]<b[2]&&b[2]<=1&&0<=b[1]&&b[1]<b[3]&&b[3]<=1;
const expandBox=(b:readonly number[],n:number)=>[b[0]-n,b[1]-n,b[2]+n,b[3]+n];
const containPixels=(stage:readonly number[],dims:readonly number[])=>{
  const [x,y,r,b]=stage,[w,h]=dims;
  const scale=Math.min((r-x)/w,(b-y)/h);
  const dx=((r-x)-w*scale)/2,dy=((b-y)-h*scale)/2;
  return [x+dx,y+dy,r-dx,b-dy];
};
// The preflight already establishes the crop. Project observed boxes through
// that SAME viewport and camera positions. A swept envelope conservatively
// covers the combinations of sampled positions/boxes (not unobserved action).
const documentaryProtected=(shot:FilmShot,media:readonly number[]):number[][]|null=>{
  if(shot.type==='photo'&&shot.photo_crop_preview?.status==='PRIVATE_CANDIDATE_REVIEW_PENDING'){
    const b=shot.photo_crop_preview.essential_screen;
    if(b?.length===4&&b.every(Number.isFinite)&&b[0]>=0&&b[1]>=0&&b[2]<=1080&&b[3]<=shot.photo_crop_preview.height&&b[0]<b[2]&&b[1]<b[3])return [expandBox(b,12)];
  }
  const points=shot.documentary_roi_points,positions=shot.framing_positions,dims=shot.source_dimensions;
  if(shot.type==='video'&&points?.length&&positions?.length&&dims&&dims.every(v=>Number.isFinite(v)&&v>0)&&
      points.length===positions.length&&points.every((p,i)=>normalizedBox(p.bbox)&&Math.abs(p.at-positions[i].at)<.001)&&
      positions.every(p=>p.position.every(v=>Number.isFinite(v)&&v>=0&&v<=1))){
    const [x,y,r,b]=media,[w,h]=dims;
    const scale=Math.max((r-x)/w,(b-y)/h),sw=w*scale,sh=h*scale;
    const boxes=points.flatMap(p=>positions.map(k=>{
      const ox=x-(sw-(r-x))*k.position[0],oy=y-(sh-(b-y))*k.position[1];
      return [ox+p.bbox[0]*sw,oy+p.bbox[1]*sh,ox+p.bbox[2]*sw,oy+p.bbox[3]*sh];
    }));
    return [expandBox([Math.min(...boxes.map(b=>b[0])),Math.min(...boxes.map(b=>b[1])),
      Math.max(...boxes.map(b=>b[2])),Math.max(...boxes.map(b=>b[3]))],12)];
  }
  // Missing annotation is not proof of collision, nor proof of safety.
  return null;
};
const centeredLandscape=(shot:FilmShot):DocLayout|null=>{
  const dims=shot.source_dimensions;
  if(!dims||!dims.every(v=>Number.isFinite(v)&&v>0)||dims[0]<=dims[1])return null;
  // E296: midpoint y930, 30px above the canvas center.
  // 900px tall = ~1.48x on 16:9; private candidate, not certified crop.
  const stage=[0,480,1080,1380];
  const pixels=containPixels(stage,dims);
  const full:DocLayout={mode:'CENTERED_INTEGRAL',slots:DOC_MEDIA,media:pixels,protected:[pixels],
    roiStatus:'FULL_SOURCE_PROTECTED',centeredStage:stage,centeredFit:'contain'};
  // E306: honor the preflight's observed photo candidate BEFORE the
  // ordinary landscape contain fallback. Re-evaluate text on the actual stage.
  const crop=shot.photo_crop_preview;
  if(shot.type==='photo'&&crop?.status==='PRIVATE_CANDIDATE_REVIEW_PENDING'&&
      [1080,1350,1920].includes(crop.height)&&crop.position?.length===2&&
      crop.position.every(v=>Number.isFinite(v)&&v>=0&&v<=1)){
    const top=Math.max(0,(1920-crop.height)/2-30);
    const viewport=[0,top,1080,top+crop.height];
    const box=crop.essential_screen;
    if(box?.length===4&&box.every(Number.isFinite)&&box[0]>=0&&box[1]>=0&&
        box[2]<=1080&&box[3]<=crop.height&&box[0]<box[2]&&box[1]<box[3]){
      const protectedBox=expandBox([box[0],box[1]+top,box[2],box[3]+top],12);
      if(docRects(DOC_MEDIA).every(r=>!intersects(r,protectedBox)))
        return {...full,mode:'CENTERED_CROP_OBSERVED',media:viewport,protected:[protectedBox],
          roiStatus:'OBSERVED',centeredStage:viewport,centeredFit:'cover'};
    }
    return full;
  }
  // Explicit factual full-source contracts always win. Unobserved photos
  // remain integral; ordinary landscape videos may propose a private crop.
  if(shot.type!=='video'||shot.documentary_integral_required||shot.video_context_layout==='quadro_integral'||(shot.documentary_taiwan_typography_trial&&shot.video_context_layout==='cena_integral')||pixels[3]-pixels[1]>=900-1)return full;
  const observed=documentaryProtected(shot,stage);
  if(observed){
    // Sweep all sampled ROI/position combinations; reject a crop that would
    // remove any protected pixels or place text on them.
    if(!observed.every(b=>b[0]>=stage[0]&&b[1]>=stage[1]&&b[2]<=stage[2]&&b[3]<=stage[3]&&
      docRects(DOC_MEDIA).every(r=>!intersects(r,b))))return full;
    return {...full,mode:'CENTERED_CROP_OBSERVED',media:stage,protected:observed,roiStatus:'OBSERVED',centeredFit:'cover'};
  }
  // Invalid/incomplete observation is not permission to crop.
  if(shot.documentary_roi_points?.length||shot.framing_positions?.length)return full;
  // Unobserved action: propose the same crop for every ordinary landscape
  // video; explicitly UNKNOWN_REVIEW. Human must compare original context,
  // embedded attribution and action before any publication approval.
  return {...full,mode:'CENTERED_CROP_REVIEW',media:stage,protected:[],roiStatus:'UNKNOWN_REVIEW',centeredFit:'cover'};
};
const baseDocumentaryLayout=(shot:FilmShot):DocLayout=>{
  const centered=centeredLandscape(shot);
  if(centered)return centered;
  const media=originalDocumentaryPixelRect(shot),observed=documentaryProtected(shot,media);
  // E292: native portrait gets maximum undistorted size by default. Unknown
  // subject location is a semantic REVIEW item, not a reason to miniaturize.
  if(nativePortrait(shot)&&!observed)
    return {mode:'PORTRAIT_REVIEW',slots:DOC_MEDIA,media,protected:[],roiStatus:'UNKNOWN_REVIEW'};
  const protectedBoxes=observed??[Array.from(media)];
  const roiStatus=observed?'OBSERVED':'FULL_SOURCE_PROTECTED';
  const candidates:[DocLayout['mode'],DocSlots][]=[['STANDARD',DOC_MEDIA],['UPPER_TEXT',stackedDocSlots(312)],['LOWER_TEXT',stackedDocSlots(910)],['MIDDLE_TEXT',stackedDocSlots(620)]];
  for(const [mode,slots] of candidates){
    if(docRects(slots).every(r=>protectedBoxes.every(b=>!intersects(r,b))))
      return {mode,slots,media,protected:protectedBoxes,roiStatus};
  }
  // If no text placement can preserve the known evidence, restore ALL source
  // pixels in a separate stage; never invent a different crop or cover the ROI.
  // This fallback trades immersion for protection and remains a private review.
  const separateStage=[0,0,1080,900],dims=shot.source_dimensions||[16,9];
  const pixels=containPixels(separateStage,dims.every(v=>Number.isFinite(v)&&v>0)?dims:[16,9]);
  return {mode:'INTEGRAL_PROTECTED',slots:stackedDocSlots(910),media:pixels,protected:[pixels],roiStatus:'FULL_SOURCE_PROTECTED',separateStage};
};
// E303: preserve actual media geometry, try conservative text positions only.
 // Unknown ROI is still an editorial risk, not a verified safe overlay.
const UI_TRIAL={brand:[150,300,500,338],section:[150,347,760,397],
  source:[150,402,760,478],subtitle:[150,1128,760,1238]} as const;
// E328: resolve geometry and text together. No fabricated evidence or blind
// cover enlargement. Keep the baseline if the conservative candidate fails.
const COMPOSITION_V2_SLOTS={brand:[150,300,500,334],section:[150,341,760,385],source:[150,391,760,513],subtitle:[150,1128,760,1238]} as const;
const V2_LOWER=stackedDocSlots(910);
const conservativeSlots=(s:DocSlots):DocSlots=>({
  brand:[150,s.brand[1],500,s.brand[3]],section:[150,s.section[1],760,s.section[3]],
  subtitle:[150,s.subtitle[1],760,s.subtitle[3]],source:[150,s.source[1],760,s.source[3]]});
const withinProfile=(r:readonly number[])=>r[0]>=150&&r[1]>=300&&r[2]<=770&&r[3]<=1240;
const fitsEvidence=(slots:DocSlots,boxes:readonly number[][])=>docRects(slots).every(r=>withinProfile(r)&&boxes.every(b=>!intersects(r,b)));
const compositionV2=(shot:FilmShot,base:DocLayout):DocLayout&{safeTrialStatus?:string}=>{
  const dims=shot.source_dimensions;
  if(!dims||dims.length!==2||!dims.every(v=>Number.isFinite(v)&&v>0))return {...base,safeTrialStatus:'V2_UNKNOWN_DIMENSIONS'};
  const [w,h]=dims;
  if(base.centeredFit==='cover'&&base.roiStatus==='OBSERVED'&&!shot.documentary_integral_required){
    // Keep actual existing crop and camera positions. Try text lanes only.
    const candidates=[COMPOSITION_V2_SLOTS,conservativeSlots(stackedDocSlots(300)),conservativeSlots(V2_LOWER)];
    for(const slots of candidates)if(fitsEvidence(slots,base.protected))return {...base,slots,safeTrialStatus:'V2_OBSERVED_CROP'};
  }
  if(w>h){
    // A full-width 16:9 original fits at 607.5px. Panoramas are never
    // stretched. Taller originals retain the old layout if loss exceeds 10%.
    const stage=[0,517,1080,1124],pixels=containPixels(stage,dims);
    const original=containPixels([0,480,1080,1380],dims);
    const area=(r:readonly number[])=>(r[2]-r[0])*(r[3]-r[1]);
    if(area(pixels)>=.9*area(original)&&fitsEvidence(COMPOSITION_V2_SLOTS,[pixels]))
      return {mode:'CENTERED_INTEGRAL',slots:COMPOSITION_V2_SLOTS,media:pixels,protected:[pixels],
        roiStatus:'FULL_SOURCE_PROTECTED',centeredStage:stage,centeredFit:'contain',safeTrialStatus:'V2_INTEGRAL_SAFE'};
    // E329: keep a wider 3:2 or near-square original without cutting it.
    const stack=conservativeSlots(stackedDocSlots(300));
    const height=Math.min(900,1080*h/w),stageStack=[0,625,1080,625+height];
    const stackedPixels=containPixels(stageStack,dims);
    if(area(stackedPixels)>=.999*area(original)&&fitsEvidence(stack,[stackedPixels]))
      return {mode:'CENTERED_INTEGRAL',slots:stack,media:stackedPixels,protected:[stackedPixels],
        roiStatus:'FULL_SOURCE_PROTECTED',centeredStage:stageStack,centeredFit:'contain',safeTrialStatus:'V2_INTEGRAL_STACKED'};
    // Unknown crop is not accepted as the default for the new opt-in.
    if(base.roiStatus==='UNKNOWN_REVIEW'&&base.centeredFit==='cover')
      return {...base,mode:'CENTERED_INTEGRAL',media:original,protected:[original],
        roiStatus:'FULL_SOURCE_PROTECTED',centeredFit:'contain',safeTrialStatus:'V2_INTEGRAL_UI_PENDING'};
  }
  if(base.roiStatus==='OBSERVED'){
    for(const slots of [COMPOSITION_V2_SLOTS,conservativeSlots(stackedDocSlots(300)),conservativeSlots(V2_LOWER)])
      if(fitsEvidence(slots,base.protected))return {...base,slots,safeTrialStatus:'V2_OBSERVED_TEXT'};
  }
  // Preserve native portrait area. Overlay safety remains UNKNOWN.
  if(base.mode==='PORTRAIT_REVIEW'&&base.roiStatus==='UNKNOWN_REVIEW'&&docRects(COMPOSITION_V2_SLOTS).every(withinProfile))
    return {...base,slots:COMPOSITION_V2_SLOTS,safeTrialStatus:'V2_PORTRAIT_OVERLAY_PENDING'};
  return {...base,safeTrialStatus:'V2_UI_OR_EVIDENCE_PENDING'};
};
// E337: project the already validated positions through their EXACT viewport,
// not through a different 900px stage. Never manufacture a crop or use a
// position calibrated for another aspect ratio. Compare only in private QA.
const observedViewportTrial=(shot:FilmShot,baseline:DocLayout): (DocLayout&{safeTrialStatus:string})|null=>{
  if(!shot.documentary_observed_viewport_trial||!shot.documentary_composition_v2||
      shot.type!=='video'||shot.documentary_integral_required||shot.video_context_layout==='quadro_integral'||
      !shot.documentary_roi_points?.length||!shot.framing_positions?.length)return null;
  const dims=shot.source_dimensions;
  if(!dims||dims.length!==2||!dims.every(v=>Number.isFinite(v)&&v>0)||dims[0]<=dims[1])return null;
  if(shot.documentary_viewport&&!['4:5','1:1'].includes(shot.documentary_viewport))return null;
  const height=shot.documentary_viewport==='4:5'?1350:shot.documentary_viewport==='1:1'?1080:1920;
  const center=(H-height)/2;
  const area=(r:readonly number[])=>(r[2]-r[0])*(r[3]-r[1]);
  // Material gain over current layout. Preserve center when possible, limit
  // vertical offset to 180px (9.4% of canvas) and report the actual geometry.
  if(W*height<1.15*area(baseline.media))return null;
  const offsets=[0,-30,30,-60,60,-90,90,-120,120,-150,150,-180,180];
  for(const offset of offsets){
    const top=center+offset;
    if(top<0||top+height>H)continue;
    const stage=[0,top,W,top+height],boxes=documentaryProtected(shot,stage);
    if(!boxes||!boxes.length||!boxes.every(b=>b[0]>=stage[0]&&b[1]>=stage[1]&&b[2]<=stage[2]&&b[3]<=stage[3]))continue;
    for(const slots of [COMPOSITION_V2_SLOTS,conservativeSlots(stackedDocSlots(300)),conservativeSlots(V2_LOWER)]){
      if(!fitsEvidence(slots,boxes))continue;
      return {mode:'CENTERED_CROP_OBSERVED',slots,media:stage,protected:boxes,roiStatus:'OBSERVED',
        centeredStage:stage,centeredFit:'cover',safeTrialStatus:'V3_OBSERVED_VIEWPORT'};
    }
  }
  return null;
};
// E340: compare a bounded upper-center target instead of accepting the
// first legal offset. No new crop or change of scale, source or camera.
const balancedViewportTrial=(shot:FilmShot,base:DocLayout,v3:DocLayout&{safeTrialStatus?:string}): (DocLayout&{safeTrialStatus:string})|null=>{
  if(!shot.documentary_balance_trial||v3.safeTrialStatus!=='V3_OBSERVED_VIEWPORT'||!v3.centeredStage)return null;
  const height=v3.centeredStage[3]-v3.centeredStage[1],oldCenter=(v3.media[1]+v3.media[3])/2;
  const desired=930; // upper-center by 30px; never a universal aesthetic proof
  const compact:DocSlots={brand:[150,300,442,332],section:[452,300,760,337],
    source:[150,341,760,421],subtitle:[150,425,760,493]};
  const compactStack:DocSlots={brand:[150,300,500,332],section:[150,339,760,376],
    subtitle:[150,380,760,452],source:[150,456,760,536]};
  const lanes=[COMPOSITION_V2_SLOTS,conservativeSlots(stackedDocSlots(300)),conservativeSlots(V2_LOWER),compact,compactStack];
  // Compact title is a private candidate, not permission to truncate.
  // Keep its full text and existing font floors; QA measures real glyphs.
  const title=(shot.lead||'').trim();
  const candidates:{layout:DocLayout&{safeTrialStatus:string};score:number;lane:number;top:number}[]=[];
  const center=(H-height)/2;
  for(let offset=-180;offset<=180;offset+=15){
    const top=center+offset,mid=top+height/2;
    if(top<0||top+height>H||mid>1080||oldCenter-mid<60)continue;
    const stage=[0,top,W,top+height],boxes=documentaryProtected(shot,stage);
    if(!boxes?.length||!boxes.every(b=>b[0]>=stage[0]&&b[1]>=stage[1]&&b[2]<=stage[2]&&b[3]<=stage[3]))continue;
    for(const [lane,slots] of lanes.entries()){
      if(lane===3&&title.length>20)continue;
      if(!fitsEvidence(slots,boxes))continue;
      const rects=docRects(slots);
      if(rects.some((a,i)=>rects.slice(i+1).some(b=>intersects(a,b))))continue;
      const score=Math.abs(mid-desired)+(lane>=3?15:0);
      candidates.push({score,lane,top,layout:{...v3,slots,media:stage,protected:boxes,
        centeredStage:stage,safeTrialStatus:'V4_BALANCED_VIEWPORT'}});
    }
  }
  candidates.sort((a,b)=>a.score-b.score||a.lane-b.lane||a.top-b.top);
  return candidates[0]?.layout??null;
};
const reportedFactLayout=(shot:FilmShot,layout:DocLayout&{safeTrialStatus?:string}): (DocLayout&{safeTrialStatus:string})|null=>{
  const f=shot.documentary_reported_fact;
  if(!f||f.schema!=='coringa.reported.fact.private.v1'||f.publish!==false||shot.type!=='video'||!shot.documentary_integral_required||
      !Number.isFinite(f.at)||f.at<0||f.at>=shot.end-shot.start||!f.value||f.value.length>24||!f.scope||f.scope.length>72||
      !f.authority||f.authority.length>60||!/^https:\/\//.test(f.url)||!shot.asset?.includes(f.sha256)||!/^[a-f0-9]{64}$/.test(f.sha256))return null;
  if(layout.roiStatus!=='FULL_SOURCE_PROTECTED'||layout.centeredFit!=='contain')return null;
  const slots:DocSlots={brand:[150,300,500,332],section:[150,340,760,413],source:[150,420,760,513],subtitle:[150,1128,760,1238]};
  // Data occupies empty header, not pixels of the original or a subtitle lane.
  if(!fitsEvidence(slots,[Array.from(layout.media)])||docRects(slots).some((a,i)=>docRects(slots).slice(i+1).some(b=>intersects(a,b))))return null;
  return {...layout,slots,safeTrialStatus:'E342_REPORTED_FACT_LANE'};
};
const existingDocumentaryLayout=(shot:FilmShot):DocLayout&{safeTrialStatus?:string}=>{
  const base=baseDocumentaryLayout(shot);
  if(shot.documentary_composition_v2){
    const baseline=compositionV2(shot,base);
    const fact=reportedFactLayout(shot,baseline);
    if(fact)return fact;
    const expanded=observedViewportTrial(shot,baseline);
    if(!shot.documentary_balance_trial)return expanded??baseline;
    // Keep a proven balanced expansion if possible; otherwise prefer the
    // integral baseline rather than silently accepting a low candidate.
    if(expanded){
      if((expanded.media[1]+expanded.media[3])/2<=990)return expanded;
      return balancedViewportTrial(shot,baseline,expanded)??baseline;
    }
    return baseline;
  }
  if(!shot.documentary_safe_trial)return base;
  const candidates:DocSlots[]=[UI_TRIAL,{...UI_TRIAL,subtitle:[150,490,760,600]}];
  for(const slots of candidates){
    if(docRects(slots).every(r=>base.protected.every(b=>!intersects(r,b))))
      return {...base,slots,safeTrialStatus:'CANDIDATE_GEOMETRY'};
  }
  return {...base,safeTrialStatus:'BLOCKED_EVIDENCE'};
};
// E386: typography only, no change to source geometry or published safety profile.
const TAIWAN_TEXT:DocSlots={brand:[64,300,690,356],section:[64,370,1008,440],
  subtitle:[64,1190,906,1340],source:[64,1350,906,1438]};
const CLEAN_TEXT:DocSlots={brand:[66,300,690,356],section:[66,370,1008,440],
  subtitle:[66,1190,905,1340],source:[66,1350,905,1438]};
const TAIWAN_STAT_RECT=[66,370,905,507] as const;
const cleanCredit=(shot:FilmShot)=>Boolean(shot.documentary_clean_credit);
const taiwanDocumentaryLayout=(shot:FilmShot):DocLayout&{safeTrialStatus?:string}=>{
  const base=existingDocumentaryLayout(shot);
  if(!shot.documentary_taiwan_typography_trial)return base;
  if(shot.documentary_dense_reference){
    if(shot.type!=='photo'||shot.photo_framing!=='integral'||shot.photo_crop_preview||shot.documentary_static_reveal||shot.documentary_comparison_panel||cleanCredit(shot)||!shot.source_dimensions)throw Error('E403-DENSE-REFERENCE-CONTRACT');
    const kept=protectedTaiwanSlots([base.media],true);
    if(kept)return {...base,slots:kept,protected:[Array.from(base.media)],roiStatus:'FULL_SOURCE_PROTECTED',subtitleFont:60,safeTrialStatus:'E403_TAIWAN_PROTECTED_PENDING'};
    const d=denseReferenceStage(shot.source_dimensions);
    if(!d)throw Error('E403-DENSE-REFERENCE-GEOMETRY');
    return {...base,mode:'CENTERED_INTEGRAL',slots:d.slots,media:d.media,protected:[Array.from(d.media)],roiStatus:'FULL_SOURCE_PROTECTED',centeredStage:d.stage,centeredFit:'contain',separateStage:undefined,subtitleFont:60,safeTrialStatus:'E403_TAIWAN_DENSE_REFLOW_PENDING'};
  }
  const protectedFallback=(credit:boolean):DocLayout&{safeTrialStatus?:string}=>{
    const slots=protectedTaiwanSlots(base.protected,credit);
    return slots?{...base,slots,subtitleFont:60,safeTrialStatus:'E403_TAIWAN_PROTECTED_PENDING'}:{...base,taiwanTrialBlocked:'PROTECTED_REGION'};
  };
  // E388.1: the attributed numeric lane must share the approved typography.
  // Keep the full-source evidence protection and exact media geometry.
  if(shot.documentary_fact_motion_trial&&shot.documentary_reported_fact&&cleanCredit(shot)){
    if(base.safeTrialStatus!=='E342_REPORTED_FACT_LANE'||
      [CLEAN_TEXT.brand,[66,346,206,351],Array.from(TAIWAN_STAT_RECT),CLEAN_TEXT.subtitle].some(r=>base.protected.some(q=>intersects(r,q))))
      throw new Error('E3881-FACT-TAIWAN-GEOMETRY '+shot.id);
    return {...base,slots:CLEAN_TEXT,subtitleFont:shot.documentary_overlay_trial??60,
      safeTrialStatus:'E3881_TAIWAN_FACT_PENDING'};
  }
  if(shot.documentary_reported_fact||shot.documentary_static_reveal?.detail_zoom||shot.documentary_comparison_panel)
    return {...base,taiwanTrialBlocked:'SPECIALIZED_LANE'};
  // E408: reuse the original reviewed photographic crop, projecting the
  // essential region through the exact candidate viewport before laying text.
  const photo=shot.photo_crop_preview;
  const b=photo?.essential_screen;
  if(shot.type==='photo'&&photo?.status==='PRIVATE_CANDIDATE_REVIEW_PENDING'&&
     b?.length===4&&b.every(Number.isFinite)&&
     photo.position?.length===2&&photo.position.every(v=>Number.isFinite(v)&&v>=0&&v<=1)){
    const chosen=maximumObservedViewport(photo.height,base.media,stage=>{
      return [expandBox([b[0],b[1]+stage[1],b[2],b[3]+stage[1]],12)];
    },!cleanCredit(shot),Boolean(shot.lead?.trim()||shot.documentary_opening_title),shot.documentary_cinema_style===true);
    if(chosen)return {...base,mode:'CENTERED_CROP_OBSERVED',media:chosen.stage,
      protected:chosen.protected.map(b=>Array.from(b)),slots:chosen.slots,
      roiStatus:'OBSERVED',centeredStage:chosen.stage,centeredFit:'cover',separateStage:undefined,
      ordinaryOverlayReview:true,subtitleFont:68,safeTrialStatus:'E388_TAIWAN_OVERLAY_PENDING'};
  }
  // E405 A: use the largest already validated aspect ratio, not an older
  // 900px text-driven stage. Never infer a crop from missing observations.
  if(shot.type==='video'&&!shot.documentary_integral_required&&shot.video_context_layout==='recorte_relacional_seguro'&&shot.documentary_roi_points?.length&&shot.framing_positions?.length){
    const credit=!cleanCredit(shot);
    const height=shot.documentary_viewport==='4:5'?1350:shot.documentary_viewport==='1:1'?1080:1920;
    const chosen=maximumObservedViewport(height,base.media,stage=>documentaryProtected(shot,stage),credit,Boolean(shot.lead?.trim()||shot.documentary_opening_title),shot.documentary_cinema_style===true);
    if(chosen)return {...base,mode:'CENTERED_CROP_OBSERVED',media:chosen.stage,protected:chosen.protected.map(b=>Array.from(b)),slots:adaptiveTaiwanCaption(chosen.stage,chosen.protected,chosen.slots,credit,true),roiStatus:'OBSERVED',centeredStage:chosen.stage,centeredFit:'cover',separateStage:undefined,ordinaryOverlayReview:true,subtitleFont:60,safeTrialStatus:'E388_TAIWAN_OVERLAY_PENDING'};
    // Positions were calculated for the selected aspect, not for the old 900px stage.
    // If text and ROI cannot coexist, preserve the complete source instead of a mismatched crop.
    const integral=shot.source_dimensions?maximumIntegralStage(shot.source_dimensions,credit,true):null;
    if(integral)return {...base,mode:'CENTERED_INTEGRAL',slots:integral.slots,media:integral.media,protected:[Array.from(integral.media)],roiStatus:'FULL_SOURCE_PROTECTED',centeredStage:integral.stage,centeredFit:'contain',separateStage:undefined,subtitleFont:60,safeTrialStatus:'E403_TAIWAN_PROTECTED_PENDING'};
    return {...base,taiwanTrialBlocked:'PROTECTED_REGION'};
  }
  // For reviewed integral landscape stills, try full source width before
  // allowing text over unobserved image content. No crop or aspect distortion.
  if(cleanCredit(shot)&&!shot.photo_crop_preview&&shot.source_dimensions&&((shot.type==='photo'&&shot.photo_framing==='integral')||(shot.type==='video'&&base.centeredFit==='contain'))){
    const [w,h]=shot.source_dimensions;
    if(w>=h&&h>0){
      const chosen=maximumIntegralStage([w,h],false,true);
      if(chosen)return {...base,mode:'CENTERED_INTEGRAL',slots:chosen.slots,media:chosen.media,protected:[Array.from(chosen.media)],roiStatus:'FULL_SOURCE_PROTECTED',centeredStage:chosen.stage,centeredFit:'contain',separateStage:undefined,subtitleFont:60,safeTrialStatus:'E403_TAIWAN_PROTECTED_PENDING'};
    }
  }
  if(cleanCredit(shot)&&shot.documentary_overlay_trial){
    // No geometry change. A whole-image protection envelope is not an
    // observed critical ROI. Preserve observed boxes and flag unknown action.
    const critical=base.roiStatus==='OBSERVED'?base.protected:[];
    const options:DocSlots[]=[CLEAN_TEXT,{...CLEAN_TEXT,subtitle:[66,1345,905,1495]},
      {...CLEAN_TEXT,subtitle:[66,1100,905,1250]}];
    const slots=options.find(s=>[s.brand,s.section,s.subtitle,[66,346,206,351]].every(r=>critical.every(q=>!intersects(r,q))));
    if(!slots)return protectedFallback(false);
    return {...base,slots,ordinaryOverlayReview:true,subtitleFont:shot.documentary_overlay_trial,
      safeTrialStatus:'E388_TAIWAN_OVERLAY_PENDING'};
  }
  if(cleanCredit(shot)){
    const slots=CLEAN_TEXT;
    const rects=[slots.brand,slots.section,slots.subtitle,[66,346,206,351]];
    const dims=shot.source_dimensions;
    // Reflow entire landscape source between header and subtitle, no crop.
    // For unknown review crops restore all source pixels; observed crop
    // stays intact only when its protected region and viewport fit.
    if(dims&&dims.every(v=>Number.isFinite(v)&&v>0)&&dims[0]>dims[1]){
      if(base.centeredFit==='cover'&&base.roiStatus==='OBSERVED'){
        if(rects.some(r=>intersects(r,base.media)))return protectedFallback(false);
        return {...base,slots,safeTrialStatus:'E387_TAIWAN_CLEAN_PENDING'};
      }
      const height=Math.min(724,1080*dims[1]/dims[0]);
      const stage=[0,454,1080,454+height];
      const media=containPixels(stage,dims);
      if(rects.some(r=>intersects(r,media)))throw new Error('E387-LANDSCAPE-GEOMETRY');
      return {...base,mode:'CENTERED_INTEGRAL',slots,media,protected:[media],roiStatus:'FULL_SOURCE_PROTECTED',
        separateStage:undefined,centeredStage:stage,centeredFit:'contain',safeTrialStatus:'E387_TAIWAN_CLEAN_PENDING'};
    }
    if(rects.some(r=>base.protected.some(b=>intersects(r,b))))return protectedFallback(false);
    return {...base,slots,safeTrialStatus:'E387_TAIWAN_CLEAN_PENDING'};
  }
  const rects=[TAIWAN_TEXT.brand,TAIWAN_TEXT.section,TAIWAN_TEXT.subtitle,TAIWAN_TEXT.source,[64,346,204,351]];
  if(rects.some(r=>base.protected.some(b=>intersects(r,b))))
    return protectedFallback(true);
  return {...base,slots:TAIWAN_TEXT,safeTrialStatus:'E386_TAIWAN_UI_REVIEW_PENDING'};
};
const unifiedLayout=(shot:FilmShot,base:DocLayout&{safeTrialStatus?:string},credit:boolean):DocLayout&{safeTrialStatus?:string}=>{
  if(shot.documentary_art_direction!=='E407_UNIFIED_PRIVATE'||!taiwanText(base)||base.taiwanTrialBlocked||shot.documentary_motion_supplement||shot.documentary_observed_focus||shot.documentary_reported_fact||shot.documentary_static_reveal||shot.documentary_comparison_panel||shot.documentary_chart_trial||shot.documentary_causal_stage)return base;
  const known=base.roiStatus==='OBSERVED';
  const blockers=known?base.protected:base.roiStatus==='FULL_SOURCE_PROTECTED'?[base.media]:[];
  if(!blockers.length)return base;
  const slots=unifiedTaiwanSlots(base.media,blockers,base.slots,credit,Boolean(shot.documentary_opening_title||shot.lead),known);
  return {...base,slots,subtitleFont:Math.max(base.subtitleFont??60,68)};
};
// Compact, repeatable text lanes. Never move source or cover an unknown/essential ROI.
const cinemaTextSlots=(base:DocLayout,credit:boolean,hasSection:boolean):DocSlots=>{
  const blockers=base.roiStatus==='OBSERVED'?base.protected:[base.media];
  const fixed=[64,1210,906,1430];
  const heads=[{brand:[64,300,550,342],section:[64,352,906,414]},
    {brand:[base.slots.brand[0],base.slots.brand[1],Math.min(base.slots.brand[2],base.slots.brand[0]+486),Math.min(base.slots.brand[3],base.slots.brand[1]+42)],section:base.slots.section},
    {brand:base.slots.brand,section:base.slots.section}];
  const safe=(boxes:readonly (readonly number[])[])=>boxes.every((r,i)=>r[0]>=0&&r[1]>=0&&r[2]<=1080&&r[3]<=1920&&r[0]<r[2]&&r[1]<r[3]&&
    blockers.every(b=>!intersects(r,b))&&boxes.slice(i+1).every(b=>!intersects(r,b)));
  for(const subtitle of [fixed,base.slots.subtitle])for(const head of heads){
    const slots={...head,subtitle,source:base.slots.source};
    if(safe([...(hasSection?[head.brand,[head.brand[0],head.brand[3]+4,head.brand[0]+140,head.brand[3]+9],head.section]:[]),subtitle,...(credit?[slots.source]:[])]))return slots;
  }
  return base.slots;
};
// Factual comparison/reveal/pointer graphics own their geometry; everything else uses the single screen authority.
const telaAtiva=(s:FilmShot)=>Boolean(s.documentary_tela_e414&&!s.documentary_static_reveal&&!s.documentary_observed_focus&&!s.documentary_comparison_panel&&
  !s.documentary_motion_supplement&&!s.documentary_reported_fact&&!s.documentary_causal_stage&&!s.documentary_chart_trial&&!s.graphic_original);
// Full-bleed media: only the opening title or a factual reveal may sit over it.
const TELA_SLOTS:DocSlots={brand:[64,226,550,268],section:[64,284,960,520],subtitle:[64,1330,906,1480],source:[64,1540,906,1580]} as unknown as DocSlots;
const documentaryLayout=(shot:FilmShot)=>{
  // E411: an empty caption band must not push the original towards the top.
  // This opt-in is silent-only, full-source, with credits outside the media.
  if(shot.documentary_silent_integral_e411&&shot.source_dimensions){
    const g=silentIntegralLayoutE411(shot.source_dimensions,Boolean(shot.documentary_opening_title));
    if(!g)throw Error('E411-SILENT-INTEGRAL-LAYOUT '+shot.id);
    return {mode:'CENTERED_INTEGRAL',slots:g.slots,media:g.stage,protected:[g.stage],
      roiStatus:'FULL_SOURCE_PROTECTED',centeredStage:g.stage,centeredFit:'contain',
      safeTrialStatus:'E411_SILENT_INTEGRAL_PENDING',subtitleFont:60} as DocLayout&{safeTrialStatus:string};
  }
  if(telaAtiva(shot))return {mode:'PORTRAIT_REVIEW',slots:TELA_SLOTS,media:[0,0,1080,1920],protected:[],roiStatus:'OBSERVED',
    ordinaryOverlayReview:true,safeTrialStatus:'E388_TAIWAN_OVERLAY_PENDING',subtitleFont:60} as unknown as DocLayout&{safeTrialStatus:string};
  // Special source-contained viewport: the ordinary ROI solver protects the
  // whole ROI, incorrectly requiring a broad surface to fit inside its crop.
  // Here protect the complete displayed square and put text outside it.
  if(shot.documentary_art_direction==='E407_UNIFIED_PRIVATE'&&shot.documentary_surface_e410&&shot.source_dimensions&&shot.asset&&
     !shot.documentary_integral_required&&!shot.documentary_static_reveal&&!shot.documentary_observed_focus&&!shot.documentary_comparison_panel&&
     !shot.documentary_motion_supplement&&!shot.documentary_reported_fact&&!shot.documentary_causal_stage&&!shot.documentary_chart_trial){
    const g=surfaceGeometry(shot.documentary_surface_e410,shot.source_dimensions,shot.asset);
    if(!g)throw Error('E410-SURFACE-GEOMETRY '+shot.id);
    return {mode:'CENTERED_CROP_OBSERVED',slots:g.slots,media:g.stage,protected:[g.stage],roiStatus:'OBSERVED',
      centeredStage:g.stage,centeredFit:'cover',surfacePosition:g.from,safeTrialStatus:'E388_TAIWAN_OVERLAY_PENDING',subtitleFont:60,
      ...(shot.type==='photo'&&shot.end-shot.start>=2.4?{surfacePan:{from:g.from,to:g.to}}:{})} as DocLayout&{safeTrialStatus:string};
  }
  const base=unifiedLayout(shot,taiwanDocumentaryLayout(shot),!cleanCredit(shot));
  const compact=shot.documentary_cinema_style&&taiwanText(base)&&!base.taiwanTrialBlocked&&
    !shot.documentary_motion_supplement&&!shot.documentary_observed_focus&&!shot.documentary_reported_fact&&
    !shot.documentary_static_reveal&&!shot.documentary_comparison_panel&&!shot.documentary_chart_trial&&!shot.documentary_causal_stage
    ?{...base,slots:cinemaTextSlots(base,!cleanCredit(shot),Boolean(shot.documentary_opening_title||shot.evidence==='representative')),subtitleFont:80}:base;
  return protectedPhotoMotion(shot,compact);
};
// Preserve the reserved native map geometry and its baked attribution.
// The real map pixels and platform UI still need a separate visual review.
const atlasTaiwanSlots:DocSlots={...CLEAN_TEXT,subtitle:[66,1260,905,1410]};
const atlasTaiwanLayout:DocLayout&{safeTrialStatus:string}={mode:'STANDARD',slots:atlasTaiwanSlots,media:[0,0,1080,1920],protected:[[150,540,770,1040],[160,1150,760,1240]],roiStatus:'UNKNOWN_REVIEW',subtitleFont:60,safeTrialStatus:'E405_ATLAS_TAIWAN_PENDING'};
const cleanAnimation=(s:FilmShot)=>s.type==='animation_clip'&&['E402_CLEAN_TAIWAN_PRIVATE','E402_EXPANDED_TAIWAN_PRIVATE','E402_REFERENCE_NATIVE_PRIVATE'].includes(s.animation_proof?.clean_layout||'');
const originalCleanAnimationLayout:DocLayout&{safeTrialStatus:string}={mode:'STANDARD',slots:CLEAN_TEXT,media:[0,472.5,1080,1177.5],protected:[[0,472.5,1080,1177.5]],roiStatus:'OBSERVED',subtitleFont:60,safeTrialStatus:'E402_CLEAN_TAIWAN_PRIVATE'};
const expandedCleanSlots:DocSlots={...CLEAN_TEXT,subtitle:[66,1360,905,1510],source:[66,1520,905,1580]};
const expandedCleanLayout:DocLayout&{safeTrialStatus:string}={mode:'STANDARD',slots:expandedCleanSlots,media:[0,450,1080,1350],protected:[[0,450,1080,1350]],roiStatus:'OBSERVED',subtitleFont:60,safeTrialStatus:'E402_EXPANDED_TAIWAN_PRIVATE'};
const referenceNative=(shot:FilmShot)=>shot.animation_proof?.clean_layout==='E402_REFERENCE_NATIVE_PRIVATE';
// Authenticated E448 data renders already contain time, legend, title and
// source. Never cover their pixels with an editorial header or subtitles.
const fullFrameGeoTemporal=(shot:FilmShot)=>{
  if(!referenceNative(shot)||!shot.animation_proof?.renderer.startsWith('geo_temporal_e448_'))return false;
  const e=(animationPolicy.external_candidates as Record<string,{reference_sha256?:string;geo_temporal_review?:{proof_sha256?:string;review_sha256?:string;kind?:string}}>)[shot.animation_proof.renderer];
  return e?.reference_sha256===shot.animation_proof.sha256&&/^[a-f0-9]{64}$/.test(e.geo_temporal_review?.proof_sha256||'')&&/^[a-f0-9]{64}$/.test(e.geo_temporal_review?.review_sha256||'');
};
const fullFrameVector=(shot:FilmShot)=>{
  if(!referenceNative(shot)||!shot.animation_proof?.renderer.startsWith('external_e406_'))return false;
  const e=(animationPolicy.external_candidates as Record<string,{reference_sha256?:string;vector_receipt?:{media?:{video_sha256?:string};publish?:boolean;coverage_credit?:boolean}}>)[shot.animation_proof.renderer];
  return e?.reference_sha256===shot.animation_proof.sha256&&e.vector_receipt?.media?.video_sha256===e.reference_sha256&&e.vector_receipt.publish===false&&e.vector_receipt.coverage_credit===false;
};
// E402: reuse Taiwan, never scale the native animation to make a text lane.
// Lower fallback is only needed when the observed explanatory panel intersects the default caption.
const referenceNativeSlots:DocSlots={...CLEAN_TEXT,subtitle:[66,1345,905,1495]};
const referenceNativeLayout:DocLayout&{safeTrialStatus:string}={mode:'STANDARD',slots:referenceNativeSlots,media:[0,0,1080,1920],protected:[[0,490,1080,1335]],roiStatus:'UNKNOWN_REVIEW',ordinaryOverlayReview:true,subtitleFont:60,safeTrialStatus:'E402_REFERENCE_NATIVE_PRIVATE'};
const baseCleanAnimationLayout=(shot:FilmShot)=>{
  const base=referenceNative(shot)?referenceNativeLayout:shot.animation_proof?.clean_layout==='E402_EXPANDED_TAIWAN_PRIVATE'?expandedCleanLayout:originalCleanAnimationLayout;
  // Registered external source rectangle is bound to the clip's SHA by E213.
  // Never mistake the full padded portrait canvas for the actual content.
  const entries=animationPolicy.external_candidates as Record<string,{source_rect_720?:number[];external_source_rect_1080?:number[];reference_sha256?:string}>;
  const entry=entries[shot.animation_proof?.renderer||''];
  const external=entry?.external_source_rect_1080;
  if(base===expandedCleanLayout&&entry?.reference_sha256===shot.animation_proof?.sha256&&external?.length===4&&external.every(Number.isFinite)){
    const [l,t,r,b]=external;
    if(l>=0&&t>=450&&r<=1080&&b<=1350&&r>l&&b>t){
      const v=shot.documentary_explanatory_focus;
      const stages=v?[v,...(shot.documentary_additional_foci||[])].map(f=>focusViewport(external,f.essential_bbox,f.zoom,1).stage):[external];
      const stage=[l,t,r,Math.max(...stages.map(s=>s[3]))];
      return {...base,media:stage,protected:[stage],slots:adaptiveTaiwanCaption(stage,[stage],base.slots,true),subtitleFont:72};
    }
  }
  const rect=entry?.source_rect_720;
  if(!referenceNative(shot)||entry?.reference_sha256!==shot.animation_proof?.sha256||!rect||rect.length!==4||!rect.every(Number.isFinite))return base;
  const [x,y,w,h]=rect;
  if(x<0||y<300||w<=0||h<=0||x+w>720||y+h>900)return base;
  const media=[x*1.5,y*1.5,(x+w)*1.5,(y+h)*1.5];
  return {...base,protected:[media],slots:adaptiveTaiwanCaption(media,[media],base.slots,false)};
};
const cleanAnimationLayout=(shot:FilmShot)=>unifiedLayout(shot,baseCleanAnimationLayout(shot),!referenceNative(shot));
const TaiwanBrand:React.FC<{slots:DocSlots;overlay?:boolean;compact?:boolean}>=({slots,overlay=false,compact=false})=><><div data-safe-role="brand" style={{...rectStyle(slots.brand),display:'flex',alignItems:'center',fontFamily:'Inter,Arial,sans-serif',fontSize:Math.min(compact?36:74,slots.brand[3]-slots.brand[1]-2,(slots.brand[2]-slots.brand[0])/9.4),lineHeight:1,fontWeight:900,color:OFF_WHITE,letterSpacing:1.2,background:overlay?'rgba(4,11,20,.65)':'transparent',...(compact?{width:'max-content',maxWidth:slots.brand[2]-slots.brand[0]}:{})}}>CORINGA <span style={{color:GOLD,marginLeft:7}}>EXPLICA</span></div><div style={{position:'absolute',left:slots.brand[0],top:slots.brand[3]+4,width:140,height:5,background:GOLD}}/></>;
const taiwanText=(layout:DocLayout&{safeTrialStatus?:string})=>['E402_CLEAN_TAIWAN_PRIVATE','E402_EXPANDED_TAIWAN_PRIVATE','E402_REFERENCE_NATIVE_PRIVATE','E386_TAIWAN_UI_REVIEW_PENDING','E387_TAIWAN_CLEAN_PENDING','E388_TAIWAN_OVERLAY_PENDING','E3881_TAIWAN_FACT_PENDING','E3885_TAIWAN_CHART_PENDING','E403_TAIWAN_PROTECTED_PENDING','E403_TAIWAN_DENSE_REFLOW_PENDING','E405_ATLAS_TAIWAN_PENDING'].includes(layout.safeTrialStatus||'');
// E309: bracket the observed static detail, never shade or paint its pixels.
 // Project through the ACTUAL selected photo viewport, including crop fallback.
const detailScreenBox=(shot:FilmShot,layout:DocLayout):number[]|null=>{
  const d=shot.documentary_detail_roi;
  if(shot.type!=='photo'||!d||d.status!=='PRIVATE_DETAIL_REVIEW_PENDING'||!normalizedBox(d.bbox)||
      !/^[a-f0-9]{64}$/.test(d.sha256)||!d.revisao_id)return null;
  const [x,y,r,b]=layout.media;
  let ox=x,oy=y,sw=r-x,sh=b-y;
  if(layout.centeredFit==='cover'){
    const dims=shot.source_dimensions,crop=shot.photo_crop_preview;
    if(!dims||!crop||!dims.every(v=>Number.isFinite(v)&&v>0))return null;
    const scale=Math.max(sw/dims[0],sh/dims[1]);
    const w=dims[0]*scale,h=dims[1]*scale;
    ox-=(w-sw)*crop.position[0];oy-=(h-sh)*crop.position[1];sw=w;sh=h;
  }
  const q=d.bbox;
  const inner=[ox+q[0]*sw,oy+q[1]*sh,ox+q[2]*sw,oy+q[3]*sh];
  const outer=expandBox(inner,14);
  // Brackets need enough visible pixels and must not meet text or canvas edge.
  if(inner[2]-inner[0]<36||inner[3]-inner[1]<36||
    outer[0]-4<x||outer[1]-4<y||outer[2]+4>r||outer[3]+4>b||
    docRects(layout.slots).some(t=>intersects(t,expandBox(outer,5))))return null;
  return outer;
};
// E409: only move toward a source-bound reviewed detail, never add generic motion.
const motionBox=(box:readonly number[],origin:readonly number[],scale:number)=>
  box.map((v,i)=>origin[i%2]+(v-origin[i%2])*scale);
const photoMotionScale=(layout:DocLayout,t:number)=>{
  const m=layout.photoMotion;if(!m)return 1;
  const q=clamp((t-m.at)/m.span);
  return 1+(m.gain-1)*q*q*(3-2*q);
};
const protectedPhotoMotion=(shot:FilmShot,base:DocLayout&{safeTrialStatus?:string}):DocLayout&{safeTrialStatus?:string}=>{
  if(shot.type!=='photo'||shot.documentary_art_direction!=='E407_UNIFIED_PRIVATE'||
    base.roiStatus!=='OBSERVED'||base.centeredFit!=='cover'||!base.centeredStage||
    shot.documentary_integral_required||shot.documentary_motion_supplement||shot.documentary_observed_focus||
    shot.documentary_comparison_panel||shot.documentary_reported_fact||shot.documentary_chart_trial||
    shot.documentary_causal_stage||base.taiwanTrialBlocked)return base;
  const reveal=shot.documentary_static_reveal;
  if(reveal&&(reveal.detail_zoom||reveal.panel_focus||reveal.status!=='PRIVATE_STATIC_REVEAL_PENDING'||
    !Number.isFinite(reveal.at)||reveal.at<0||!reveal.label||reveal.label.length>34||
    intersects(base.media,base.slots.section)))return base;
  const detail=reveal?{...reveal,status:'PRIVATE_DETAIL_REVIEW_PENDING'}:shot.documentary_detail_roi;
  if(!detail||!(/^[a-f0-9]{64}$/).test(detail.sha256)||
    !['.jpg','.png','.webp'].some(e=>shot.asset==='film_editorial/'+detail.sha256+e))return base;
  const marked=detailScreenBox({...shot,documentary_detail_roi:detail},base);
  if(!marked)return base;
  const at=reveal?reveal.at:.3,remaining=shot.end-shot.start-at;
  if(remaining<1.35)return base;
  const origin:[number,number]=[(marked[0]+marked[2])/2,(marked[1]+marked[3])/2];
  const media=base.centeredStage;
  if(media.some((v,i)=>Math.abs(v-base.media[i])>.001))return base;
  const blockers=[...base.protected,expandBox(marked,5)];
  const inside=(b:readonly number[])=>b[0]>=media[0]&&b[1]>=media[1]&&b[2]<=media[2]&&b[3]<=media[3];
  // The interpolation is monotonic around one fixed origin. The union of the
  // endpoints conservatively contains every intermediate protected rectangle.
  for(const gain of [1.25,1.18,1.12]){
    const swept=blockers.map(b=>{const end=motionBox(b,origin,gain);return [
      Math.min(b[0],end[0]),Math.min(b[1],end[1]),Math.max(b[2],end[2]),Math.max(b[3],end[3])];});
    if(swept.every(b=>inside(b)&&docRects(base.slots).every(r=>!intersects(r,b))))
      return {...base,protected:swept,photoMotion:{origin,gain,at,span:Math.min(.9,remaining-.45)}};
  }
  return base;
};
const ObservedDetail:React.FC<{shot:FilmShot;layout:DocLayout;t:number;probe?:boolean}>=({shot,layout,t,probe})=>{
  const raw=detailScreenBox(shot,layout);
  const globalTime=shot.documentary_static_reveal?shot.documentary_static_reveal.at+t-.3:t;
  const box=raw&&layout.photoMotion?motionBox(raw,layout.photoMotion.origin,photoMotionScale(layout,globalTime)):raw;
  // Give the establishing view first; short fade-in, no moving target inference.
  const opacity=Math.min(1,Math.max(0,(t-.3)/.3));
  if(probe&&t>.65)console.log('E309_DETAIL '+JSON.stringify({shot:shot.id,box,opacity,media:layout.media}));
  if(!box||opacity<=0)return null;
  // Separate renderer evidence for the canonical static reveal, never a
  // semantic or pixel approval. Legacy E309 logs remain unchanged.
  const reveal=shot.documentary_static_reveal;
  if(probe&&reveal&&!reveal.detail_zoom&&opacity>=.99)console.log('E405_DETAIL '+JSON.stringify({shot:shot.id,at:reveal.at+t-.3,opacity,box,media:layout.media,sha256:reveal.sha256,revisao_id:reveal.revisao_id,label:reveal.label}));
  const [x,y,r,b]=box,k=Math.min(32,(r-x)/3,(b-y)/3);
  const path=`M ${x} ${y+k} V ${y} H ${x+k} M ${r-k} ${y} H ${r} V ${y+k} M ${r} ${b-k} V ${b} H ${r-k} M ${x+k} ${b} H ${x} V ${b-k}`;
  return <svg data-documentary-detail="observed" viewBox="0 0 1080 1920" style={{position:'absolute',inset:0,width:'100%',height:'100%',opacity,pointerEvents:'none'}}>
    <path d={path} fill="none" stroke="#121820" strokeWidth={7}/><path d={path} fill="none" stroke={GOLD} strokeWidth={3}/>
  </svg>;
};
const documentaryPixelRect=(shot:FilmShot):readonly number[]=>documentaryLayout(shot).media;
const documentaryOverlay=(shot:FilmShot,rect:readonly number[])=>intersects(documentaryPixelRect(shot),rect);
// Use the actual browser font metrics and wrapping, not character-count estimates.
// Overflow at the readable floor is a diagnostic for editorial review, never silent ellipsis.
const E408FrameProbe=React.createContext<number|undefined>(undefined);
const MeasuredDocText:React.FC<{role:'section'|'subtitle'|'source';shot:FilmShot;rect:readonly number[];
  text:string;children?:React.ReactNode;probe?:boolean;layoutOverride?:DocLayout&{safeTrialStatus?:string}}>=({role,shot,rect,text,children,probe=false,layoutOverride})=>{
  const host=React.useRef<HTMLDivElement>(null),inner=React.useRef<HTMLDivElement>(null);
  const sampledFrame=React.useContext(E408FrameProbe),frameProbe=sampledFrame!==undefined;
  const measuredLayout=layoutOverride??documentaryLayout(shot);
  const fact=role==='section'&&measuredLayout.safeTrialStatus==='E342_REPORTED_FACT_LANE'&&text===shot.documentary_reported_fact?.value;
  const taiwan=taiwanText(measuredLayout);
  const cinema=shot.documentary_cinema_style===true;
  const size=taiwan?(role==='subtitle'?[cinema?80:Math.max(68,measuredLayout.subtitleFont??63),cinema?56:46]:role==='source'?[21,19]:(shot.documentary_tela_e414||shot.documentary_atlas_taiwan)&&shot.documentary_opening_title?[66,40]:[45,28]):role==='subtitle'?[52,36]:role==='source'?[30,24]:fact?[58,38]:[30,22];
  const overlaps=(r:readonly number[])=>layoutOverride?layoutOverride.protected.some(b=>intersects(b,r)):documentaryOverlay(shot,r);
  const overlay=overlaps(rect);
  const signature=rect.join(',')+'|'+measuredLayout.mode;
  React.useLayoutEffect(()=>{
    const h=host.current,e=inner.current;if(!h||!e)return;
    const range=document.createRange();range.selectNodeContents(e);
    const hr=h.getBoundingClientRect();
    const sx=hr.width/h.clientWidth||1,sy=hr.height/h.clientHeight||1;
    const measure=()=>{
      const rr=range.getBoundingClientRect();
      return [rect[0]+(rr.left-hr.left)/sx,rect[1]+(rr.top-hr.top)/sy,
        rect[0]+(rr.right-hr.left)/sx,rect[1]+(rr.bottom-hr.top)/sy];
    };
    let font=size[0],fits=false,actual:number[]=[];
    for(;font>=size[1];font--){
      e.style.fontSize=font+'px';actual=measure();
      fits=e.scrollHeight<=h.clientHeight&&e.scrollWidth<=h.clientWidth&&
        actual[0]>=rect[0]-1&&actual[1]>=rect[1]-1&&actual[2]<=rect[2]+1&&actual[3]<=rect[3]+1;
      if(fits)break;
    }
    font=Math.max(size[1],font);e.style.fontSize=font+'px';actual=measure();
    const er=e.getBoundingClientRect();
    const painted=[rect[0]+(er.left-hr.left)/sx,rect[1]+(er.top-hr.top)/sy,
      rect[0]+(er.right-hr.left)/sx,rect[1]+(er.bottom-hr.top)/sy];
    const actualOverlay=overlaps(painted);
    const layout=measuredLayout;
    const signatureBackground=document.querySelector('[data-layout-review] [data-documentary-background]')?.getAttribute('data-documentary-background')??null;
    // Soft local contrast for full-height portrait, without a full-width
    // opaque panel; stronger local contrast stays for other layouts.
    const portraitReview=layout.mode==='PORTRAIT_REVIEW';
    e.style.background=cinema&&role==='subtitle'?'transparent':taiwan&&role==='section'?'rgba(6,12,22,.84)':layout.safeTrialStatus==='E405_ATLAS_TAIWAN_PENDING'?'rgba(4,11,20,.78)':actualOverlay?(portraitReview?'linear-gradient(90deg,rgba(4,11,20,.78),rgba(4,11,20,.62))':'rgba(4,11,20,.84)'):'transparent';
    e.style.textShadow=actualOverlay?'0 1px 3px #000':'none';
    h.dataset.docOverlay=actualOverlay?'review':'none';
    h.dataset.roiStatus=layout.roiStatus;
    const evidenceCollision=(!layout.ordinaryOverlayReview||layout.roiStatus==='OBSERVED')&&layout.protected.some(b=>intersects(painted,b));
    const bounds={width:e.scrollWidth,height:e.scrollHeight,slotWidth:h.clientWidth,slotHeight:h.clientHeight,actual,painted,
      actualOverlay,evidenceCollision,unknownEvidenceOverlay:actualOverlay&&(layout.roiStatus==='UNKNOWN_REVIEW'||Boolean(layout.ordinaryOverlayReview&&layout.roiStatus!=='OBSERVED')),layout:layout.mode,roiStatus:layout.roiStatus,protected:layout.protected,signatureBackground,centeredFit:layout.centeredFit??null,safeTrialStatus:layout.safeTrialStatus??null,taiwanTrialBlocked:layout.taiwanTrialBlocked??null};
    h.dataset.docFit=fits?'FIT':'OVERFLOW_REVIEW';h.dataset.docFont=String(font);
    if(probe)console.log('E290_TEXT '+JSON.stringify({shot:shot.id,role,font,fits,overlay,rect,media:layout.media,text,...bounds,...(frameProbe?{frame:sampledFrame,...(role==='subtitle'?{subtitleNodes:document.querySelectorAll('[data-safe-role="subtitle"]').length}:{})}:{})}));
  },[text,role,signature,overlay,shot.id,probe,sampledFrame,frameProbe]);
  return <div ref={host} data-safe-role={role} data-documentary-text={role} data-documentary-credit={role==='source'?'full':undefined}
    data-doc-overlay={overlay?'review':'none'} style={{...rectStyle(rect),display:'flex',alignItems:'center',
      justifyContent:cinema&&role==='subtitle'?'center':'flex-start',textAlign:cinema&&role==='subtitle'?'center':'left',pointerEvents:'none'}}>
    <div ref={inner} style={{width:'fit-content',maxWidth:'100%',boxSizing:'border-box',fontFamily:'Inter,Arial,sans-serif',
      fontWeight:role==='subtitle'?(cinema?800:taiwan?900:850):role==='section'?(cinema?750:taiwan?900:800):500,fontSize:size[0],lineHeight:role==='source'?1.12:role==='section'?1:1.08,
      letterSpacing:taiwan&&role==='subtitle'?(cinema?-.8:-1.5):undefined,
      borderLeft:taiwan&&role==='section'?'6px solid '+GOLD:undefined,
      color:role==='source'?'#DCE3E9':fact?GOLD:OFF_WHITE,whiteSpace:'normal',overflowWrap:cinema&&role==='subtitle'?'normal':'anywhere',
      padding:taiwan&&role==='section'?(cinema?'4px 9px':'10px 17px'):overlay?(role==='section'?'2px 8px':'4px 8px'):'0',background:taiwan&&role==='section'?'rgba(6,12,22,.84)':overlay?'rgba(4,11,20,.84)':'transparent',
      borderRadius:overlay?4:0,textShadow:overlay?'0 1px 3px #000':'none'}}>
      {children??text}
    </div>
  </div>;
};
const pairRects=[[0,405,1080,805],[0,900,1080,1300]];
const pairLayout:DocLayout={mode:'PAIR_REVIEW',slots:DOC_MEDIA,media:[0,405,1080,1300],protected:pairRects,roiStatus:'OBSERVED'};
const pairActive=(shot:FilmShot,t:number)=>Boolean(shot.documentary_comparison_panel&&t-shot.start>=shot.documentary_comparison_panel.at);
const ComparisonPanel:React.FC<{shot:FilmShot;probe?:boolean}>=({shot,probe})=>{
  const pair=shot.documentary_comparison_panel!;
  if(shot.type!=='photo'||pair.schema!=='coringa.comparison.panel.private.v1'||pair.publish!==false||pair.scale_comparable!==false||
      pair.panels.length!==2||pair.panels[0].sha256===pair.panels[1].sha256||pair.panels.some(p=>!normalizedBox(p.crop)||
      !['.jpg','.png','.webp'].some(e=>p.asset==='film_editorial/'+p.sha256+e)||
      !/^[a-f0-9]{64}$/.test(p.sha256)||p.dimensions.length!==2||!p.dimensions.every(v=>Number.isFinite(v)&&v>0)||
      Math.abs((p.crop[2]-p.crop[0])*p.dimensions[0]/((p.crop[3]-p.crop[1])*p.dimensions[1])-2.7)>.001))
    throw new Error('E312-PAIR-CONTRACT');
  return <AbsoluteFill data-layout-review="PAIR_REVIEW" style={{background:'#000000'}}>
    <SignatureBackground/>
    <div style={{...rectStyle(DOC_MEDIA.brand),display:'flex',alignItems:'center',fontFamily:'Inter,Arial,sans-serif',fontSize:30,fontWeight:850,color:OFF_WHITE,letterSpacing:1}}>
      CORINGA <span style={{color:GOLD,marginLeft:7}}>EXPLICA</span>
    </div>
    <div style={{position:'absolute',left:120,top:339,width:130,height:3,background:GOLD}}/>
    <MeasuredDocText role="section" shot={shot} rect={DOC_MEDIA.section} text={(pair.criterion+' · SEM ESCALA COMUM').toUpperCase()} layoutOverride={pairLayout} probe={probe}/>
    {pair.panels.map((p,i)=>{
      const [x,y,r,b]=p.crop,w=1080/(r-x),h=400/(b-y),rect=pairRects[i];
      return <React.Fragment key={p.sha256}>
        <div data-pair-panel={i} style={{...rectStyle(rect),overflow:'hidden'}}>
          <Img src={staticFile(p.asset)} style={{position:'absolute',left:-x*w,top:-y*h,width:w,height:h}}/>
        </div>
        <MeasuredDocText role="section" shot={shot} rect={[120,rect[3]+3,760,rect[3]+36]} text={p.label.toUpperCase()} layoutOverride={pairLayout} probe={probe}/>
        <MeasuredDocText role="source" shot={shot} rect={[120,rect[3]+37,760,Math.min(rect[3]+91,1386)]} text={p.credit} layoutOverride={pairLayout} probe={probe}/>
      </React.Fragment>;
    })}
  </AbsoluteFill>;
};
// E325: source-linked documentary detail; original remains visible, no invented pixels.
const DETAIL_ZOOM_SLOTS={brand:[150,300,500,332],section:[150,335,760,375],source:[150,380,760,445],subtitle:[150,1128,760,1238]} as const;
const detailZoomActive=(shot:FilmShot,t:number)=>Boolean(shot.type==='photo'&&shot.documentary_static_reveal?.detail_zoom===true&&t-shot.start>=shot.documentary_static_reveal.at);
const detailZoomGeometry=(shot:FilmShot)=>{
  const p=shot.documentary_static_reveal,dims=shot.source_dimensions;
  if(!p||p.detail_zoom!==true||p.status!=='PRIVATE_STATIC_REVEAL_PENDING'||!normalizedBox(p.bbox)||
    !dims||dims.length!==2||!dims.every(v=>Number.isFinite(v)&&v>=600)||
    !/^[a-f0-9]{64}$/.test(p.sha256)||!['.jpg','.png','.webp'].some(e=>shot.asset==='film_editorial/'+p.sha256+e)||
    shot.photo_framing!=='integral'||shot.photo_crop_preview||!p.revisao_id||
    !Number.isFinite(p.at)||p.at<.8||p.at>shot.end-shot.start-.8||
    typeof p.label!=='string'||p.label.length>34)throw new Error('E325-DETAIL-CONTRACT');
  const [x,y,r,b]=p.bbox,[w,h]=dims,dw=(r-x)*w,dh=(b-y)*h;
  // E346: exact source panel after a full-image introduction. No new pixels,
  // no invented motion, no comparable-scale claim.
  if(p.panel_focus===true){
    if(!['SCHEME','MAP'].includes(p.panel_kind||'')||p.at<.8||(r-x)*(b-y)>.45)throw Error('E346-PANEL-CONTRACT');
    const detail=containPixels([0,450,1080,1116],[dw,dh]);
    const scale=(detail[2]-detail[0])/dw,previousScale=Math.min(1080/w,900/h);
    if(scale/previousScale<1.4||Math.min(detail[2]-detail[0],detail[3]-detail[1])<300||
       Math.abs(scale/previousScale-(p.detail_gain??0))>.001)throw Error('E346-PANEL-GAIN');
    const layout:DocLayout={mode:'DETAIL_ZOOM_REVIEW',slots:DETAIL_ZOOM_SLOTS,media:detail,protected:[detail],roiStatus:'OBSERVED'};
    return {overview:containPixels([0,450,1080,800],dims),detail,scale,layout};
  }
  const overview=containPixels([0,450,1080,800],dims);
  const detail=containPixels([150,840,770,1120],[dw,dh]);
  const scale=(detail[2]-detail[0])/dw,previousScale=Math.min(1080/w,900/h);
  if(scale/previousScale<1.1||Math.min(detail[2]-detail[0],detail[3]-detail[1])<100||
     Math.abs(scale/previousScale-(p.detail_gain??0))>.001)throw new Error('E325-DETAIL-GAIN');
  const layout:DocLayout={mode:'DETAIL_ZOOM_REVIEW',slots:DETAIL_ZOOM_SLOTS,media:[0,450,1080,1120],protected:[overview,detail],roiStatus:'OBSERVED'};
  return {overview,detail,scale,layout};
};
const StaticDetailZoom:React.FC<{shot:FilmShot;probe?:boolean}>=({shot,probe})=>{
  const p=shot.documentary_static_reveal!,dims=shot.source_dimensions!,{overview,detail,scale,layout}=detailZoomGeometry(shot);
  const [x,y,r,b]=p.bbox,[w,h]=dims;
  const ow=overview[2]-overview[0],oh=overview[3]-overview[1];
  if(p.panel_focus===true)return <AbsoluteFill data-layout-review="DETAIL_ZOOM_REVIEW" style={{background:'#000000'}}>
    <SignatureBackground/>
    <div style={{...rectStyle(DETAIL_ZOOM_SLOTS.brand),display:'flex',alignItems:'center',fontFamily:'Inter,Arial,sans-serif',fontSize:30,fontWeight:850,color:OFF_WHITE}}>CORINGA <span style={{color:GOLD,marginLeft:7}}>EXPLICA</span></div>
    <MeasuredDocText role="section" shot={shot} rect={DETAIL_ZOOM_SLOTS.section} text={p.label} layoutOverride={layout} probe={probe}/>
    <MeasuredDocText role="source" shot={shot} rect={DETAIL_ZOOM_SLOTS.source} text={(p.panel_kind==='SCHEME'?'Recorte do esquema · sem escala · ':'Recorte do mapa · ')+(shot.source_display||shot.source)} layoutOverride={layout} probe={probe}/>
    <div data-detail-zoom="source-panel" style={{...rectStyle(detail),overflow:'hidden'}}>
      <Img src={staticFile(shot.asset!)} style={{position:'absolute',left:-x*w*scale,top:-y*h*scale,width:w*scale,height:h*scale}}/>
    </div>
  </AbsoluteFill>;
  return <AbsoluteFill data-layout-review="DETAIL_ZOOM_REVIEW" style={{background:'#000000'}}>
    <SignatureBackground/>
    <div style={{...rectStyle(DETAIL_ZOOM_SLOTS.brand),display:'flex',alignItems:'center',fontFamily:'Inter,Arial,sans-serif',fontSize:30,fontWeight:850,color:OFF_WHITE}}>CORINGA <span style={{color:GOLD,marginLeft:7}}>EXPLICA</span></div>
    <MeasuredDocText role="section" shot={shot} rect={DETAIL_ZOOM_SLOTS.section} text={p.label} layoutOverride={layout} probe={probe}/>
    <MeasuredDocText role="source" shot={shot} rect={DETAIL_ZOOM_SLOTS.source} text={'Contexto · '+(shot.source_display||shot.source)} layoutOverride={layout} probe={probe}/>
    <div data-detail-overview="full-original" style={{...rectStyle(overview),overflow:'hidden'}}>
      <Img src={staticFile(shot.asset!)} style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'contain'}}/>
      <div style={{position:'absolute',left:x*ow,top:y*oh,width:(r-x)*ow,height:(b-y)*oh,border:'3px solid #E9B949',boxSizing:'border-box'}}/>
    </div>
    <MeasuredDocText role="section" shot={shot} rect={[150,804,760,836]} text="DETALHE AMPLIADO DA FONTE" layoutOverride={layout} probe={probe}/>
    <div data-detail-zoom="source-pixels" style={{...rectStyle(detail),overflow:'hidden'}}>
      <Img src={staticFile(shot.asset!)} style={{position:'absolute',left:-x*w*scale,top:-y*h*scale,width:w*scale,height:h*scale}}/>
    </div>
  </AbsoluteFill>;
};
const Body: React.FC<{shot: FilmShot;p:number;t:number;portrait?:boolean;mediaFirst?:boolean;photoHero?:boolean}> = ({shot,p,t,portrait=false,mediaFirst=false,photoHero=false}) => {
  if(shot.documentary_recovery_preview){
    const r=shot.documentary_recovery_preview;
    return <AbsoluteFill><Sequence from={Math.round(shot.start*30)} durationInFrames={Math.ceil((shot.end-shot.start)*30)}>
      <OffthreadVideo src={staticFile(r.asset)} muted startFrom={Math.round((r.offset_s||0)*30)} style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'contain'}}/>
      <div data-recovery-disclosure style={{position:'absolute',top:1500,left:64,fontFamily:'Inter,Arial,sans-serif',fontSize:30,fontWeight:700,color:'white',textShadow:'0 2px 6px #000,0 0 2px #000'}}>{r.master?'Bordas recriadas por IA':'Reconstituição ilustrativa'}</div>
    </Sequence></AbsoluteFill>;
  }
  if(shot.type==='mechanism' && shot.mechanism==='optical_projection')
    return <OpticalProjection t={t} events={shot.cues || []} portrait={portrait}/>;
  if(shot.type==='mechanism' && shot.mechanism==='lock_explainer')
    return <LockCausal t={t} events={(shot.cues || []).map(c => ({
      at:c.at,label:c.label,action:c.action as 'closed' | 'water_enter' | 'rise' | 'equalize' | 'release' | undefined
    }))} visualMode={portrait?'portrait':'editorial'}/>;
  if(shot.type==='mechanism' && ['lock_cycle','lock_cycle_standalone'].includes(shot.mechanism || ''))
    return <LockCausalCycle t={t} events={shot.cues || []}
      referenceAsset={shot.mechanism==='lock_cycle'?shot.reference_asset:undefined}
      duration={shot.end-shot.start}/>;
  if(shot.type==='mechanism' && shot.mechanism==='lock_causal')
    return <LockCausal t={t} events={(shot.cues || []).map(c => ({
      at:c.at,label:c.label,action: c.action as 'closed' | 'water_enter' | 'rise' | 'equalize' | 'release' | undefined
    }))} referenceAsset={shot.reference_asset}/>;
  if(shot.type==='mechanism'&&shot.mechanism==='lock_filling')
    return <LockFilling p={p}/>;
  if(shot.type==='animation_clip'&&shot.documentary_explanatory_focus){
    const local=Math.round(t*30),seq=[shot.documentary_explanatory_focus,...(shot.documentary_additional_foci||[])];
    const v=seq.find(f=>local>=f.start_frame&&local<f.end_frame)||seq[0],[x,y,r,b]=v.rect,w=r-x,h=b-y;
    const active=local>=v.start_frame&&local<v.end_frame;
    let p=active?Math.max(0,Math.min(1,(local-v.start_frame)/12,(v.end_frame-1-local)/12)):0;
    p=p*p*(3-2*p);
    const camera=focusViewport(v.rect,v.essential_bbox,v.zoom,p),{z,ox,oy}=camera,viewH=camera.h;
    const [l,top,rr,bb]=v.bbox,xx=((l+rr)*w/2-ox)*z,yy=((top+bb)*h/2-oy)*z,rx=(rr-l)*w*z/2+8,ry=(bb-top)*h*z/2+8;
    const side=xx<w/2?1:-1,tip=xx+side*rx,tail=Math.max(20,Math.min(w-20,tip+side*100)),ty=Math.max(20,Math.min(viewH-20,yy-70));
    return <AbsoluteFill><Sequence from={Math.round(shot.start*30)} durationInFrames={Math.ceil((shot.end-shot.start)*30)}>
      <div style={{position:'absolute',left:x,top:y,width:w,height:viewH,overflow:'hidden'}}>
        <OffthreadVideo src={staticFile(shot.asset!)} muted style={{position:'absolute',width:1080*z,height:1920*z,left:-(x+ox)*z,top:-(y+oy)*z}}/>
        {p>.03&&<svg width={w} height={viewH} style={{position:'absolute',inset:0,opacity:p}}><defs><marker id="focus-arrow-e407" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="3" markerHeight="3" orient="auto"><path d="M 0 0 L 10 5 L 0 10 z" fill="#FFD34E"/></marker></defs>{v.mark==='ellipse'?<ellipse cx={xx} cy={yy} rx={rx} ry={ry} fill="none" stroke="#FFD34E" strokeWidth={6}/>:<line x1={tail} y1={ty} x2={tip} y2={yy} stroke="#FFD34E" strokeWidth={7} markerEnd="url(#focus-arrow-e407)"/>}</svg>}
      </div>
    </Sequence></AbsoluteFill>;
  }
  if(shot.type === 'animation_clip' || shot.type === 'atlas_map') {
    // É um MP4 do Formato/PalcoMapa ORIGINAL, com seu próprio raster, créditos,
    // destaques e câmera. Nunca redesenhar mapa, crop ou duplicar títulos.
    return <AbsoluteFill><Sequence from={Math.round(shot.start*30)}
      durationInFrames={Math.ceil((shot.end-shot.start)*30)}>
      <OffthreadVideo src={staticFile(shot.asset || '')} muted
        style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'contain'}}/>
    </Sequence></AbsoluteFill>;
  }
  if(telaAtiva(shot)&&mediaFirst)return <TelaE414 aviso={shot.visualizacao_de_dados?'Visualização de dados de satélite':undefined} tela={shot.documentary_tela_e414!} asset={shot.asset||''} video={shot.type==='video'}
    start={shot.start} end={shot.end} sourceIn={shot.source_in_seconds||0} t={t}/>;
  const docLayout=mediaFirst&&realMedia(shot)?documentaryLayout(shot):undefined;
  if(docLayout?.centeredStage){
    const pan=docLayout.surfacePan,pt=clamp((t-.25)/Math.max(.8,shot.end-shot.start-.65)),pe=pt*pt*(3-2*pt);
    const position=pan?pan.from.map((v,i)=>v+(pan.to[i]-v)*pe):docLayout.surfacePosition?docLayout.surfacePosition:shot.type==='photo'&&docLayout.centeredFit==='cover'&&shot.photo_crop_preview?shot.photo_crop_preview.position:enquadramentoNoTempo(shot.framing_positions,t,shot.focus||[.5,.5]);
    const fit=docLayout.centeredFit||'contain';
    const m=docLayout.photoMotion,scale=photoMotionScale(docLayout,t);
    const style={position:'absolute' as const,inset:0,width:'100%',height:'100%',objectFit:fit,
      objectPosition:fit==='cover'?`${position[0]*100}% ${position[1]*100}%`:'50% 50%',
      ...(m?{transform:`scale(${scale})`,transformOrigin:`${m.origin[0]-docLayout.centeredStage[0]}px ${m.origin[1]-docLayout.centeredStage[1]}px`}:{})};
    return <AbsoluteFill>
      <div data-media-layout="centered-editorial" data-media-fit={fit} data-photo-motion={m?scale:undefined} style={{...rectStyle(docLayout.centeredStage),overflow:'hidden'}}>
        {shot.type==='video'?<Sequence from={Math.round(shot.start*30)} durationInFrames={Math.ceil((shot.end-shot.start)*30)}>
          <OffthreadVideo src={staticFile(shot.asset||'')} muted startFrom={Math.max(0,Math.round((shot.source_in_seconds||0)*30))} style={style}/>
        </Sequence>:<Img src={staticFile(shot.asset||'')} style={style}/>}
      </div>
    </AbsoluteFill>;
  }
  const separateStage=docLayout?.separateStage;
  if(separateStage){
    // Same source/sequence; no crop, no zoom, no duplicate blurred video.
    const stage={...rectStyle(separateStage),overflow:'hidden' as const};
    return <AbsoluteFill>
      <div data-media-layout="integral-protected" style={stage}>
        {shot.type==='video'?<Sequence from={Math.round(shot.start*30)} durationInFrames={Math.ceil((shot.end-shot.start)*30)}>
          <OffthreadVideo src={staticFile(shot.asset||'')} muted startFrom={Math.max(0,Math.round((shot.source_in_seconds||0)*30))}
            style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'contain'}}/>
        </Sequence>:<Img src={staticFile(shot.asset||'')} style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'contain'}}/>}
      </div>
    </AbsoluteFill>;
  }
  if(mediaFirst&&realMedia(shot)&&nativeIntegral(shot)){
    // A native 9:16 is exactly full canvas. Other portrait ratios use maximum
    // contain without distortion or unverified crop. Preserve original frames.
    return <AbsoluteFill data-media-layout="native-portrait-full">
      {shot.type==='video'?<Sequence from={Math.round(shot.start*30)} durationInFrames={Math.ceil((shot.end-shot.start)*30)}>
        <OffthreadVideo src={staticFile(shot.asset||'')} muted startFrom={Math.max(0,Math.round((shot.source_in_seconds||0)*30))}
          style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'contain'}}/>
      </Sequence>:<Img src={staticFile(shot.asset||'')} style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'contain'}}/>}
    </AbsoluteFill>;
  }
  if(shot.type === 'video') {
    if(mediaFirst && shot.documentary_viewport) {
      const height=shot.documentary_viewport==='4:5'?1350:1080;
      if(!['4:5','1:1'].includes(shot.documentary_viewport)||shot.video_context_layout!=='recorte_relacional_seguro')
        throw new Error('E229-VIEWPORT');
      const position=enquadramentoNoTempo(shot.framing_positions,t,shot.focus||[.5,.5]);
      return <AbsoluteFill>
        <div data-media-layout={shot.documentary_viewport} style={{position:'absolute',left:0,top:370,width:1080,height,overflow:'hidden'}}>
          <Sequence from={Math.round(shot.start*30)} durationInFrames={Math.ceil((shot.end-shot.start)*30)}>
            <OffthreadVideo src={staticFile(shot.asset||'')} muted startFrom={Math.max(0,Math.round((shot.source_in_seconds||0)*30))}
              style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'cover',
                objectPosition:`${position[0]*100}% ${position[1]*100}%`}}/>
          </Sequence>
        </div>
      </AbsoluteFill>;
    }
    if(mediaFirst && (shot.video_context_layout==='cena_integral'||shot.video_context_layout==='quadro_integral')) {
      // Preserve all source pixels, but give the shot the FULL canvas width.
      // Integral is an exception for essential context, never the default crop.
      return <AbsoluteFill>
        <div data-media-layout="integral-wide" style={{...rectStyle(integralMediaRect(shot)),overflow:'hidden'}}>
          <Sequence from={Math.round(shot.start*30)} durationInFrames={Math.ceil((shot.end-shot.start)*30)}>
            <OffthreadVideo src={staticFile(shot.asset||'')} muted startFrom={Math.max(0,Math.round((shot.source_in_seconds||0)*30))}
              style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'contain'}}/>
          </Sequence>
        </div>
      </AbsoluteFill>;
    }
    if(shot.video_context_layout==='quadro_integral') {
      // Cameras quadradas de missões, bancadas e registros de processos:
      // preservar o arquivo INTEIRO, sem aplicar object-fit:cover.
      // Nunca falsificar continuidade temporal do original.
      return <AbsoluteFill style={{background:'linear-gradient(180deg,#112536 0%,#07121E 75%,#050A12 100%)'}}>
        <div data-safe-role="visual" style={{...squareStage,
          overflow:'hidden',background:'#061320',border:'2px solid #456273'}}>
          <Sequence from={Math.round(shot.start*30)}
            durationInFrames={Math.ceil((shot.end-shot.start)*30)}>
            <OffthreadVideo src={staticFile(shot.asset || '')} muted
              startFrom={Math.max(0,Math.round((shot.source_in_seconds||0)*30))}
              style={{position:'absolute',width:'100%',height:'100%',objectFit:'contain'}}/>
          </Sequence>
        </div>
      </AbsoluteFill>;
    }
    if(shot.video_context_layout==='cena_integral') {
      // Filme horizontal contextualmente importante: fonte completa preserva
      // pesquisador E equipamento. Não duplique o clipe no fundo desfocado.
      // A horizontalidade é honesta; nunca cortar o conteúdo para preencher 9:16.
      return <AbsoluteFill style={{background:'linear-gradient(180deg,#12293D 0%,#07121E 55%,#050A12 100%)'}}>
        <div data-safe-role="visual" style={{...squareStage,
          overflow:'hidden',background:'#07131D',
          borderTop:'3px solid #456273',borderBottom:'3px solid #456273'}}> 
          <Sequence from={Math.round(shot.start*30)}
            durationInFrames={Math.ceil((shot.end-shot.start)*30)}>
            <OffthreadVideo src={staticFile(shot.asset || '')} muted
              startFrom={Math.max(0,Math.round((shot.source_in_seconds||0)*30))}
              style={{position:'absolute',width:'100%',height:'100%',
                      objectFit:'contain'}}/>
          </Sequence>
        </div>
      </AbsoluteFill>;
    }
    const position=enquadramentoNoTempo(shot.framing_positions,t,shot.focus||[.5,.5]);
    return <AbsoluteFill><Sequence from={Math.round(shot.start * 30)}
      durationInFrames={Math.ceil((shot.end - shot.start) * 30)}>
      <OffthreadVideo src={staticFile(shot.asset || '')} muted
        startFrom={Math.max(0, Math.round((shot.source_in_seconds || 0) * 30))}
        style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'cover',
          objectPosition:`${position[0]*100}% ${position[1]*100}%`,
          filter:'brightness(.98) saturate(1.04)',
          transform:shot.framing_positions?.length?'none':`scale(${shot.video_zoom || 1})`,
          transformOrigin:'50% 30%'}}/>
    </Sequence></AbsoluteFill>;
  }
  if(shot.type === 'comparison' && shot.assetB) {
    const right = clamp((p-.13)/.44);
    return <AbsoluteFill>
      <div style={{position:'absolute',inset:0,overflow:'hidden'}}>{photograph(shot.asset || '',p,shot.focus||[.5,.5],.02)}</div>
      <div style={{position:'absolute',inset:0,clipPath:`inset(0 ${(1-right)*100}% 0 0)`}}>
        {photograph(shot.assetB,p,shot.focusB||[.5,.5],0)}
      </div>
      {right>.04 && <div style={{position:'absolute',left:`${right*100}%`,top:0,bottom:0,width:4,background:GOLD,boxShadow:`0 0 22px ${GOLD}`}}/>}
      <div style={{position:'absolute',top:470,left:42,background:'rgba(5,14,24,.85)',padding:'9px 18px',fontWeight:900,fontSize:31,letterSpacing:1.2,color:OFF_WHITE}}>{shot.compareLabels?.[0] || 'ANTES'}</div>
      {right>.6 && <div style={{position:'absolute',top:470,right:42,background:'rgba(5,14,24,.85)',padding:'9px 18px',fontWeight:900,fontSize:31,letterSpacing:1.2,color:GOLD}}>{shot.compareLabels?.[1] || 'DEPOIS'}</div>}
    </AbsoluteFill>;
  }
  if(shot.type==='photo'&&shot.photo_framing==='integral'&&!shot.graphic_original){
    // Preserve the complete scientific/archival photograph without inventing
    // borders or cutting essential context. The editorial layers remain separate.
    const crop=mediaFirst&&shot.photo_crop_preview?.status==='PRIVATE_CANDIDATE_REVIEW_PENDING'?shot.photo_crop_preview:null;
    if(crop&&[1080,1350].includes(crop.height))return <AbsoluteFill>
      <Img data-media-layout="photo-roi-private-candidate" src={staticFile(shot.asset||'')} style={{position:'absolute',left:0,top:0,width:1080,height:crop.height,objectFit:'cover',objectPosition:`${crop.position[0]*100}% ${crop.position[1]*100}%`}}/>
    </AbsoluteFill>;
    return <AbsoluteFill style={{background:mediaFirst?'transparent':'#08121E',overflow:'hidden'}}>
      <Img data-media-layout={mediaFirst?'integral-photo-adaptive':'integral-photo-legacy'} src={staticFile(shot.asset||'')} style={{...(mediaFirst?rectStyle(integralMediaRect(shot)):{position:'absolute' as const,left:0,top:360,width:1080,height:1110}),objectFit:'contain'}}/>
    </AbsoluteFill>;
  }
  if (shot.type === 'photo' && shot.graphic_original && shot.motion_graphic) {
    return <MotionEditorial data={shot.motion_graphic} p={p}/>;
  }
  if (shot.type === 'photo' && shot.graphic_original) {
    // Infográfico com seus próprios títulos, rótulos e dados. NÃO zoom
    // progressivo: isso cortaria palavras e números no formato vertical.
    return <AbsoluteFill><Img src={staticFile(shot.asset || '')}
      style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'contain'}}/></AbsoluteFill>;
  }
  return <AbsoluteFill>{photograph(shot.asset || '',p,shot.focus||[.5,.5],.01)}</AbsoluteFill>;
};
/** Conteúdo visual real ocupa uma janela protegida; o resto continua
 * como FUNDO cênico, sem afirmar que detalhes nas bordas são essenciais.
 * Mecanismos 2D são reenquadrados pelo tipo de renderizador, nunca pelo tema.
 */
const SafeBody: React.FC<{shot:FilmShot;p:number;t:number;subtitleMode:boolean;portraitExperiment:boolean}> = ({shot,p,t,subtitleMode,portraitExperiment}) => {
  if (portraitExperiment && !subtitleMode && shot.type==='mechanism' &&
      (MECH.native_portrait as readonly string[]).includes(shot.mechanism||'')) {
    // Vertical-first: objetos novos em SVG 620x682; não existe zoom nem crop
    // de uma arte feita para 1080x1920. Toda ação essencial fica na mesma
    // janela segura e a informação do roteiro não é repetida no SVG.
    // O renderer imersivo dispõe de DUAS faixas independentes autorizadas
    // pelos perfis de UI: largo acima de y840; estreito abaixo.
    // Não aplicar a voz: subtitle_mode preserva exclusivamente sua faixa.
    return <AbsoluteFill style={{background:'radial-gradient(ellipse at 46% 53%,#193950,#081B2B 57%,#050F1B 100%)'}}>
      <AbsoluteFill style={{opacity:.11,backgroundSize:'94px 94px',
        backgroundImage:'linear-gradient(to right,#7A9FB4 1px,transparent 1px),linear-gradient(to bottom,#7A9FB4 1px,transparent 1px)'}}/>
      {/* Atmosfera FULL BLEED, sem textos nem atores essenciais:
          aumenta a continuidade visual fora da zona de leitura do app.
          A física, os rótulos e as causas permanecem dentro do palco protegido. */}
      <svg viewBox="0 0 1080 1920" width="100%" height="100%"
        aria-hidden="true" style={{position:'absolute',inset:0,opacity:.37,pointerEvents:'none'}}>
        <defs>
          <linearGradient id="atmospheric-water" x1="0" y1="0" x2="0" y2="1">
            <stop stopColor="#327B95" stopOpacity=".28"/>
            <stop offset="1" stopColor="#102B43" stopOpacity=".06"/>
          </linearGradient>
        </defs>
        {shot.mechanism==='optical_projection'?<g>
          <ellipse cx="530" cy="1560" rx="576" ry="171" fill="#0B3349"
            stroke="#5891AB" strokeWidth="6" opacity=".38"/>
          <ellipse cx="530" cy="1545" rx="535" ry="135" fill="none"
            stroke="#68D8E4" strokeWidth="4" opacity=".28"/>
          {Array.from({length:14},(_,i)=><path key={i}
            d={`M${-60+i*91} 1440 L${-30+i*91} 1680`}
            stroke="#6093AA" strokeWidth="3" opacity=".14"/>)}
          <path d="M36 1684 H1044 M120 1736 H960 M188 1790 H890"
            stroke="#69DDEC" fill="none" strokeWidth="3" opacity=".33"/>
          <path d="M122 1200 V1460 H320 M968 1010 V1450 H850"
            fill="none" stroke="#659AAE" strokeWidth="7" opacity=".30"/>
        </g>:<g>
          <rect x="0" y="1350" width="1080" height="410"
            fill="url(#atmospheric-water)"/>
          {[0,1,2,3,4,5].map(i=><path key={i}
            d={`M-40 ${1390+i*63} Q205 ${1371+i*63} 510 ${1390+i*63} T1120 ${1390+i*63}`}
            fill="none" stroke="#72BFD1" strokeWidth="5" opacity={.13+i*.024}/>)}
          <path d="M35 1760 H1045 M120 1815 H960"
            stroke="#4C829B" strokeWidth="8" opacity=".3"/>
          <path d="M115 1330 V1710 H955 V1330"
            fill="none" stroke="#487489" strokeWidth="10" opacity=".21"/>
        </g>}
      </svg>
      <Body shot={shot} p={p} t={t} portrait/>
    </AbsoluteFill>;
  }
  if (shot.type==='cad_preview' && shot.cad_reflow) {
    const r=shot.cad_reflow;
    const wide=(r.schema==='coringa.cad.hero.private.v1'&&r.viewport.join(',')===HERO.viewport.join(','))||(r.schema==='coringa.cad.hero.balanced.private.v1'&&r.viewport.join(',')===BALANCED.viewport.join(','));
    const old=r.schema==='coringa.cad.reflow.private.v1'&&(r.viewport.join(',')==='50,400,1030,1092'||(shot.cad_transmissao&&r.viewport.join(',')==='50,400,1030,962'));
    if (subtitleMode || (!wide&&!old) || r.publish!==false ||
      ![r.scale,r.tx,r.ty].every(Number.isFinite) || r.scale<.35 || r.scale>(wide?2.4:1.6))
      throw new Error('E31-PRIVATE-REFLOW');
    const [x,y,ex,ey]=r.viewport;
    return <AbsoluteFill style={{background:'radial-gradient(ellipse at 46% 47%,#10202C,#070D14 80%)'}}>
      <div data-cad-experimental-reflow="true"
        style={{position:'absolute',left:x,top:y,width:ex-x,height:ey-y,overflow:'hidden'}}>
        <div style={{position:'absolute',left:r.tx-x,top:r.ty-y,width:1080,height:1920,
          transform:`scale(${r.scale})`,transformOrigin:'top left'}}>
          <Sequence from={Math.round(shot.start*30)}
            durationInFrames={Math.round((shot.end-shot.start)*30)}>
            <OffthreadVideo src={staticFile(shot.asset||'')} muted
              style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'contain'}}/>
          </Sequence>
        </div>
      </div>
    </AbsoluteFill>;
  }
  if (shot.type==='cad_preview') {
    const roi=shot.cad_source_roi;
    if (!roi || roi.join(',')!=='86,288,994,1230' || shot.evidence!=='explainer')
      throw new Error('E28-CAD-ROI-OR-EVIDENCE');
    const [sx,sy,ex,ey]=roi;
    const dw=SAFE.visual[2]-SAFE.visual[0],dh=SAFE.visual[3]-SAFE.visual[1];
    const scale=Math.min(dw/(ex-sx),dh/(ey-sy));
    return <AbsoluteFill style={{background:'#0B1926'}}>
      <div data-safe-role="visual" style={{...safeSlot('visual'),overflow:'hidden'}}>
        <div style={{position:'absolute',left:(dw-(ex-sx)*scale)/2,
          top:(dh-(ey-sy)*scale)/2,width:ex-sx,height:ey-sy,overflow:'hidden',
          transform:`scale(${scale})`,transformOrigin:'top left'}}>
          <div style={{position:'absolute',left:-sx,top:-sy,width:1080,height:1920}}>
            <Sequence from={Math.round(shot.start*30)}
              durationInFrames={Math.round((shot.end-shot.start)*30)}>
              <OffthreadVideo src={staticFile(shot.asset||'')} muted
                style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'contain'}}/>
            </Sequence>
          </div>
        </div>
      </div>
    </AbsoluteFill>;
  }
  if (shot.type==='mechanism') {
    // Fallback conservador para mecanismos que AINDA não possuem reflow
    // vertical nativo; não declarar estes tipos homologados sem inspeção.
    // Bounding boxes vêm do catálogo do componente, nunca do nome do tema.
    const palco=subtitleMode?SAFE.visual:MECH.visual;
    const [sx,sy,ex,ey]=mecanismoFoco(shot,t);
    const dw=palco[2]-palco[0],dh=palco[3]-palco[1];
    const scale=Math.min(dw/(ex-sx),dh/(ey-sy));
    // Enforce both source ROI AND destination safe box. Otherwise headers
    // outside the source bounds bleed into the padded stage and duplicate
    // the public title, despite a green safe-area report.
    const left=(dw-(ex-sx)*scale)/2;
    const top=(dh-(ey-sy)*scale)/2;
    return <AbsoluteFill style={{background:'radial-gradient(ellipse at 50% 54%,#173047,#0B1D2D 52%,#050F1C 100%)'}}>
      <AbsoluteFill style={{opacity:.10,backgroundSize:'94px 94px',
        backgroundImage:'linear-gradient(to right,#7A9FB4 1px,transparent 1px),linear-gradient(to bottom,#7A9FB4 1px,transparent 1px)'}}/>
      <div data-safe-role="visual" style={{...rectStyle(palco),overflow:'hidden'}}>
        <div style={{position:'absolute',left,top,width:ex-sx,height:ey-sy,
          overflow:'hidden',transform:`scale(${scale})`,transformOrigin:'top left'}}>
          <div style={{position:'absolute',left:-sx,top:-sy,width:1080,height:1920}}>
            <Body shot={shot} p={p} t={t}/>
          </div>
        </div>
      </div>
    </AbsoluteFill>;
  }
  if (shot.graphic_original && shot.motion_graphic) {
    // Gráficos autorais conservam o enquadramento anterior até serem
    // certificados separadamente. Não aplicar câmera de mecanismo a dados.
    const scale=.565,sourceY=450;
    const dw=SAFE.visual[2]-SAFE.visual[0],dh=SAFE.visual[3]-SAFE.visual[1];
    const left=(dw-1080*scale)/2;
    const top=-sourceY*scale;
    return <AbsoluteFill style={{background:'#0B1D2D'}}>
      <div data-safe-role="visual" style={{...safeSlot('visual'),overflow:'hidden'}}>
        <div style={{position:'absolute',left,top,width:1080,height:1920,
          transform:`scale(${scale})`,transformOrigin:'top left'}}>
          <Body shot={shot} p={p} t={t}/>
        </div>
      </div>
    </AbsoluteFill>;
  }
  if (shot.type==='comparison' || (shot.type==='photo' && shot.graphic_original)) {
    return <AbsoluteFill style={{background:'#071523'}}>
      <div data-safe-role="visual" style={{...safeSlot('visual'),overflow:'hidden'}}>
        <Body shot={shot} p={p} t={t}/>
      </div>
    </AbsoluteFill>;
  }
  return <Body shot={shot} p={p} t={t}/>;
};
const Caption: React.FC<{text:string; highlighted?:string}> = ({text,highlighted}) => {
  const total=text.replace(/\n/g,' ').length;
  const size=total>53?31:total>40?35:total>26?39:43;
  const parts=highlighted?text.split(highlighted):[text];
  return <div style={{fontFamily:'Inter,Arial,sans-serif',fontSize:size,
    lineHeight:1.07,fontWeight:900,textTransform:'uppercase',
    letterSpacing:-.8,whiteSpace:'pre-line',overflowWrap:'break-word'}}>
    {parts.map((part,i)=><React.Fragment key={i}>{part}{highlighted&&i<parts.length-1&&
      <span style={{color:GOLD}}>{highlighted}</span>}</React.Fragment>)}
  </div>;
};

const FilmShotView: React.FC<{shot:FilmShot;total:number;index:number;subtitleMode:boolean;legacyVisualPreview:boolean;portraitExperiment:boolean;mediaFirst:boolean;textProbe?:boolean}> = ({shot,subtitleMode,legacyVisualPreview,portraitExperiment,mediaFirst,textProbe}) => {
  const frame=useCurrentFrame(),fps=useVideoConfig().fps;
  const now=frame/fps;
  const duration=Math.max(.01,shot.end-shot.start);
  const p=clamp((now-shot.start)/duration);
  const active=shot.cues?.filter(c=>now>=shot.start+c.at).slice(-1)[0];
  const age=active?now-shot.start-active.at:0;
  const reflowCAD=shot.type==='cad_preview'&&Boolean(shot.cad_reflow);
  const balancedCAD=reflowCAD&&shot.cad_reflow?.schema==='coringa.cad.hero.balanced.private.v1';
  const heroCAD=reflowCAD&&(balancedCAD||shot.cad_reflow?.schema==='coringa.cad.hero.private.v1');
  const heroLayout=balancedCAD?BALANCED:HERO;
  const painelCAD=reflowCAD&&shot.cad_reflow?.viewport.join(',')==='50,400,1030,962'?shot.cad_transmissao:undefined;
  const compactoCAD=reflowCAD&&shot.cad_compact_panel&&(heroCAD||shot.cad_reflow?.viewport.join(',')==='50,400,1030,1092')?shot.cad_transmissao:undefined;
  const dadosCAD=painelCAD||compactoCAD;
  const frasesCAD=balancedCAD?shot.cad_phrase_captions:undefined;
  const fraseCAD=frasesCAD?.find(c=>now-shot.start>=c.start&&now-shot.start<c.end);
  if(dadosCAD&&(dadosCAD.schema!=='coringa.cad.transmission.panel.v1'||dadosCAD.publish!==false||
    !['REDUÇÃO OBSERVADA','MULTIPLICAÇÃO OBSERVADA'].includes(dadosCAD.modo)||
    ![dadosCAD.razao,dadosCAD.entrada,dadosCAD.saida].every(s=>typeof s==='string'&&s.length<=20)))
    throw new Error('E46-PANEL');
  if(legacyVisualPreview && shot.type==='mechanism') {
    // Volta ao visual ORIGINAL 20/11 somente em prévia privada: SVG
    // integral em tela, títulos do PRÓPRIO mecanismo e rótulos grandes.
    // Esta referência é propositalmente FORA do contrato safe e não pode
    // ser confundida com o caminho liberado para produção.
    return <AbsoluteFill data-layout-review="REFERENCE_ONLY_NOT_SAFE"
      style={{background:'#071522',overflow:'hidden'}}>
      <Body shot={shot} p={p} t={now-shot.start}/>
      <div style={{position:'absolute',top:248,left:62,right:62,
        display:'flex',justifyContent:'space-between',alignItems:'center',
        color:OFF_WHITE,fontFamily:'Inter,Arial',fontSize:28,fontWeight:800,letterSpacing:2.1}}>
        <span>CORINGA <span style={{color:GOLD}}>EXPLICA</span></span>
        <span style={{fontSize:24,fontWeight:600,color:'#C2CCD5'}}>{shot.lead.toUpperCase()}</span>
      </div>
      <div style={{position:'absolute',top:302,left:62,width:140,height:5,
        background:GOLD,transformOrigin:'left',transform:`scaleX(${ease(p)})`}}/>
      <div style={{position:'absolute',left:64,right:64,bottom:206,
        color:'#CFD6E0',fontFamily:'Inter,Arial',fontWeight:600,fontSize:25}}>
        ESQUEMA ILUSTRATIVO · NÃO É FILMAGEM REAL
      </div>
      <div style={{position:'absolute',left:64,right:64,bottom:163,
        fontFamily:'Inter,Arial',color:'#ACBBC7',fontSize:22}}>
        FONTE: {shot.source_display||shot.source}
      </div>
    </AbsoluteFill>;
  }
  // Restore the media-led documentary grammar for narrated footage/photos.
  // Keep the existing protected laboratory layout for mechanisms and graphics.
  if(shot.documentary_causal_stage)return <SourceStageView stage={shot.documentary_causal_stage} asset={shot.asset!} dimensions={shot.source_dimensions!} elapsed={now-shot.start} duration={duration} probe={textProbe}/>;
  if(shot.documentary_chart_trial){
    const claim=shot.documentary_chart_trial;
    const adaptive=shot.documentary_chart_context?.dimensions?maximumChartLayout(shot.documentary_chart_context.dimensions):null;
    const attached=shot.documentary_chart_context?.presentation?.mode==='OVER_MEDIA_ATTACHED'?shot.documentary_chart_context.presentation:undefined;
    const balanced=attached?.composition==='BALANCED_PRIVATE_CANDIDATE';
    const contextRect=attached?.media??adaptive?.context??[0,505,1080,1170];
    const mediaStyle:React.CSSProperties=attached?.crop?{position:'absolute',width:(contextRect[2]-contextRect[0])/(attached.crop[2]-attached.crop[0]),height:(contextRect[3]-contextRect[1])/(attached.crop[3]-attached.crop[1]),left:-attached.crop[0]*(contextRect[2]-contextRect[0])/(attached.crop[2]-attached.crop[0]),top:-attached.crop[1]*(contextRect[3]-contextRect[1])/(attached.crop[3]-attached.crop[1])}:{width:'100%',height:'100%',objectFit:'contain'};
    const revealAt=shot.documentary_chart_anchor?(balanced?Math.max(.35,shot.documentary_chart_anchor.at-.65):shot.documentary_chart_anchor.at):0;
    const elapsed=now-shot.start-revealAt;
    const sequential=Boolean(shot.documentary_chart_relation&&shot.documentary_chart_context);
    const presentation=adaptive&&shot.documentary_chart_anchor?chartPresentation(elapsed,Math.max(1.4,duration-shot.documentary_chart_anchor.at)):null;
    const compact=shot.documentary_chart_context?.presentation;
    const contextOpacity=compact?1:presentation?.contextOpacity??(sequential?Math.max(0,Math.min(1,1-elapsed/.12)):elapsed<0?1:0);
    const fade=compact?(elapsed>=0?1:0):presentation?.fade??(sequential?Math.max(0,Math.min(1,(elapsed-.12)/.12)):elapsed>=0?1:0);
    return <AbsoluteFill data-layout-review="E3883_TAIWAN_CHART_PENDING" style={{background:'#000',overflow:'hidden',fontFamily:'Inter,Arial,sans-serif'}}>
      {contextOpacity>0? <div style={{position:'absolute',inset:0,opacity:contextOpacity,pointerEvents:'none'}}>{(shot.documentary_chart_context?(()=>{const c=shot.documentary_chart_context;if(textProbe)console.log('E38851_CONTEXT '+JSON.stringify({shot:shot.id,asset:c.asset,kind:c.kind,opacity:contextOpacity,at:now-shot.start,media:contextRect}));return <div style={{...rectStyle(contextRect),overflow:'hidden'}}>{c.kind==='video'?<Sequence from={Math.round(shot.start*fps)}><OffthreadVideo src={staticFile(c.asset)} muted startFrom={Math.round(c.sourceIn*fps)} style={mediaStyle}/></Sequence>:<Img src={staticFile(c.asset)} style={mediaStyle}/>}</div>})():<div style={{position:'absolute',left:66,top:715,width:839,color:OFF_WHITE,fontSize:49,fontWeight:700,lineHeight:1.16}}>{claim.scope}</div>)}</div>:null}
      <TaiwanBrand slots={balanced?{...(adaptive?.slots??CLEAN_TEXT),brand:[62,300,520,342]}:adaptive?.slots??CLEAN_TEXT} overlay={Boolean(attached&&contextRect[1]<342)}/>
      <div style={{position:'absolute',left:balanced?64:66,top:balanced||adaptive?370:410,maxWidth:balanced||adaptive?942:839,fontSize:39,fontWeight:900,color:OFF_WHITE,borderLeft:'6px solid '+GOLD,padding:balanced?'9px 6px':'9px 16px',background:'#161616',lineHeight:1.1}}>{claim.title}</div>
      {compact&&fade>0?<ContextualQuantity claim={claim} p={Math.min(1,Math.max(0,elapsed/(balanced?.45:.8)))} rect={compact.rect} target={attached?.target} label={attached?.label} balanced={balanced} sceneId={shot.id} sceneTime={now-shot.start} probe={textProbe}/>:!compact&&fade>0&&<AbsoluteFill style={{opacity:fade,pointerEvents:'none'}}>{presentation&&<div style={{position:'absolute',left:0,top:450,width:1080,height:898,background:'#000'}}/>}<EditorialChart claim={claim} p={presentation?.progress??(shot.documentary_chart_anchor?Math.max(0,Math.min(1,elapsed/Math.min(1.5,shot.end-shot.start-shot.documentary_chart_anchor.at))):p)} relation={shot.documentary_chart_relation} opacity={fade} layered probe={textProbe} sceneId={shot.id} sceneTime={now-shot.start} rect={adaptive?.chart}/></AbsoluteFill>}
      
      {!subtitleMode&&<div style={{...rectStyle(adaptive?.slots.subtitle??CLEAN_TEXT.subtitle),display:'flex',alignItems:'center',fontSize:60,lineHeight:1.08,fontWeight:900,color:OFF_WHITE,letterSpacing:-1.5}}>{shot.headline}</div>}
    </AbsoluteFill>;
  }
  if(mediaFirst&&pairActive(shot,now))return <ComparisonPanel shot={shot} probe={textProbe}/>;
  if(mediaFirst&&detailZoomActive(shot,now))return <StaticDetailZoom shot={shot} probe={textProbe}/>;
  if(mediaFirst&&realMedia(shot)) {
    const credit=(shot.evidence==='representative'?'Contexto · ':'')+(shot.source_display||shot.source);
    const layout=documentaryLayout(shot),slots=layout.slots;
    const observed=shot.documentary_observed_label;
    const showObserved=shot.type==='video'&&observed?.status==='PRIVATE_OBSERVATION_PENDING'&&
      Number.isFinite(observed.at)&&observed.at>=0&&observed.at<duration&&now-shot.start>=observed.at&&
      typeof observed.label==='string'&&observed.label.length<=34&&/^[a-f0-9]{64}$/.test(observed.sha256)&&
      /^[a-f0-9]{64}$/.test(observed.revisao_id)&&!documentaryOverlay(shot,slots.section);
    const reveal=shot.documentary_static_reveal;
    const detailShot:FilmShot=reveal?{...shot,documentary_detail_roi:{bbox:reveal.bbox,sha256:reveal.sha256,revisao_id:reveal.revisao_id,status:'PRIVATE_DETAIL_REVIEW_PENDING'}}:shot;
    const showStatic=shot.type==='photo'&&reveal?.status==='PRIVATE_STATIC_REVEAL_PENDING'&&
      Number.isFinite(reveal.at)&&now-shot.start>=reveal.at&&reveal.at<duration&&
      typeof reveal.label==='string'&&reveal.label.length<=34&&!documentaryOverlay(shot,slots.section)&&Boolean(detailScreenBox(detailShot,layout));
    const fact=shot.documentary_reported_fact;
    const showFact=['E342_REPORTED_FACT_LANE','E3881_TAIWAN_FACT_PENDING'].includes(layout.safeTrialStatus||'')&&fact&&now-shot.start>=fact.at;
    const clean=['E387_TAIWAN_CLEAN_PENDING','E388_TAIWAN_OVERLAY_PENDING','E3881_TAIWAN_FACT_PENDING'].includes(layout.safeTrialStatus||'')||(layout.safeTrialStatus==='E403_TAIWAN_PROTECTED_PENDING'&&cleanCredit(shot));
    const motion=Boolean(shot.documentary_fact_motion_trial&&showFact&&fact);
    const subjectSection=showFact?fact.value:(showStatic?reveal?.label:showObserved?observed?.label:shot.documentary_opening_title||shot.lead)?.toUpperCase();
    // No internal chapter/shot labels in the cinematic presentation.
    // Keep factual reveals and the representative-evidence disclosure.
    const cinema=shot.documentary_cinema_style===true;
    const section=cinema?(showFact||showStatic||showObserved||shot.documentary_opening_title?subjectSection:undefined):clean&&shot.documentary_clean_credit?.context_label?
      [subjectSection,shot.documentary_clean_credit.context_label].filter(Boolean).join(' · '):subjectSection;
    const brandOverlay=documentaryOverlay(shot,slots.brand),taiwan=taiwanText(layout);
    return <AbsoluteFill data-layout-review="MEDIA_FIRST_REVIEW_V5" data-documentary-layout={layout.mode} data-roi-status={layout.roiStatus} style={{background:'#000000',overflow:'hidden'}}>
      {signatureHasVisibleArea(layout.media)&&<SignatureBackground/>}
      <Body shot={shot} p={p} t={now-shot.start} mediaFirst/>
      {layout.mode==='PORTRAIT_REVIEW'&&!telaAtiva(shot)&&<div aria-hidden="true" style={{position:'absolute',inset:0,pointerEvents:'none',
        background:'linear-gradient(180deg,rgba(4,11,20,.16) 0%,transparent 35%,transparent 48%,rgba(4,11,20,.48) 65%,rgba(4,11,20,.10) 83%,transparent 100%)'}}/>}
      {telaAtiva(shot)?null:reveal?(showStatic&&<ObservedDetail shot={detailShot} layout={layout} t={now-shot.start-reveal.at+.3} probe={textProbe}/>):<ObservedDetail shot={shot} layout={layout} t={now-shot.start} probe={textProbe}/>}
      {showStatic&&<div data-static-fact-reveal={reveal?.label} style={{display:'none'}}/>}
      {(!cinema||shot.documentary_opening_title)&&(taiwan?<TaiwanBrand slots={slots} overlay={brandOverlay} compact={shot.documentary_cinema_style}/>:<><div style={{...rectStyle(slots.brand),display:'flex',alignItems:'center',fontFamily:'Inter,Arial,sans-serif',fontSize:30,fontWeight:850,color:OFF_WHITE,letterSpacing:1,background:brandOverlay?'rgba(4,11,20,.84)':'transparent'}}>CORINGA <span style={{color:GOLD,marginLeft:7}}>EXPLICA</span></div><div style={{position:'absolute',left:slots.brand[0],top:slots.brand[3]+1,width:130,height:3,background:GOLD}}/></>)}
      {motion&&fact?<AttributedStat value={fact.value} scope={fact.scope} elapsed={now-shot.start-fact.at} rect={taiwan?TAIWAN_STAT_RECT:[150,340,760,513]} taiwan={taiwan} probe={textProbe}/>:section&&<MeasuredDocText role="section" shot={shot} rect={slots.section} text={section} probe={textProbe}/>}
      {!clean&&!motion&&<MeasuredDocText role="source" shot={shot} rect={slots.source} text={showFact?credit+" · Dado: "+fact.authority+" · "+fact.scope:credit} probe={textProbe}/>}
    </AbsoluteFill>;
  }
  if(shot.type==='scene_graph') {
    if(!shot.scene_graph||shot.evidence!=='explainer')throw new Error('E201-ESQUEMA');
    return <SceneGraphE201 data={shot.scene_graph} t={now-shot.start} duration={duration} headline={shot.headline} source={shot.source_display||shot.source}/>;
  }
  if(shot.type==='animation_clip') {
    // A verified portrait vector already uses the whole canvas. Interior
    // shots must not gain a generic heading or a second source-text panel.
    if(fullFrameGeoTemporal(shot)||(fullFrameVector(shot)&&!shot.documentary_opening_title))return <Body shot={shot} p={p} t={now-shot.start}/>;
    // Registered clean clips reserve the exact Taiwan lanes. Old rasterized clips remain untouched.
    if(cleanAnimation(shot))return <AbsoluteFill style={{background:'#000'}}>
      <Body shot={shot} p={p} t={now-shot.start}/>
      {(!shot.documentary_cinema_style||shot.documentary_opening_title)&&<><TaiwanBrand slots={cleanAnimationLayout(shot).slots} compact={shot.documentary_cinema_style}/>
      <MeasuredDocText role="section" shot={shot} rect={cleanAnimationLayout(shot).slots.section} text={(shot.documentary_opening_title||shot.lead).toUpperCase()} probe={textProbe} layoutOverride={cleanAnimationLayout(shot)}/></>}
      {!referenceNative(shot)&&<MeasuredDocText role="source" shot={shot} rect={cleanAnimationLayout(shot).slots.source} text={shot.source_display||''} probe={textProbe} layoutOverride={cleanAnimationLayout(shot)}/>}
    </AbsoluteFill>;
    return <AbsoluteFill style={{background:'#08101A'}}><Body shot={shot} p={p} t={now-shot.start}/></AbsoluteFill>;
  }
  if(shot.type==='atlas_map') {
    if(shot.documentary_atlas_taiwan)return <AbsoluteFill style={{background:'#000'}}>
      <Body shot={shot} p={p} t={now-shot.start}/>
      {(!shot.documentary_cinema_style||shot.documentary_opening_title)&&<TaiwanBrand slots={atlasTaiwanSlots} overlay compact={shot.documentary_cinema_style}/>}
      {(!shot.documentary_cinema_style||shot.documentary_opening_title)&&(shot.documentary_opening_title||shot.lead)&&<MeasuredDocText role="section" shot={shot} rect={shot.documentary_opening_title?TELA_SLOTS.section:atlasTaiwanSlots.section} text={(shot.documentary_opening_title||shot.lead).toUpperCase()} probe={textProbe} layoutOverride={atlasTaiwanLayout}/>}
    </AbsoluteFill>;
    // O clip ATLAS antigo tem tipografia/attribution rasterizadas internamente.
    // Não fingir que o render está homologado pela área segura nova.
    // Gate Python bloqueia safe_area_profile em atlas_map até recertificação.
    return <AbsoluteFill style={{background:'#08101A'}}>
      <Body shot={shot} p={p} t={now-shot.start}/>
    </AbsoluteFill>;
  }
  return <AbsoluteFill style={{background:'#08101A',overflow:'hidden'}}>
    <SafeBody shot={shot} p={p} t={now-shot.start} subtitleMode={subtitleMode} portraitExperiment={portraitExperiment}/>
    {!shot.graphic_original&&shot.type!=='mechanism'&&shot.type!=='video'&&shot.type!=='cad_preview'&&
      <AbsoluteFill style={{pointerEvents:'none',background:
        'linear-gradient(180deg,rgba(3,8,16,.38),transparent 40%,rgba(3,8,16,.68))'}}/>}
    {/* Camada editorial universal. Não repetir logo+linha no topo de cada card. */}
    <div data-safe-role="brand" style={{...(heroCAD?rectStyle(heroLayout.brand):safeSlot('brand')),
      fontFamily:'Inter,Arial,sans-serif',fontSize:heroCAD?19:26,fontWeight:900,
      color:OFF_WHITE,letterSpacing:.8,whiteSpace:'nowrap'}}>
      CORINGA <span style={{color:GOLD}}>EXPLICA</span>
    </div>
    <div data-safe-role="section" style={{...(heroCAD?rectStyle(heroLayout.section):portraitExperiment&&shot.type==='mechanism'&&
      (MECH.native_portrait as readonly string[]).includes(shot.mechanism||'')?
      rectStyle(MECH.mechanism_section):safeSlot('section')),
      fontFamily:'Inter,Arial,sans-serif',fontWeight:750,fontSize:heroCAD?16:22,
      color:shot.type==='cad_preview'&&shot.cad_warning?'#FFB1A0':'#B8CCD8',letterSpacing:1.35,overflow:'hidden',
      textOverflow:'ellipsis',whiteSpace:'nowrap'}}>
      {shot.type==='cad_preview'&&shot.cad_warning?(shot.cad_warning.includes('INTERFERÊNCIA DETECTADA')?'INTERFERÊNCIA · NÃO VALIDADO':'CONTATO PENDENTE · NÃO VALIDADO'):shot.lead.toUpperCase()}
    </div>
    {shot.type==='mechanism'&&!subtitleMode&&
      (MECH.native_portrait as readonly string[]).includes(shot.mechanism||'')&&
      <div data-safe-role="mechanism_headline"
        style={{...rectStyle(MECH.headline),color:OFF_WHITE,
          fontFamily:'Inter,Arial,sans-serif',fontWeight:900,
          lineHeight:1.06,letterSpacing:-.6,
          overflow:'hidden',overflowWrap:'break-word',
          fontSize:shot.headline.length>50?31:shot.headline.length>38?36:
            shot.headline.length>27?42:46}}>
        {shot.headline}
      </div>}
    {shot.type==='mechanism'&&!subtitleMode&&<div data-safe-role="mechanism_step"
      style={{...rectStyle(MECH.step),display:'flex',alignItems:'center',
        fontFamily:'Inter,Arial,sans-serif',fontSize:(active?.label||shot.headline).length>46?28:34,
        fontWeight:900,lineHeight:1.07,color:OFF_WHITE,letterSpacing:-.45,
        textShadow:'0 2px 12px rgba(0,0,0,.8)'}}>
      <span style={{color:GOLD,marginRight:8}}>●</span>{active?.label||shot.headline}
    </div>}
    {!subtitleMode&&active&&!reflowCAD&&!shot.graphic_original&&shot.type!=='mechanism'&&<div data-safe-role="cue"
      style={{...safeSlot('cue'),fontFamily:'Inter,Arial,sans-serif',
        fontSize:active.label.length>32?24:28,fontWeight:900,color:GOLD,
        opacity:ease(age/.20),overflow:'hidden',lineHeight:1.15,
        transform:`translateY(${(1-ease(age/.20))*8}px)`}}>
      {active.label}
    </div>}
    {!subtitleMode&&!reflowCAD&&shot.type!=='mechanism'&&!shot.graphic_original&&<div data-safe-role="headline"
      style={{...safeSlot('headline'),color:OFF_WHITE,
        textShadow:'0 2px 14px rgba(0,0,0,.78)',
        overflow:'hidden',opacity:ease((now-shot.start-.08)/.25)}}>
      <Caption text={shot.headline} highlighted={shot.highlight}/>
    </div>}
    {!subtitleMode&&!reflowCAD&&shot.type!=='mechanism'&&<div data-safe-role="subject" style={{...safeSlot('subject'),
      color:'#D4E1E9',fontFamily:'Inter,Arial',fontSize:21,
      fontWeight:650,lineHeight:1.15,overflow:'hidden'}}>
      {shot.evidence==='representative'?'IMAGEM DE CONTEXTO · '+shot.subject:shot.subject}
    </div>}
    {painelCAD&&!subtitleMode&&<div data-cad-transmission-panel="true"
      style={{...rectStyle([160,974,760,1187]),fontFamily:"Inter,Arial,sans-serif",color:OFF_WHITE,overflow:"hidden"}}>
      <div style={{display:"flex",alignItems:"baseline",gap:20,borderBottom:"2px solid #344858",paddingBottom:8}}>
        <span style={{fontSize:53,fontWeight:900,color:GOLD,letterSpacing:-2}}>{painelCAD.razao}</span>
        <span style={{fontSize:22,fontWeight:750,letterSpacing:.6}}>{painelCAD.modo}</span>
      </div>
      <div style={{display:"grid",gridTemplateColumns:"1fr 35px 1fr",alignItems:"center",gap:12,marginTop:10}}>
        <div><div style={{fontSize:19,color:"#B8CCD8",fontWeight:700}}>ENTRADA</div><div style={{fontSize:painelCAD.entrada.length>12?27:38,fontWeight:850}}>{painelCAD.entrada}</div></div>
        <div style={{fontSize:30,color:GOLD}}>→</div>
        <div><div style={{fontSize:19,color:"#B8CCD8",fontWeight:700}}>SAÍDA</div><div style={{fontSize:painelCAD.saida.length>12?27:38,fontWeight:850}}>{painelCAD.saida}</div></div>
      </div>
      <div style={{fontSize:19,color:"#B8CCD8",marginTop:8}}>Totais da trajetória calculada</div>
    </div>}
    {compactoCAD&&!frasesCAD&&!subtitleMode&&<div data-cad-compact-panel="true" data-safe-role="mechanism_step"
      style={{...rectStyle(balancedCAD?BALANCED.step:MECH.step),fontFamily:"Inter,Arial,sans-serif",color:OFF_WHITE,overflow:"hidden",display:"flex",alignItems:"center",gap:18}}>
      {p<.5?<><div style={{fontSize:48,fontWeight:900,letterSpacing:-1.4,color:GOLD,whiteSpace:"nowrap"}}>{compactoCAD.razao}</div>
      <div style={{fontSize:23,fontWeight:800,lineHeight:1.06}}>{compactoCAD.modo}</div></>:<>
        <div style={{flex:1,minWidth:0}}><div style={{fontSize:18,color:"#B8CCD8",fontWeight:700}}>ENTRADA · TOTAL</div><div style={{fontSize:compactoCAD.entrada.length>12?24:36,fontWeight:850,lineHeight:1.08}}>{compactoCAD.entrada}</div></div>
        <span style={{fontSize:30,color:GOLD}}>→</span>
        <div style={{flex:1,minWidth:0}}><div style={{fontSize:18,color:"#B8CCD8",fontWeight:700}}>SAÍDA · TOTAL</div><div style={{fontSize:compactoCAD.saida.length>12?24:36,fontWeight:850,lineHeight:1.08}}>{compactoCAD.saida}</div></div>
      </>}
    </div>}
    {reflowCAD&&!painelCAD&&!compactoCAD&&!frasesCAD&&!subtitleMode&&<div data-safe-role="mechanism_step"
      style={{...rectStyle(balancedCAD?BALANCED.step:MECH.step),overflow:'hidden',fontFamily:'Inter,Arial,sans-serif',
        color:OFF_WHITE,fontWeight:800,lineHeight:1.12}}>
      <div style={{fontSize:25,color:GOLD}}>{active?.label||''}</div>
      <div style={{fontSize:29,overflowWrap:'break-word'}}>{shot.headline}</div>
    </div>}
    {frasesCAD&&!subtitleMode&&<div data-safe-role="mechanism_step" data-cad-phrase="true" style={{...rectStyle(BALANCED.step),fontFamily:"Inter,Arial,sans-serif",fontSize:30,fontWeight:800,color:OFF_WHITE,lineHeight:1.12,display:"flex",alignItems:"center",overflow:"hidden"}}>{fraseCAD?.text||""}</div>}
    <div data-safe-role="source" style={{...(balancedCAD?rectStyle(BALANCED.source):safeSlot('source')),
      color:'#B9C9D4',fontFamily:'Inter,Arial',fontSize:18.5,
      lineHeight:1.12,fontWeight:550,overflow:'hidden'}}>
      {shot.type==='mechanism'?'ESQUEMA ILUSTRATIVO · ':shot.type==='cad_preview'?'REPRESENTAÇÃO CAD · ':''}FONTE: {shot.source_display || shot.source}
    </div>
  </AbsoluteFill>;
};
// Optional layer on the original scene. No new Body, sequence, camera or credit.
// The production supplement remains tied to measured speech. This check
// mirrors the source-window contract, not an independent visual approval.
const validSupplementWindow=(s:FilmShot):boolean=>{
  const v=s.documentary_motion_supplement;if(!v||!v.window||!v.anchor)return false;
  const a=v.anchor.at,span=s.end-s.start,from=Math.max(.35,a-.65);
  if(!Number.isFinite(a)||a<.35||a>span-1.4+1e-8)return false;
  let until=span;
  if(s.type!=='photo'){
    const r=v.review as {source_in?:number;reviewed_span?:number}|null;
    const source=s.source_in_seconds??0;
    if(!r||typeof r.source_in!=='number'||typeof r.reviewed_span!=='number'||![source,r.source_in,r.reviewed_span].every(Number.isFinite)||Math.min(source,r.source_in)<0||r.reviewed_span<=0)return false;
    if((s.type==='atlas_map'||s.type==='animation_clip')&&source!==0)return false;
    if([source,s.start].some(x=>Math.abs(x*30-Math.round(x*30))>1e-6)||r.source_in>source+from+1e-8)return false;
    until=Math.min(span,r.source_in+r.reviewed_span-source);
    if(until<a+1.4-1e-8)return false;
  }
  return Number.isFinite(v.window.from)&&Number.isFinite(v.window.until)&&Math.abs(v.window.from-from)<1e-8&&Math.abs(v.window.until-until)<1e-8;
};

export const MotionSupplement:React.FC<{shot:FilmShot;now:number;probe:boolean}>=({shot,now,probe})=>{
  const v=shot.documentary_motion_supplement;if(!v)return null;
  const l=shot.type==='atlas_map'?atlasTaiwanLayout:shot.type==='animation_clip'?cleanAnimationLayout(shot):documentaryLayout(shot);
  const native=shot.type==='atlas_map'||shot.type==='animation_clip';
  const media=native?[0,0,1080,1920]:l.media;
  const g=v.geometry,at=now-shot.start;
  const valid=(r:readonly number[])=>r.length===4&&r.every(Number.isFinite)&&r[0]<r[2]&&r[1]<r[3];
  const inMedia=(r:readonly number[])=>r[0]>=media[0]-.01&&r[1]>=media[1]-.01&&r[2]<=media[2]+.01&&r[3]<=media[3]+.01;
  // Refuse if actual layout differs, or text would compete. Missing probes
  // trigger the ordinary fiscal and its one bounded rollback.
  if(!valid(g.rect)||!valid(g.target)||!valid(g.media)||media.some((x,i)=>Math.abs(x-g.media[i])>.01)||!inMedia(g.rect)||!inMedia(g.target)||intersects(g.rect,g.target)||docRects(l.slots).some(r=>intersects(r,g.rect)||intersects(r,g.target))||(!native&&l.centeredFit==='cover'))return null;
  if(probe)console.log('E38851_CONTEXT '+JSON.stringify({shot:shot.id,asset:v.asset,kind:v.kind,opacity:1,at,media:g.media}));
  const reveal=v.window.from;if(at<reveal||at>=v.window.until)return null;
  return <ContextualQuantity claim={v.claim} p={Math.min(1,Math.max(0,(at-reveal)/.45))} rect={g.rect} target={g.target} balanced sceneId={shot.id} sceneTime={at} probe={probe}/>;
};

// Same protected layout as the quantitative overlay; no new crop or title.
export const ObservedFocus:React.FC<{shot:FilmShot;now:number}>=({shot,now})=>{
  const v=shot.documentary_observed_focus;if(!v)return null;
  const l=shot.type==='atlas_map'?atlasTaiwanLayout:shot.type==='animation_clip'?cleanAnimationLayout(shot):documentaryLayout(shot);
  const native=shot.type==='atlas_map'||shot.type==='animation_clip';
  const media=native?[0,0,1080,1920]:l.media,g=v.geometry,at=now-shot.start;
  const valid=(r:readonly number[])=>r.length===4&&r.every(Number.isFinite)&&r[0]<r[2]&&r[1]<r[3];
  const inside=(r:readonly number[])=>r[0]>=media[0]&&r[1]>=media[1]&&r[2]<=media[2]&&r[3]<=media[3];
  if(!valid(g.rect)||!valid(g.target)||!valid(g.media)||media.some((x,i)=>Math.abs(x-g.media[i])>.01)||!inside(g.rect)||!inside(g.target)||intersects(g.rect,g.target)||(!native&&l.centeredFit==='cover'))throw Error('E407-OBSERVED-LAYOUT');
  const [x,y,r,b]=g.rect,[L,T,R,B]=g.target;
  const cx=(x+r)/2,cy=(y+b)/2,tx=(L+R)/2,ty=(T+B)/2;
  const dx=tx-cx,dy=ty-cy;
  const fraction=Math.min((R-L)/2/(Math.abs(dx)||1e-9),(B-T)/2/(Math.abs(dy)||1e-9));
  const tipX=tx-dx*fraction,tipY=ty-dy*fraction;
  const tailX=tipX-dx*Math.min(.2,85/Math.hypot(dx,dy)),tailY=tipY-dy*Math.min(.2,85/Math.hypot(dx,dy));
  const path=[Math.min(tipX,tailX)-12,Math.min(tipY,tailY)-12,Math.max(tipX,tailX)+12,Math.max(tipY,tailY)+12];
  if(docRects(l.slots).some(z=>intersects(z,path)||intersects(z,g.target)))throw Error('E407-OBSERVED-TEXT');
  if(at<v.window.from||at>=v.window.until)return null;
  const p=Math.max(0,Math.min(1,(at-v.window.from)/.25,(v.window.until-at)/.25));
  return <svg width={1080} height={1920} style={{position:'absolute',inset:0,opacity:p,pointerEvents:'none'}}><defs><marker id="observed-arrow-e407" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="3" markerHeight="3" orient="auto"><path d="M 0 0 L 10 5 L 0 10 z" fill="#FFD34E"/></marker></defs><line x1={tailX} y1={tailY} x2={tipX} y2={tipY} stroke="#FFD34E" strokeWidth={7} markerEnd="url(#observed-arrow-e407)"/></svg>;
};

export const FilmeEditorial: React.FC<FilmProps> = ({shots,duracao,preview=true,
  private_review_only=false,safe_zone_debug=false,subtitle_mode=false,reference_style_preview=false,portrait_experiment=false,cad_narration_asset,scene_narration_asset,documentary_captions,documentary_caption_origin,animation_policy_mode,documentary_media_preview=false,documentary_text_probe=false,documentary_frame_probe=false,documentary_contract_version,documentary_hide_closed_captions=false}) => {
  const frame=useCurrentFrame(),fps=useVideoConfig().fps,t=frame/fps;
  // E211: check actual resolved renderer on every input, including cached or manually authored props.
  const legacyQA=animation_policy_mode===animationPolicy.legacy_mode;
  const quarantine=animationPolicy.editorial_quarantine;
  if(!legacyQA)for(const s of shots.filter(s=>s.type==='animation_clip')){
    const proof=s.animation_proof;
    if(quarantine.blocked_renderer_prefixes.some(prefix=>proof?.renderer?.startsWith(prefix))||quarantine.blocked_sha256.includes(proof?.sha256||''))throw Error('E422-QUARENTENA-ARTISTICA '+s.id);
  }
  if(documentary_contract_version!==undefined){
    if(documentary_contract_version!=='coringa.aderencia.e405.v1'||!preview||!private_review_only||legacyQA||reference_style_preview||portrait_experiment)throw Error('E405-CANONICAL-SCOPE');
    for(const s of shots){
      if(s.documentary_dense_reference)throw Error('E405-REJECTED-DENSE-REFLOW '+s.id);
      if(s.type==='atlas_map'&&(!s.documentary_atlas_layout||!s.documentary_atlas_taiwan))throw Error('E405-ATLAS-BYPASS '+s.id);
      if(s.type==='animation_clip'&&!cleanAnimation(s))throw Error('E405-ANIMATION-BYPASS '+s.id);
      if(!['photo','video','atlas_map','animation_clip'].includes(s.type))throw Error('E405-UNINTEGRATED-ROUTE '+s.id);
      if(realMedia(s)&&!s.documentary_taiwan_typography_trial&&!s.documentary_static_reveal&&!s.documentary_comparison_panel&&!s.documentary_reported_fact&&!s.documentary_causal_stage)throw Error('E405-MEDIA-BYPASS '+s.id);
      if(s.type==='photo'&&s.graphic_original&&!s.documentary_chart_trial)throw Error('E405-GRAPHIC-BYPASS '+s.id);
    }
  }
  for(const s of shots.filter(s=>s.documentary_silent_integral_e411)){
    if(!preview||!private_review_only||!documentary_media_preview||legacyQA||documentary_contract_version!=='coringa.aderencia.e405.v1'||
      scene_narration_asset||cad_narration_asset||documentary_captions?.length||subtitle_mode||reference_style_preview||portrait_experiment||
      !['photo','video'].includes(s.type)||!s.documentary_integral_required||!s.documentary_taiwan_typography_trial||s.documentary_art_direction!=='E407_UNIFIED_PRIVATE'||
      !s.documentary_cinema_style||s.evidence!=='representative'||s.documentary_clean_credit||s.graphic_original||s.photo_crop_preview||
      s.documentary_surface_e410||s.documentary_roi_points?.length||s.framing_positions?.length||s.documentary_detail_roi||s.documentary_static_reveal||
      s.documentary_observed_focus||s.documentary_motion_supplement||s.documentary_comparison_panel||s.documentary_reported_fact||
      s.documentary_chart_trial||s.documentary_causal_stage||s.documentary_observed_label||
      (s.type==='photo'?s.photo_framing!=='integral':s.video_context_layout!=='quadro_integral')||
      !s.source_dimensions||!silentIntegralLayoutE411(s.source_dimensions,Boolean(s.documentary_opening_title)))throw Error('E411-SILENT-INTEGRAL-SCOPE '+s.id);
  }
  for(const s of shots.filter(s=>s.documentary_tela_e414)){
    if(!preview||!private_review_only||!documentary_media_preview||legacyQA||!['photo','video'].includes(s.type)||s.documentary_recovery_preview||
      !telaValida(s.documentary_tela_e414!,s.asset))throw Error('E414-TELA '+s.id);
  }
  for(const s of shots.filter(s=>s.documentary_surface_e410)){
    if(!preview||!private_review_only||!documentary_media_preview||legacyQA||documentary_contract_version!=='coringa.aderencia.e405.v1'||!['photo','video'].includes(s.type)||!s.source_dimensions||!s.asset||
      s.documentary_art_direction!=='E407_UNIFIED_PRIVATE'||!surfaceGeometry(s.documentary_surface_e410!,s.source_dimensions,s.asset))throw Error('E410-SURFACE-PRIVATE '+s.id);
  }
  for(const s of shots.filter(s=>s.documentary_explanatory_focus||s.documentary_additional_foci!==undefined)){
    const entry=(animationPolicy.external_candidates as Record<string,{reference_sha256?:string;external_source_rect_1080?:number[]}>)[s.animation_proof?.renderer||''];
    const box=(b:number[])=>Array.isArray(b)&&b.length===4&&b.every(x=>Number.isFinite(x)&&x>=0&&x<=1)&&b[0]<b[2]&&b[1]<b[3];
    if(!s.documentary_explanatory_focus|| (s.documentary_additional_foci!==undefined&&(!Array.isArray(s.documentary_additional_foci)||s.documentary_additional_foci.length>2)))throw Error('E407-FOCUS-SEQUENCE');
    let last=0;
    for(const v of [s.documentary_explanatory_focus,...(s.documentary_additional_foci||[])]){
      if(!preview||!private_review_only||legacyQA||documentary_contract_version!=='coringa.aderencia.e405.v1'||documentary_caption_origin!=='PALAVRAS_MEDIDAS'||!scene_narration_asset||s.type!=='animation_clip'||!s.animation_proof?.renderer.startsWith('external_e406_')||s.documentary_motion_supplement||v.schema!=='coringa.focus.postvoice.private.v1'||v.publish!==false||v.asset!==s.asset||v.sha256!==s.animation_proof?.sha256||entry?.reference_sha256!==v.sha256||JSON.stringify(v.rect)!==JSON.stringify(entry.external_source_rect_1080)||!box(v.bbox)||!box(v.essential_bbox)||!Number.isFinite(v.zoom)||v.zoom<1||v.zoom>1.9||!['ellipse','pointer'].includes(v.mark)||!Number.isInteger(v.start_frame)||!Number.isInteger(v.end_frame)||v.start_frame<12||v.end_frame>Math.round((s.end-s.start)*30)-12||v.end_frame-v.start_frame<48||v.anchor.publish!==false||!documentary_captions?.some(g=>g.start<=s.start+v.anchor.at+.034&&g.end>s.start+v.anchor.at&&g.words.some(w=>w.w===v.anchor.word)))throw Error('E407-FOCUS-POSTVOICE');
      const [l,t,r,b]=v.bbox,[L,T,R,B]=v.essential_bbox;
      const anchor=Math.round(v.anchor.at*30);
      if(!(L<=l&&t>=T&&r<=R&&b<=B)||v.start_frame<last+6||!Number.isFinite(anchor)||anchor-v.start_frame<6||v.end_frame-anchor<36)throw Error('E407-FOCUS-SEQUENCE');
      last=v.end_frame;
    }
  }
  for(const s of shots.filter(s=>s.documentary_signals_e444)){
    if(!preview||!private_review_only||legacyQA||documentary_contract_version!=='coringa.aderencia.e405.v1'||documentary_caption_origin!=='PALAVRAS_MEDIDAS'||!scene_narration_asset||!documentary_hide_closed_captions||!telaAtiva(s)||s.documentary_recovery_preview||!validSignals(s.documentary_signals_e444!,s,documentary_captions))throw Error('E444-SIGNAL-CONTRACT');
  }
  for(const s of shots.filter(s=>s.documentary_observed_focus)){
    const v=s.documentary_observed_focus!,at=v.anchor.at;
    if(!preview||!private_review_only||legacyQA||documentary_contract_version!=='coringa.aderencia.e405.v1'||documentary_caption_origin!=='PALAVRAS_MEDIDAS'||!scene_narration_asset||!['photo','video','atlas_map','animation_clip'].includes(s.type)||v.schema!=='coringa.focus.observed.private.v1'||v.publish!==false||v.asset!==s.asset||!s.asset?.endsWith(v.sha256+(s.type==='photo'?'.jpg':'.mp4'))||!(/^[a-f0-9]{64}$/).test(v.sha256)||v.review.sha256!==v.sha256||v.review.need_id!==s.id||(s.type!=='photo'&&v.review.target_motion!=='STATIC_SCREEN_TARGET_REVIEWED')||s.documentary_explanatory_focus||s.documentary_motion_supplement||v.anchor.publish!==false||!Number.isFinite(at)||!Number.isFinite(v.window.from)||!Number.isFinite(v.window.until)||v.window.from<0||v.window.from>at||v.window.until<at+1.4-1e-8||v.window.until>s.end-s.start+1e-8||!documentary_captions?.some(g=>g.start<=s.start+at+.034&&g.end>s.start+at&&g.words.some(w=>w.w===v.anchor.word)))throw Error('E407-OBSERVED-FOCUS');
  }
  for(const s of shots.filter(s=>s.documentary_motion_supplement)){
    const v=s.documentary_motion_supplement!;
    if(documentary_contract_version!=='coringa.aderencia.e405.v1'||!preview||!private_review_only||!documentary_media_preview||legacyQA||!scene_narration_asset||documentary_caption_origin!=='PALAVRAS_MEDIDAS'||v.schema!=='coringa.motion.supplement.private.v1'||v.publish!==false||v.kind!==s.type||v.asset!==s.asset||!['photo','video','atlas_map','animation_clip'].includes(s.type)||!/^[a-f0-9]{64}$/.test(v.sha256)||!v.asset.endsWith(v.sha256+(s.type==='photo'?'.jpg':'.mp4'))||v.claim.fixture||v.anchor.publish!==false||!Number.isFinite(v.anchor.at)||v.anchor.at<.35||s.end-s.start-v.anchor.at<1.4-1e-6||!documentary_captions?.some(g=>g.start<=s.start+v.anchor.at+.034&&g.end>s.start+v.anchor.at&&g.words.some(w=>w.w===v.anchor.word))||s.documentary_chart_trial||s.documentary_causal_stage)throw Error('E405-SUPPLEMENT-PRIVATE');
    if(!validSupplementWindow(s))throw Error('E405-SUPPLEMENT-REVIEW-WINDOW');
    selectChart(v.claim);
  }
  if(shots.some(s=>s.documentary_atlas_taiwan&&(!preview||!private_review_only||legacyQA||s.type!=='atlas_map'||!s.documentary_atlas_layout)))throw Error('E405-ATLAS-PRIVATE');
  for(const s of shots.filter(s=>s.documentary_causal_stage)){
    const p=s.documentary_causal_stage!;
    if(!preview||!private_review_only||!documentary_media_preview||legacyQA||reference_style_preview||portrait_experiment||s.type!=='photo'||s.evidence!=='representative'||s.documentary_chart_trial||s.documentary_static_reveal||s.documentary_comparison_panel||s.photo_crop_preview||!scene_narration_asset||documentary_caption_origin!=='PALAVRAS_MEDIDAS')throw new Error('E389-PRIVATE');
    validateSourceStage(p,s.end-s.start,s.asset!,s.source_dimensions!);
    const peers=shots.filter(x=>x.documentary_causal_stage?.group===p.group);
    if(peers.length!==p.count||peers.some((x,i)=>x.documentary_causal_stage!.stage!==i||x.documentary_causal_stage!.count!==p.count||x.documentary_causal_stage!.sourceSha!==p.sourceSha||x.documentary_causal_stage!.review!==p.review))throw new Error('E389-SEQUENCE');
    if(p.highlights.some(h=>!documentary_captions?.some(g=>g.start<=s.start+h.at+.034&&g.end>s.start+h.at&&g.words.some(w=>w.w===h.anchorWord))))throw new Error('E389-CAPTION');
  }
  for(const s of shots.filter(s=>s.documentary_chart_trial)){
    if(!preview||!private_review_only||!documentary_media_preview||legacyQA||reference_style_preview||portrait_experiment||
       s.type!=='photo'||s.graphic_original!==true||s.evidence!=='explainer'||s.asset||s.motion_graphic||
       s.end-s.start<3.5||s.headline.length>65)throw new Error('E3883-PRIVATE-GRAPHIC');
    selectChart(s.documentary_chart_trial!);
    const a=s.documentary_chart_anchor;
    if(a&&(a.schema!=='coringa.motion.anchor.private.v1'||a.publish!==false||!Number.isFinite(a.at)||a.at<0||s.end-s.start-a.at<1.4||!a.word||!scene_narration_asset||documentary_caption_origin!=='PALAVRAS_MEDIDAS'||!documentary_captions?.some(g=>g.start<=s.start+a.at+.034&&g.end>s.start+a.at&&g.words.some(w=>w.w===a.word))||s.documentary_chart_trial!.fixture))throw new Error('E3885-ANCHOR');
    const c=s.documentary_chart_context;
    if(c&&documentary_contract_version!==undefined&&c.presentation?.mode!=='OVER_MEDIA_ATTACHED'&&!maximumChartLayout(c.dimensions??[]))throw Error('E405-CHART-CONTEXT-DIMENSIONS');
    if(c?.presentation?.mode==='OVER_MEDIA_ATTACHED'){
      const v=c.presentation,m=v.media,t=v.target,r=v.rect,k=v.crop;
      const rect=(x:number[]|undefined)=>!!x&&x.length===4&&x.every(Number.isFinite)&&x[0]<x[2]&&x[1]<x[3];
      if(documentary_contract_version!=='coringa.aderencia.e405.v1'||!a||s.documentary_chart_trial!.fixture||s.documentary_chart_relation||!rect(m)||!rect(t)||!rect(r)||!rect(k)||!v.label||!v.review||!m||!t||!k||k.some(x=>x<0||x>1)||m[0]<0||m[1]<0||m[2]>1080.001||m[3]>(v.composition==='BALANCED_PRIVATE_CANDIDATE'?1920.001:1360.001)||[t,r].some(x=>x[0]<m[0]-.001||x[1]<m[1]-.001||x[2]>m[2]+.001||x[3]>m[3]+.001)||intersects(t,r))throw Error('E405-ATTACHED-GEOMETRY');
    }else if(c?.presentation){
      const layout=maximumChartLayout(c.dimensions??[]),claim=s.documentary_chart_trial!;
      const slot=layout?contextualFactSlot(layout.context,[],layout.slots,false,false):null;
      if(documentary_contract_version!=='coringa.aderencia.e405.v1'||!a||claim.fixture||s.documentary_chart_relation||!['scalar','interval','area'].includes(claim.shape)||!slot||slot.mode!=='ADJACENT'||c.presentation.mode!==slot.mode||JSON.stringify(c.presentation.rect)!==JSON.stringify(slot.rect))throw Error('E405-CHART-CONTEXTUAL-GEOMETRY');
    }
    if(c&&(!a||c.schema!=='coringa.motion.context.private.v1'||c.publish!==false||!/^[a-f0-9]{64}$/.test(c.sha256)||!['photo','video'].includes(c.kind)||c.asset!=='film_editorial/'+c.sha256+(c.kind==='photo'?'.jpg':'.mp4')||!Number.isFinite(c.sourceIn)||c.sourceIn<0||!c.credit||c.credit.length>200))throw new Error('E38851-CONTEXT');
    if(s.documentary_chart_relation){
      const r=s.documentary_chart_relation;areaRelation(s.documentary_chart_trial!,r);
      if(!a||!c)throw new Error('E3886-ANCHORED_CONTEXT');
      const peers=shots.filter(x=>x.documentary_chart_relation?.group===r.group);
      if(peers.length!==2||peers[0].documentary_chart_relation?.role!=='total'||peers[1].documentary_chart_relation?.role!=='part'||Math.abs(peers[0].end-peers[1].start)>1e-6||JSON.stringify(peers[0].documentary_chart_relation?.total)!==JSON.stringify(peers[1].documentary_chart_relation?.total)||JSON.stringify(peers[0].documentary_chart_relation?.part)!==JSON.stringify(peers[1].documentary_chart_relation?.part)||peers[0].documentary_chart_relation?.inclusion_statement!==peers[1].documentary_chart_relation?.inclusion_statement)throw new Error('E3886-PAIR');
    }
  }
  if(shots.some(s=>(s.documentary_chart_anchor||s.documentary_chart_context||s.documentary_chart_relation)&&!s.documentary_chart_trial))throw new Error('E3885-ORPHAN-ANCHOR');
  if(shots.some(s=>s.documentary_taiwan_typography_trial)&&(!preview||!private_review_only||!documentary_media_preview||legacyQA||reference_style_preview||portrait_experiment||shots.some(s=>s.documentary_taiwan_typography_trial&&!realMedia(s))))throw new Error('E386-PRIVATE-REAL-MEDIA');
  for(const s of shots.filter(s=>s.documentary_dense_reference!==undefined)){
    if(s.documentary_dense_reference!==true||!s.documentary_taiwan_typography_trial||!preview||!private_review_only||!documentary_media_preview||legacyQA||!documentary_text_probe)throw Error('E403-DENSE-REFERENCE-PRIVATE');
  }
  for(const s of shots.filter(s=>s.documentary_overlay_trial!==undefined)){
    if(!s.documentary_clean_credit||![60,63].includes(s.documentary_overlay_trial!))throw new Error('E388-OVERLAY-CONTRACT');
  }
  for(const s of shots.filter(s=>s.documentary_fact_motion_trial)){
    if(!preview||!private_review_only||!documentary_media_preview||
       !s.documentary_reported_fact||existingDocumentaryLayout(s).safeTrialStatus!=='E342_REPORTED_FACT_LANE'||
       (s.documentary_clean_credit&&(!s.documentary_taiwan_typography_trial||documentaryLayout(s).safeTrialStatus!=='E3881_TAIWAN_FACT_PENDING')))
      throw new Error('E388-FACT-CONTRACT');
  }
  for(const s of shots.filter(s=>s.documentary_clean_credit)){
    const d=s.documentary_clean_credit!;
    if(!preview||!private_review_only||!documentary_media_preview||!s.documentary_taiwan_typography_trial||
       !realMedia(s)||d.private_only!==true||d.placement!=='POST_DESCRIPTION'||!d.credit||
       d.credit!==(s.source_display||s.source)||(s.documentary_reported_fact&&!s.documentary_fact_motion_trial)||s.documentary_static_reveal?.detail_zoom||s.documentary_comparison_panel||
       (s.evidence==='representative'&&!d.context_label))
      throw new Error('E387-CREDIT-CONTRACT');
  }
  for(const s of shots.filter(s=>s.documentary_recovery_preview)){
    const r=s.documentary_recovery_preview!;
    if(!preview||!private_review_only||!documentary_media_preview||legacyQA||reference_style_preview||portrait_experiment||
       s.type!=='video'||r.publish!==false||r.coverage_credit!==false||(r.profile==='wan-regenerated'?(r.protected_pixels!==false||s.evidence!=='representative'||s.documentary_integral_required):(r.protected_pixels!==true||!!r.profile&&r.profile!=='strict'))||
       !/^[a-f0-9]{64}$/.test(r.sha256)||!/^[a-f0-9]{64}$/.test(r.source_sha256)||
       r.asset!==`film_editorial/${r.sha256}.mp4`||!s.asset?.startsWith(`film_editorial/${r.source_sha256}.`)||
       r.source_in_seconds!==(s.source_in_seconds||0)||!Number.isFinite(r.duration_s)||(r.offset_s!==undefined&&(r.master!==true||!Number.isFinite(r.offset_s)||r.offset_s<0))||r.duration_s-(r.offset_s||0)<s.end-s.start-1e-3)
      throw new Error('E412-RECOVERY-PREVIEW-CONTRACT');
  }
  if(documentary_text_probe&&(!preview||!private_review_only))throw new Error('E290-TEXT-PROBE-PRIVATE');
  if(documentary_frame_probe&&(!preview||!private_review_only||!documentary_text_probe))throw Error('E408-FRAME-PROBE-PRIVATE');
  if(shots.some(s=>s.documentary_static_reveal?.detail_zoom)&&(!preview||!private_review_only||legacyQA||reference_style_preview||portrait_experiment))throw new Error('E325-DETAIL-PRIVATE');
  if(shots.some(s=>s.documentary_comparison_panel)&&(!preview||!private_review_only||!documentary_media_preview||legacyQA))throw new Error('E312-PRIVATE-PAIR');
  if(shots.some(s=>s.documentary_composition_v2||s.documentary_observed_viewport_trial||s.documentary_balance_trial||s.documentary_reported_fact)&&(!preview||!private_review_only||!documentary_media_preview||legacyQA||reference_style_preview||portrait_experiment))throw new Error('E328-PRIVATE');
  if(shots.some(s=>s.documentary_safe_trial)&&(!preview||!private_review_only||!documentary_text_probe||!documentary_media_preview))throw new Error('E303-UI-TRIAL-PRIVATE-QA');
  if(documentary_media_preview&&(!preview||!private_review_only||legacyQA||reference_style_preview||portrait_experiment))
    throw new Error('E260-MEDIA-PREVIEW-PRIVATE');
  if(animation_policy_mode!==undefined&&animation_policy_mode!=='EDITORIAL'&&!legacyQA)
    throw new Error('E211-MODO-INVALIDO');
  if(legacyQA&&(!preview||!private_review_only||documentary_captions?.length||scene_narration_asset||cad_narration_asset))
    throw new Error('E211-LEGADO-SOMENTE-QA-SEM-NARRACAO');
  const registry=animationPolicy.renderers as Record<string,{status:string}>;
  for(const s of shots){
    const key=s.type==='mechanism'?'mechanism:'+(s.mechanism||''):
      s.type==='scene_graph'?'scene_graph:'+(s.scene_graph?.schema||''):
      s.type==='cad_preview'?'cad_preview':s.type==='animation_clip'?'animation_clip:'+(s.animation_proof?.schema||''):null;
    if(!key)continue;
    if(s.type==='animation_clip'){
      const p=s.animation_proof;
      if(p?.renderer.startsWith('geo_temporal_e448_')&&(!fullFrameGeoTemporal(s)||s.documentary_explanatory_focus||s.documentary_additional_foci?.length||s.documentary_motion_supplement||s.documentary_observed_focus||s.documentary_signals_e444||s.documentary_recovery_preview))
        throw new Error('E448-GEO-TEMPORAL-OVERLAY-OR-REGISTRY '+s.id);
      const candidates=animationPolicy.external_candidates as Record<string,{status:string;reference_sha256?:string;reference_run?:number;frames?:number;fps?:number;dimensions?:number[];clean_layout?:string;allowed_actions?:string[];routing_actions?:string[]}>;
      const e=p?candidates[p.renderer]:undefined;
      if(!p||!e||e.status!=='CANDIDATO'||!e.frames||!e.fps||p.sha256!==e.reference_sha256||p.run!==e.reference_run||
        (e.allowed_actions!==undefined&&!e.allowed_actions.includes(p.acao))||
        (documentary_contract_version!==undefined&&(!e.clean_layout||!(e.routing_actions??e.allowed_actions??[]).includes(p.acao)))||
        p.frames!==e.frames||p.fps!==e.fps||p.dimensions?.join(',')!==e.dimensions?.join(',')||p.clean_layout!==e.clean_layout||
        p.publish!==false||p.viewport!=='INTEGRAL_SEM_CROP'||p.status!=='CANDIDATO'||p.geometry_approval!=='PENDENTE'||
        p.midia_adequada!==false||s.evidence!=='explainer'||s.asset!=='animation_e213/'+p.sha256+'.mp4'||
        !p.acao?.trim()||!p.lacuna?.trim()||!['BUSCA_SEM_REGISTRO_ADEQUADO','IMPOSSIVEL_FILMAR'].includes(p.motivo_lacuna)||
        Math.abs(p.duration_s-e.frames/e.fps)>1e-6||
        Math.abs(s.end-s.start-Math.ceil(e.frames/e.fps*30-1e-8)/30)>1e-6||
        Math.abs(s.start*30-Math.round(s.start*30))>1e-6)
        throw new Error('E213-PROVA-INVALIDA '+s.id);
    }
    const status=registry[key]?.status;
    if(!status||(status==='REPROVADO'&&!legacyQA)||
      ((status==='LABORATORIO'||status==='CANDIDATO')&&(!preview||!private_review_only)))
      throw new Error('E211-ROTA-BLOQUEADA '+s.id+' '+key);
  }
  if(shots.some(s=>s.type==='cad_preview'||s.type==='scene_graph'||s.type==='animation_clip') && (!preview || !private_review_only))
    throw new Error('E28-CAD-PRIVATE-ONLY');
  if(cad_narration_asset&&(!preview||!private_review_only||subtitle_mode||!/^cad_e47\/[0-9a-f]{64}\.wav$/.test(cad_narration_asset)||shots.some(s=>s.type!=='cad_preview'||s.cad_reflow?.schema!=='coringa.cad.hero.balanced.private.v1')))
    throw new Error('E47-PRIVATE-AUDIO');
  if(scene_narration_asset&&(!preview||!private_review_only||cad_narration_asset||!/^e202\/[0-9a-f]{64}\.wav$/.test(scene_narration_asset)||(!documentary_captions?.length&&!shots.some(s=>s.type==='scene_graph'))))
    throw new Error('E202-PRIVATE-AUDIO');
  const silentAnimationQA=documentary_caption_origin==='TEMPOS_EDITORIAIS_QA_SEM_VOZ';
  const silentMapQA=documentary_caption_origin==='TEMPOS_EDITORIAIS_QA_MAPAS_SEM_VOZ';
  if(silentAnimationQA&&(!preview||!private_review_only||legacyQA||scene_narration_asset||cad_narration_asset||!shots.length||!shots.every(cleanAnimation)||!documentary_captions?.length))
    throw new Error('E402-SILENT-CAPTION-QA');
  if(silentMapQA&&!staticMapCaptionQA({preview,private_review_only,legacyQA,scene_narration_asset,cad_narration_asset,documentary_media_preview,documentary_text_probe,shots,documentary_captions}))
    throw new Error('E403-SILENT-MAP-CAPTION-QA');
  const silentCartoQA=documentary_caption_origin==='TEMPOS_EDITORIAIS_QA_CARTOGRAFIA_E405';
  if(silentCartoQA&&(documentary_contract_version!=='coringa.aderencia.e405.v1'||!staticMapCaptionQA({preview,private_review_only,legacyQA,scene_narration_asset,cad_narration_asset,documentary_media_preview,documentary_text_probe,shots,documentary_captions,allowCanonicalAtlas:true})))throw Error('E405-SILENT-CARTOGRAPHY-QA');
  const silentCaptionQA=silentAnimationQA||silentMapQA||silentCartoQA;
  if(documentary_captions?.length&&(!preview||!private_review_only||(!silentCaptionQA&&(!scene_narration_asset||
      !['PALAVRAS_MEDIDAS','FRASES_MEDIDAS_LAB'].includes(documentary_caption_origin||'')))))
    throw new Error('E207-PRIVATE-CAPTIONS');
  const shot=shots.findIndex(s=>t>=s.start&&t<s.end);
  const docCap=!documentary_hide_closed_captions&&shot>=0&&shots[shot].type!=='scene_graph'&&!fullFrameGeoTemporal(shots[shot])?documentary_captions?.find(g=>t>=g.start&&t<g.end):undefined;
  return <E408FrameProbe.Provider value={documentary_frame_probe?frame:undefined}><AbsoluteFill style={{background:'#050A12'}}>
    {cad_narration_asset&&<Audio src={staticFile(cad_narration_asset)}/>}
    {scene_narration_asset&&<Audio src={staticFile(scene_narration_asset)}/>}
    {shot>=0&&<FilmShotView shot={shots[shot]} total={duracao} index={shot} subtitleMode={subtitle_mode||Boolean(documentary_captions?.length&&shots[shot].type!=='scene_graph')} legacyVisualPreview={Boolean(preview&&private_review_only&&reference_style_preview)} portraitExperiment={Boolean(preview&&private_review_only&&portrait_experiment)} mediaFirst={Boolean(preview&&private_review_only&&(documentary_captions?.length||documentary_media_preview))} textProbe={documentary_text_probe}/>}
    {shot>=0&&shots[shot].documentary_motion_supplement&&<MotionSupplement shot={shots[shot]} now={t} probe={documentary_text_probe}/>}
    {shot>=0&&shots[shot].documentary_observed_focus&&<ObservedFocus shot={shots[shot]} now={t}/>}
    {shot>=0&&shots[shot].documentary_signals_e444&&<SignalsE444 receipt={shots[shot].documentary_signals_e444!} frame={Math.round((t-shots[shot].start)*30)}/>}
    {docCap&&shots[shot].type==='animation_clip'&&!cleanAnimation(shots[shot])&&(()=>{throw new Error('E213-LEGENDA-NAO-RECERTIFICADA')})()}
    {docCap&&cleanAnimation(shots[shot])&&<MeasuredDocText role="subtitle" shot={shots[shot]} rect={cleanAnimationLayout(shots[shot]).slots.subtitle} text={docCap.words.map(captionDisplay).join(' ')} probe={documentary_text_probe} layoutOverride={cleanAnimationLayout(shots[shot])}>{documentaryCaptionWords(docCap.words,documentary_contract_version==='coringa.aderencia.e405.v1',t,shots[shot].documentary_cinema_style===true)}</MeasuredDocText>}
    {docCap&&realMedia(shots[shot])&&!shots[shot].documentary_atlas_taiwan&&!shots[shot].documentary_causal_stage&&!shots[shot].documentary_chart_trial&&<MeasuredDocText role="subtitle" shot={shots[shot]} rect={detailZoomActive(shots[shot],t)?DETAIL_ZOOM_SLOTS.subtitle:pairActive(shots[shot],t)?DOC_MEDIA.subtitle:documentaryLayout(shots[shot]).slots.subtitle}
      text={docCap.words.map(captionDisplay).join(' ')} probe={documentary_text_probe} layoutOverride={detailZoomActive(shots[shot],t)?detailZoomGeometry(shots[shot]).layout:pairActive(shots[shot],t)?pairLayout:undefined}>
      {documentaryCaptionWords(docCap.words,documentary_contract_version==='coringa.aderencia.e405.v1',t,shots[shot].documentary_cinema_style===true)}
    </MeasuredDocText>}
    {docCap&&!cleanAnimation(shots[shot])&&!shots[shot].documentary_atlas_taiwan&&(shots[shot].documentary_chart_trial||shots[shot].documentary_causal_stage)&&<MeasuredDocText role="subtitle" shot={shots[shot]} rect={shots[shot].documentary_chart_context?.presentation?.composition==='BALANCED_PRIVATE_CANDIDATE'?[60,1360,906,1510]:maximumChartLayout(shots[shot].documentary_chart_context?.dimensions??[])?.slots.subtitle??CLEAN_TEXT.subtitle} text={docCap.words.map(captionDisplay).join(' ')} probe={documentary_text_probe} layoutOverride={{mode:'STANDARD',slots:maximumChartLayout(shots[shot].documentary_chart_context?.dimensions??[])?.slots??CLEAN_TEXT,media:shots[shot].documentary_chart_context?.presentation?.media??maximumChartLayout(shots[shot].documentary_chart_context?.dimensions??[])?.chart??[66,505,905,1170],protected:shots[shot].documentary_chart_context?.presentation?.target?[shots[shot].documentary_chart_context!.presentation!.target!,shots[shot].documentary_chart_context!.presentation!.rect]:[],roiStatus:'OBSERVED',subtitleFont:60,safeTrialStatus:'E3885_TAIWAN_CHART_PENDING'}}>{documentaryCaptionWords(docCap.words,documentary_contract_version==='coringa.aderencia.e405.v1',t,shots[shot].documentary_cinema_style===true)}</MeasuredDocText>}
    {docCap&&!cleanAnimation(shots[shot])&&shots[shot].documentary_atlas_taiwan&&<MeasuredDocText role="subtitle" shot={shots[shot]} rect={atlasTaiwanSlots.subtitle} text={docCap.words.map(captionDisplay).join(' ')} probe={documentary_text_probe} layoutOverride={atlasTaiwanLayout}>{documentaryCaptionWords(docCap.words,documentary_contract_version==='coringa.aderencia.e405.v1',t,shots[shot].documentary_cinema_style===true)}</MeasuredDocText>}
    {docCap&&!shots[shot].documentary_atlas_taiwan&&!cleanAnimation(shots[shot])&&!shots[shot].documentary_chart_trial&&!shots[shot].documentary_causal_stage&&!realMedia(shots[shot])&&<div data-safe-role="subtitle" style={{...(shots[shot].type==='atlas_map'&&shots[shot].documentary_atlas_layout&&preview&&private_review_only?rectStyle(DOC_MEDIA.subtitle):safeSlot('subtitle')),display:'flex',alignItems:'center',
        justifyContent:shots[shot].type==='atlas_map'&&shots[shot].documentary_atlas_layout&&preview&&private_review_only?'flex-start':'center',
        textAlign:shots[shot].type==='atlas_map'&&shots[shot].documentary_atlas_layout&&preview&&private_review_only?'left':'center',pointerEvents:'none'}}>
      <div style={{fontFamily:'Inter,Arial,sans-serif',fontWeight:900,fontSize:44,lineHeight:1.08,color:OFF_WHITE,
        padding:'8px 14px',background:'rgba(4,11,20,.74)',borderRadius:8,textShadow:'0 2px 8px #000'}}>
        {documentaryCaptionWords(docCap.words,documentary_contract_version==='coringa.aderencia.e405.v1',t,shots[shot].documentary_cinema_style===true)}
      </div>
    </div>}
    {/* QA: margem transparente demonstra riscos sem alterar o vídeo de publicação. */}
    {safe_zone_debug&&<>
      <div style={{position:'absolute',left:0,right:0,top:0,height:safety.universal[1],
        background:'rgba(210,28,47,.21)',pointerEvents:'none'}}/>
      <div style={{position:'absolute',left:0,right:0,top:safety.universal[3],
        bottom:0,background:'rgba(210,28,47,.23)',pointerEvents:'none'}}/>
      <div style={{position:'absolute',left:0,top:safety.universal[1],
        bottom:H-safety.universal[3],width:safety.universal[0],
        background:'rgba(210,28,47,.18)',pointerEvents:'none'}}/>
      <div style={{position:'absolute',left:safety.universal[2],top:safety.universal[1],
        bottom:H-safety.universal[3],right:0,background:'rgba(210,28,47,.20)',
        pointerEvents:'none'}}/>
      <div style={{position:'absolute',left:safety.universal[0],top:safety.universal[1],
        width:safety.universal[2]-safety.universal[0],
        height:safety.universal[3]-safety.universal[1],
        border:'4px dashed #66EDC4',pointerEvents:'none'}}/>
    </>}
    {/* Barra editorial única: baseada no tempo GLOBAL da composição, não no plano. */}
    <div data-testid="filme-progresso-global" style={{position:'absolute',bottom:110,left:60,right:60,
      height:4,background:'rgba(255,255,255,.25)'}}>
      <div style={{width:`${100*clamp(t/Math.max(.01,duracao))}%`,height:'100%',background:GOLD}}/>
    </div>
    {legacyQA&&<div style={{position:'absolute',top:210,left:0,right:0,zIndex:100,
        color:'#FFF',background:'#8D2525',padding:12,textAlign:'center',fontSize:28,fontWeight:900}}>
      ESTILO REPROVADO · REGRESSÃO HISTÓRICA · NÃO ENTREGAR
    </div>}
    {preview&&private_review_only&&reference_style_preview&&<div
      style={{position:'absolute',top:105,left:0,right:0,
        color:GOLD,textAlign:'center',fontSize:20,fontWeight:850,
        fontFamily:'Inter,Arial'}}>
      REFERÊNCIA VISUAL · FORA DA SAFE · NÃO PUBLICAR
    </div>}
    {preview&&<div style={{position:'absolute',bottom:40,left:0,right:0,textAlign:'center',
      fontFamily:'Inter,Arial',color:'#CFD6E0',opacity:.7,fontSize:20,letterSpacing:1.1}}>
      {private_review_only ? 'PRÉVIA TÉCNICA · DIREITOS PENDENTES · NÃO PUBLICAR' : 'PRÉVIA PRIVADA · NÃO PUBLICADO'}
    </div>}
  </AbsoluteFill></E408FrameProbe.Provider>;
};
