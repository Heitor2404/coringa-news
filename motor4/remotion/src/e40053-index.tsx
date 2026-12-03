
import React from 'react';import {Composition,registerRoot} from 'remotion';
import {IntegratedDiagram,checkDiagram,type Diagram} from './formatos/IntegratedDiagramE40053';
registerRoot(()=> <Composition id="IntegratedE40053" component={IntegratedDiagram} width={720} height={1280} fps={30} durationInFrames={240} defaultProps={{diagram:{} as Diagram}} calculateMetadata={({props})=>{checkDiagram(props.diagram);return {durationInFrames:props.diagram.duration};}}/>);
