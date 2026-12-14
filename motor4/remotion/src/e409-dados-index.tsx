import React from 'react';
import {AbsoluteFill,Composition,registerRoot,useCurrentFrame} from 'remotion';
import {AltitudeComparisonE409,validateAltitudeComparison,type AltitudeComparisonData} from './formatos/AltitudeComparisonE409';

/** E409 (Claude, integração): exporta UM segmento contínuo do componente de
 * altitude do ChatGPT (AltitudeComparisonE409, sem cópia nem alteração) no
 * palco limpo do contrato nativo (faixas reservadas pretas: título/legenda do
 * filme continuam com o compositor canônico). O segmento [offset, offset+frames)
 * pertence à linha do tempo única da cena, cujas fronteiras de beat vêm das
 * palavras medidas da narração preservada. Arte e enquadramento: ChatGPT.
 */
type Props={data:AltitudeComparisonData;offset:number;frames:number;source:string};
// Recorte vertical do componente: do título "Altitude e descida" (topo ~370)
// às notas de rodapé (~1213), centralizado no palco 450..1350 do contrato limpo.
const TOPO=370,BASE=1213,PALCO_Y=450,PALCO_H=900;
const Segmento:React.FC<Props>=({data,offset})=>{
  const frame=offset+useCurrentFrame();
  const y=PALCO_Y+Math.round((PALCO_H-(BASE-TOPO))/2)-TOPO;
  return <AbsoluteFill style={{background:'#000'}}>
    <div style={{position:'absolute',top:PALCO_Y,left:0,width:1080,height:PALCO_H,overflow:'hidden'}}>
      <div style={{position:'absolute',top:y-PALCO_Y,left:0,width:1080,height:1920}}>
        <AltitudeComparisonE409 data={data} frame={frame}/>
      </div>
    </div>
  </AbsoluteFill>;
};
registerRoot(()=> <Composition id="DadosAltitudeE409" component={Segmento} width={1080} height={1920} fps={30} durationInFrames={60}
  defaultProps={{data:{} as AltitudeComparisonData,offset:0,frames:60,source:'https://example.org'}}
  calculateMetadata={({props})=>{
    validateAltitudeComparison(props.data);
    const end=props.data.frames[5];
    if(!Number.isInteger(props.offset)||!Number.isInteger(props.frames)||props.offset<0||props.frames<24||props.offset+props.frames>end||!props.source.startsWith('https://'))throw Error('E409-DADOS-SEGMENTO');
    return {durationInFrames:props.frames};
  }}/>);
