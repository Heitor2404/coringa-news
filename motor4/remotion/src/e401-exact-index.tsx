
import React from 'react';import {Composition,registerRoot} from 'remotion';
import {ScientificExact,type Plan} from './formatos/ScientificExactE4013';
registerRoot(()=> <Composition id="ExactE4013" component={ScientificExact} width={720} height={1280} fps={30} durationInFrames={240} defaultProps={{plan:{} as Plan,probe:false}} calculateMetadata={({props})=>{const p=props.plan;if(!['dna','waves'].includes(p.kind)||p.duration!==240||!p.source.startsWith('https://'))throw Error('EXACT_PLAN');return {durationInFrames:p.duration};}}/>);
