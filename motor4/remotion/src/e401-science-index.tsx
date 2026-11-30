
import React from 'react';import {Composition,registerRoot} from 'remotion';
import {ScientificVisual,type Plan} from './formatos/ScientificVisualE401';
registerRoot(()=> <Composition id="ScienceE401" component={ScientificVisual} width={720} height={1280} fps={30} durationInFrames={240} defaultProps={{plan:{} as Plan,probe:false}} calculateMetadata={({props})=>{if(!['anatomy','organic'].includes(props.plan.kind)||!Number.isInteger(props.plan.duration)||!props.plan.source.startsWith('https://'))throw Error('SCIENCE_PLAN');return {durationInFrames:props.plan.duration};}}/>);
