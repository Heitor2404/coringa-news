import React,{useMemo} from 'react';
import {AbsoluteFill,Composition,registerRoot,useCurrentFrame} from 'remotion';
import {SceneGraphE201,type SceneDataV2} from './formatos/SceneGraphE201';
import {validateSceneV2,portraitStageKeys,portraitStageAt} from './formatos/SceneGraphCoreE201';
import {TelaE414,type Tela} from './formatos/telaE414';
type Native={graph:SceneDataV2;frames:number;source:string};
type Photo={tela:Tela;asset:string;frames:number};
const NativePortrait:React.FC<Native>=({graph,frames,source})=>{
 const frame=useCurrentFrame(),t=frame/30;
 const keys=useMemo(()=>portraitStageKeys(graph,frames),[graph,frames]);
 const fit=portraitStageAt(keys,frame);
 return <AbsoluteFill style={{background:'#000'}}>
   <div style={{position:'absolute',inset:0,overflow:'hidden'}}>
     <div style={{position:'absolute',width:1080,height:1920,top:fit.y,left:fit.x,transform:'scale('+fit.scale+')',transformOrigin:'top left'}}>
       <SceneGraphE201 data={graph} t={t} duration={frames/30} headline="" source={source} clean/>
     </div>
   </div>
   <div style={{position:'absolute',left:46,top:1640,color:'#B8C6CE',fontSize:24,fontWeight:600}}>ESQUEMA CONCEITUAL · SEM ESCALA</div>
 </AbsoluteFill>;
};
const PhotoPortrait:React.FC<Photo>=({tela,asset,frames})=><TelaE414 tela={tela} asset={asset} video={false} start={0} end={frames/30} sourceIn={0} t={useCurrentFrame()/30}/>;
const validFrames=(n:number)=>Number.isInteger(n)&&n>0&&n<=360;
registerRoot(()=> <>
 <Composition id="NativePortraitE419" component={NativePortrait} width={1080} height={1920} fps={30} durationInFrames={150} defaultProps={{graph:{} as SceneDataV2,frames:150,source:'https://example.org'}} calculateMetadata={({props})=>{
   if(!validFrames(props.frames)||!props.source.startsWith('https://'))throw Error('E419-NATIVE-CONTRACT');
   validateSceneV2(props.graph,props.frames/30);return {durationInFrames:props.frames};
 }}/>
 <Composition id="PhotoPortraitE419" component={PhotoPortrait} width={1080} height={1920} fps={30} durationInFrames={108} defaultProps={{tela:{} as Tela,asset:'',frames:108}} calculateMetadata={({props})=>{
   if(!validFrames(props.frames)||!/^film_editorial\/[a-f0-9]{64}\.(jpg|png|webp|jpeg)$/.test(props.asset))throw Error('E419-PHOTO-CONTRACT');
   return {durationInFrames:props.frames};
 }}/>
</>);
