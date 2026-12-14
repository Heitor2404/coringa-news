import React from 'react';
import {AbsoluteFill,useCurrentFrame,useVideoConfig} from 'remotion';
import {chartEase} from './chartPresentationE405';

/** E409: deterministic comparative altitude diagram; not a map, terrain profile,
 * flight simulation or evidence of an actual aircraft. Caller owns provenance,
 * timeline alignment, editorial review and the canonical production gates.
 */
export type AltitudeComparisonData={
  schema:'coringa.e409.altitude-comparison.private.v1';
  publish:false;
  cruise:[number,number]; target:number; terrainMeanLower:number;
  axisMax:number;
  labels:{cruise:string;target:string;terrain:string};
  sources:[string,string,string];
  frames:[number,number,number,number,number,number]; // five contiguous beats
};
export function validateAltitudeComparison(d:AltitudeComparisonData){
  if(!d||d.schema!=='coringa.e409.altitude-comparison.private.v1'||d.publish!==false||
    !Array.isArray(d.cruise)||d.cruise.length!==2||![...d.cruise,d.target,d.terrainMeanLower,d.axisMax].every(Number.isFinite)||
    !(0<d.target&&d.target<d.terrainMeanLower&&d.terrainMeanLower<d.cruise[0]&&d.cruise[0]<d.cruise[1]&&d.cruise[1]<=d.axisMax)||
    !Array.isArray(d.frames)||d.frames.length!==6||d.frames[0]!==0||
    d.frames.some((f,i)=>!Number.isInteger(f)||(i>0&&f-d.frames[i-1]<24))||
    !d.labels||[d.labels.cruise,d.labels.target,d.labels.terrain].some(s=>typeof s!=='string'||!s.trim()||s.length>32)||
    !Array.isArray(d.sources)||d.sources.length!==3||d.sources.some(s=>typeof s!=='string'||!s.startsWith('https://')))throw Error('E409-ALTITUDE-CONTRACT');
}
const format=(v:number)=>new Intl.NumberFormat('pt-BR',{maximumFractionDigits:0}).format(v);
const GOLD='#FFD21F',BLUE='#76D6FF',WHITE='#F5F2EB',TERRAIN='#C78E66';
export const altitudeY=(m:number,max:number)=>1070-620*m/max;
export function altitudeState(d:AltitudeComparisonData,frame:number){
  validateAltitudeComparison(d);
  if(!Number.isFinite(frame)||frame<0||frame>=d.frames[5])throw Error('E409-ALTITUDE-FRAME');
  const [,descend,pause,terrain,conflict,end]=d.frames;
  return {beat:frame<descend?0:frame<pause?1:frame<terrain?2:frame<conflict?3:4,
    pressure:chartEase(frame,0,Math.max(24,descend-4)),
    target:chartEase(frame,descend,18),arrow:chartEase(frame,descend+4,Math.max(16,pause-descend-18)),
    focus:chartEase(frame,pause,Math.max(12,terrain-pause-5)),
    terrain:chartEase(frame,terrain,Math.min(36,Math.max(12,conflict-terrain-5))),conflict:chartEase(frame,conflict,Math.min(36,Math.max(12,end-conflict-5)))};
}
export const AltitudeComparisonE409:React.FC<{data:AltitudeComparisonData;frame:number;probe?:boolean}>=({data:d,frame,probe=false})=>{
  const s=altitudeState(d,frame),y=(v:number)=>altitudeY(v,d.axisMax),cy=y((d.cruise[0]+d.cruise[1])/2),ty=y(d.target),gy=y(d.terrainMeanLower);
  const ticks=Array.from({length:8},(_,i)=>d.axisMax*i/7);
  if(probe)console.log('E409_ALTITUDE '+JSON.stringify({frame,beat:s.beat,axis:[450,1070],cruise:[y(d.cruise[1]),y(d.cruise[0])],targetY:ty,terrainY:gy,pressureProgress:s.pressure,targetProgress:s.target,arrowProgress:s.arrow,terrainProgress:s.terrain,conflictProgress:s.conflict,publish:false}));
  return <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{position:'absolute',inset:0,fontFamily:'Inter,Arial,sans-serif'}}>
    <defs>
      <linearGradient id="e409-alt-bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#142D40"/><stop offset=".72" stopColor="#09141E"/><stop offset="1" stopColor="#060C12"/></linearGradient>
      <linearGradient id="e409-alt-ground" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#8B644C" stopOpacity=".65"/><stop offset="1" stopColor="#30251F" stopOpacity=".12"/></linearGradient>
      <pattern id="e409-alt-hatch" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" x2="0" y1="0" y2="14" stroke={TERRAIN} strokeWidth="3" opacity=".5"/></pattern>
      <clipPath id="e409-alt-terrain-reveal"><rect x="135" y="450" width={875*s.terrain} height="620"/></clipPath>
      <clipPath id="e409-alt-conflict-reveal"><rect x="135" y={gy} width={875*s.conflict} height={ty-gy}/></clipPath>
    </defs>
    <rect width="1080" height="1920" fill="url(#e409-alt-bg)"/>
    <g fill={WHITE} fontWeight="800">
      <text x="150" y="335" fontSize="33" letterSpacing="1.5">CORINGA <tspan fill={GOLD}>EXPLICA</tspan></text>
      <rect x="150" y="349" width="140" height="4" fill={GOLD}/>
      <text x="112" y="405" fontSize="49">Altitude e descida</text>
      <text x="112" y="437" fontSize="25" fill="#B5C9D7" fontWeight="600">ESQUEMA · ESCALA VERTICAL EM METROS</text>
    </g>
    <rect x="135" y="450" width="875" height="620" fill="#09131E" opacity=".55"/>
    {ticks.map(m=><g key={m}><line x1="135" x2="1010" y1={y(m)} y2={y(m)} stroke="#516679" opacity=".45"/><text x="122" y={y(m)+8} textAnchor="end" fontSize="23" fill="#C2D1DB">{format(m)}</text></g>)}
    <line x1="135" x2="135" y1="450" y2="1070" stroke="#A7BACB" strokeWidth="2"/>
    <g>
      <rect x="136" y={y(d.cruise[1])} width="874" height={y(d.cruise[0])-y(d.cruise[1])} fill={BLUE} opacity=".13"/>
      <line x1="136" x2="1010" y1={y(d.cruise[1])} y2={y(d.cruise[1])} stroke={BLUE} strokeWidth="2"/>
      <line x1="136" x2="1010" y1={y(d.cruise[0])} y2={y(d.cruise[0])} stroke={BLUE} strokeWidth="2"/>
      <text x="155" y={cy-10} fontSize="33" fill={WHITE} fontWeight="700">{d.labels.cruise}</text>
      <text x="155" y={cy+24} fontSize="33" fill={BLUE} fontWeight="800">{format(d.cruise[0])}–{format(d.cruise[1])} m</text>
    </g>
    <g transform={'translate(694 '+cy+')'} aria-label="Aeronave ilustrativa">
      {s.beat===0&&<circle r="38" stroke={GOLD} strokeWidth="2" fill="none" opacity=".8"/>}
      <path d="M -35 4 L -12 -3 L -3 -25 L 5 -25 L 10 -4 L 30 0 Q 42 5 30 10 L 10 12 L 2 26 L -6 26 L -12 12 L -35 10 Z" fill={WHITE} stroke="#0B1722" strokeWidth="2"/>
    </g>
    {s.beat===0&&<g aria-label="Indicador qualitativo de perda de pressão, sem escala numérica">
      <rect x="154" y="660" width="836" height="306" rx="18" fill="#102636" stroke="#577C90" strokeWidth="2"/>
      <text x="184" y="710" fill={WHITE} fontSize="42" fontWeight="800">Pressão da cabine</text>
      <rect x="184" y="736" width="776" height="110" rx="12" fill="#273F50"/>
      <rect x="184" y="736" width={776*(1-.8*s.pressure)} height="110" rx="12" fill={BLUE}/>
      <path d="M 920 869 V 926 M 900 906 L 920 926 L 940 906" stroke={GOLD} strokeWidth="8" fill="none"/>
      <text x="184" y="900" fill={GOLD} fontSize="40" fontWeight="800">Perda de pressão</text>
      <text x="184" y="939" fill="#B5C9D7" fontSize="22">Indicador ilustrativo</text>
    </g>}
    {s.beat===1&&s.arrow>0&&<g aria-label="Faixa de altitude percorrida no esquema, não uma trajetória real">
      <rect x="532" y={cy} width="478" height={(ty-cy)*s.arrow} fill="#AA792B" opacity=".88"/>
      <line x1="532" x2="1010" y1={cy+(ty-cy)*s.arrow} y2={cy+(ty-cy)*s.arrow} stroke={GOLD} strokeWidth="6"/>
      <path d={'M 532 '+cy+' V '+(cy+(ty-cy)*s.arrow)} stroke="#DDBD75" strokeWidth="3" fill="none"/>
    </g>}
    {s.terrain>0&&<g clipPath="url(#e409-alt-terrain-reveal)">
      {/* Uniform reference band, explicitly not a geographical profile. */}
      <rect x="136" y={gy} width="874" height={1070-gy} fill="#80593E"/>
      <rect x="136" y={gy} width="874" height={1070-gy} fill="url(#e409-alt-hatch)" opacity=".48"/>
      <line x1="136" x2="1010" y1={gy} y2={gy} stroke={TERRAIN} strokeWidth="4"/>
      <text x="155" y={gy-35} fill={TERRAIN} fontSize="25" fontWeight="800">{d.labels.terrain}</text>
      <text x="205" y={gy-9} fill={WHITE} fontSize="33" fontWeight="800">&gt; {format(d.terrainMeanLower)} m</text>
    </g>}
    {s.target>0&&<g opacity={s.target}>
      <line x1="136" x2="1010" y1={ty} y2={ty} stroke={GOLD} strokeWidth="3" strokeDasharray="12 8"/>
      <rect x="204" y={ty+9} width="430" height="76" rx="5" fill="#0B1722"/>
      <text x="216" y={ty+39} fontSize="30" fill={WHITE} fontWeight="650">{d.labels.target}</text>
      <text x="216" y={ty+73} fontSize="33" fill={GOLD} fontWeight="800">≈ {format(d.target)} m</text>
    </g>}
    {s.beat===2&&<g aria-label="Ênfase na altitude-alvo típica"><rect x="136" y={ty-36} width={874*s.focus} height="72" fill={GOLD} opacity=".19"/><circle cx="694" cy={ty} r={18+32*s.focus} fill="none" stroke={GOLD} strokeWidth="5"/></g>}
    {s.arrow>0&&<g stroke={GOLD} strokeWidth="10" fill="none" opacity={1-s.conflict*.55}>
      <line x1="694" y1={cy} x2="694" y2={cy+(ty-cy)*s.arrow} strokeDasharray="12 8"/>
      <path d={'M 674 '+(cy+(ty-cy)*s.arrow-22)+' L 694 '+(cy+(ty-cy)*s.arrow)+' L 714 '+(cy+(ty-cy)*s.arrow-22)}/>
      {s.beat===1&&<g transform={'translate(694 '+(cy+(ty-cy)*s.arrow)+')'}><circle r="34" stroke={GOLD} strokeWidth="4" fill="#0B1722"/><path d="M -26 -4 L -9 -4 L 0 -19 L 6 -19 L 9 -4 L 25 0 L 25 5 L 9 8 L 2 20 L -4 20 L -9 8 L -26 8 Z" fill={WHITE} stroke="none"/></g>}
    </g>}
    {s.conflict>0&&<g>
      <g clipPath="url(#e409-alt-conflict-reveal)">
        <rect x="136" y={gy} width="874" height={ty-gy} fill="#C7953D"/>
        <path d={'M 136 '+(gy+3)+' H 1010 M 136 '+(ty-3)+' H 1010'} stroke={GOLD} strokeWidth="4" fill="none"/>
        <rect x="136" y={gy} width="874" height={ty-gy} fill="url(#e409-alt-hatch)" opacity=".5"/>
      </g>
      <g opacity={s.conflict}>
      <path d={'M 742 '+gy+' H 755 V '+ty+' H 742'} fill="none" stroke={GOLD} strokeWidth="4"/>
      <circle cx="694" cy={gy} r="16" fill="#0B1722" stroke={GOLD} strokeWidth="4"/>
      <path d={'M 686 '+(gy-8)+' L 702 '+(gy+8)+' M 702 '+(gy-8)+' L 686 '+(gy+8)} stroke={GOLD} strokeWidth="3"/>
      </g>
    </g>}
    <text x="112" y="1114" fontSize="37" fontWeight="800" fill={s.beat===4?GOLD:WHITE}>
      {['Perda de pressão na cabine','Descida de emergência','Mas há um obstáculo…','Compare com a altitude média','O terreno pode impedir a descida'][s.beat]}
    </text>
    <text x="112" y="1150" fontSize="21" fill="#B5C9D7">Comparação ilustrativa; não é rota nem perfil real.</text>
    <text x="112" y="1182" fontSize="21" fill="#B5C9D7">A média não determina a altitude segura de voo.</text>
  </svg>;
};
export const AltitudeComparisonProofE409:React.FC<{data:AltitudeComparisonData;duracao:number;private_review_only:boolean;probe?:boolean}>=({data,duracao,private_review_only,probe=false})=>{
  const frame=useCurrentFrame(),fps=useVideoConfig().fps;
  if(!private_review_only||fps!==30||Math.round(duracao*fps)!==data.frames[5])throw Error('E409-ALTITUDE-PROOF-PRIVATE');
  return <AbsoluteFill><AltitudeComparisonE409 data={data} frame={frame} probe={probe}/><div style={{position:'absolute',bottom:80,width:'100%',textAlign:'center',fontFamily:'Inter,Arial',fontSize:24,color:'#A4B5C4'}}>PRÉVIA TÉCNICA · SEM VOZ · NÃO PUBLICAR</div></AbsoluteFill>;
};
