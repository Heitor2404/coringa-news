/** E414: única apresentação de mídia real. Câmera virtual 9:16 sobre a fonte, sem palco fixo. */
import React from 'react';
import {AbsoluteFill, Img, OffthreadVideo, Sequence, staticFile} from 'remotion';
export type Cam=[number,number,number,number];
export type Tela={schema:'coringa.tela.v1';sha256:string;dims:[number,number];modo:string;camera:Cam[];fundo?:string[];
  paineis?:{rect:[number,number,number,number];camera:Cam[];limites:[number,number];data?:string}[]};
const W=1080,H=1920;
const ease=(p:number)=>p*p*(3-2*p);
export const camAt=(k:Cam[],t:number):Cam=>{
  if(t<=k[0][0])return k[0];
  for(let i=1;i<k.length;i++)if(t<=k[i][0]){
    const a=k[i-1],b=k[i],p=ease((t-a[0])/Math.max(1e-6,b[0]-a[0]));
    // escala em progressão geométrica: aproximação percebida como constante
    return [t,a[1]+(b[1]-a[1])*p,a[2]+(b[2]-a[2])*p,a[3]*Math.pow(b[3]/a[3],p)];
  }
  return k[k.length-1];
};
export const telaValida=(t:Tela,asset?:string)=>t.schema==='coringa.tela.v1'&&/^[0-9a-f]{64}$/.test(t.sha256)&&Boolean(asset?.startsWith('film_editorial/'+t.sha256+'.'))&&
  t.dims.every(v=>v>0)&&[t.camera,...(t.paineis||[]).map(p=>p.camera)].every(c=>c.length>0&&c.every(k=>k.length===4&&k.every(Number.isFinite)&&k[3]>0));
// posição da fonte no painel; quando ela não cobre o painel, fica CENTRALIZADA
const place=(c:Cam,dims:[number,number],pw:number,ph:number)=>{
  const w=dims[0]*c[3],h=dims[1]*c[3];
  return {width:w,height:h,left:w<=pw?(pw-w)/2:Math.min(0,Math.max(pw-w,pw/2-c[1]*w)),top:h<=ph?(ph-h)/2:Math.min(0,Math.max(ph-h,ph/2-c[2]*h))};
};
export const TelaE414:React.FC<{aviso?:string;tela:Tela;asset:string;video:boolean;start:number;end:number;sourceIn:number;t:number}>=({aviso,tela,asset,video,start,end,sourceIn,t})=>{
  const painel=(rect:number[],cam:Cam[],key:number,data?:string)=>{
    const [x,y,r,b]=rect,c=camAt(cam,t),st:React.CSSProperties={position:'absolute',maxWidth:'none',...place(c,tela.dims,r-x,b-y)};
    return <div key={key} data-tela-e414={tela.modo} style={{position:'absolute',left:x,top:y,width:r-x,height:b-y,overflow:'hidden'}}>
      {video?<OffthreadVideo src={staticFile(asset)} muted startFrom={Math.max(0,Math.round(sourceIn*30))} style={st}/>:<Img src={staticFile(asset)} style={st}/>}
      {data&&<div style={{position:'absolute',left:64,top:key===0?226:48,fontFamily:'Inter,Arial,sans-serif',fontWeight:900,fontSize:96,lineHeight:1,color:'#F5F1E8',textShadow:'0 3px 14px rgba(0,0,0,.85),0 0 3px #000'}}>{data}</div>}
    </div>;
  };
  const f=tela.fundo||['#0B1420','#05090F'];
  const corpo=<AbsoluteFill style={{background:`linear-gradient(180deg,${f[0]} 0%,${f[1]} 100%)`}}>
    {tela.paineis?tela.paineis.map((p,i)=>painel(p.rect,p.camera,i,/^(19|20)\d\d$/.test(p.data||'')?p.data:undefined)):painel([0,0,W,H],tela.camera,0)}
    {aviso&&<div style={{position:'absolute',left:64,top:1500,fontFamily:'Inter,Arial,sans-serif',fontSize:30,fontWeight:700,color:'white',textShadow:'0 2px 6px #000,0 0 2px #000'}}>{aviso}</div>}
  </AbsoluteFill>;
  return video?<Sequence from={Math.round(start*30)} durationInFrames={Math.ceil((end-start)*30)}>{corpo}</Sequence>:corpo;
};
