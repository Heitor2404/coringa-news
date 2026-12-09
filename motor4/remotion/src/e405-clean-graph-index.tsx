import React,{useMemo} from 'react';
import {AbsoluteFill,Composition,registerRoot,useCurrentFrame} from 'remotion';
import {SceneGraphE201,type SceneDataV2} from './formatos/SceneGraphE201';
import {validateSceneV2,cleanStageFit} from './formatos/SceneGraphCoreE201';
type Props={graph:SceneDataV2;frames:number;source:string};
const CleanGraph:React.FC<Props>=({graph,frames,source})=>{
  const t=useCurrentFrame()/30;
  const fit=useMemo(()=>cleanStageFit(graph,frames),[graph,frames]);
  // Export only the scientific stage, leaving the canonical Taiwan title
  // and caption lanes untouched. No legacy editorial text or gradient.
  return <AbsoluteFill style={{background:'#000'}}>
    <div style={{position:'absolute',top:450,left:0,width:1080,height:900,overflow:'hidden'}}>
      <div style={{position:'absolute',width:1080,height:1920,top:fit.y-450,left:fit.x,transform:'scale('+fit.scale+')',transformOrigin:'top left'}}>
        <SceneGraphE201 data={graph} t={t} duration={frames/30} headline="" source={source} clean/>
      </div>
      <div style={{position:'absolute',left:46,bottom:18,color:'#B8C6CE',fontSize:24,fontWeight:600,letterSpacing:1}}>ESQUEMA CONCEITUAL · SEM ESCALA</div>
    </div>
  </AbsoluteFill>;
};
registerRoot(()=> <Composition id="CleanSceneGraphE405" component={CleanGraph} width={1080} height={1920} fps={30} durationInFrames={150} defaultProps={{graph:{} as SceneDataV2,frames:150,source:'https://example.org'}} calculateMetadata={({props})=>{
  if(!Number.isInteger(props.frames)||props.frames<90||props.frames>240||!props.source.startsWith('https://'))throw Error('E405-CLEAN-CONTRACT');
  validateSceneV2(props.graph,props.frames/30);
  return {durationInFrames:props.frames};
}}/>);
