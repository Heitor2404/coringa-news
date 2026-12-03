import React from 'react';
import {AbsoluteFill,Composition,registerRoot,useCurrentFrame,useVideoConfig} from 'remotion';
import {MotionEditorial,type MotionEditorialData} from './formatos/MotionEditorial';
type Props={title:string;caption:string;frames:number;graphic:MotionEditorialData};
const Scene:React.FC<Props>=({title,caption,graphic})=>{
 const frame=useCurrentFrame(),{durationInFrames}=useVideoConfig();
 return <AbsoluteFill style={{background:'#000',color:'white',fontFamily:'Arial,sans-serif'}}>
 <div style={{position:'absolute',width:1080,height:1920,transform:'scale(0.6666666667)',transformOrigin:'top left'}}>
 <MotionEditorial data={graphic} p={frame/Math.max(1,durationInFrames-1)}/>
 </div>
 <div style={{position:'absolute',left:44,top:185,fontSize:28,fontWeight:800,letterSpacing:1.4}}>CORINGA EXPLICA</div>
 <div style={{position:'absolute',left:44,top:230,width:120,height:4,background:'#FFD21F'}}/>
 <div style={{position:'absolute',left:44,top:247,fontSize:25,fontWeight:900,lineHeight:1.1,padding:'7px 12px',borderLeft:'4px solid #FFD21F',background:'rgba(6,12,22,.84)'}}>{title}</div>
 <div style={{position:'absolute',left:44,top:946,width:620,fontSize:41,fontWeight:900,lineHeight:1.08}}>{caption}</div>
 <div style={{position:'absolute',left:44,top:1070,fontSize:12,letterSpacing:.6,color:'#D1D9DE'}}>DIAGRAMA ILUSTRATIVO · DOE</div>
 </AbsoluteFill>;
};
registerRoot(()=> <Composition id="MotionE4003" component={Scene} width={720} height={1280} fps={30} durationInFrames={120} defaultProps={{title:'',caption:'',frames:120,graphic:{kind:'causal_flow',eyebrow:'',stages:['','','']}}} calculateMetadata={({props})=>{if(!Number.isInteger(props.frames)||props.frames<30||props.frames>900)throw Error('FRAME_COUNT');return {durationInFrames:props.frames};}}/>);
