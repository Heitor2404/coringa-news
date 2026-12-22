// PALCO PERSISTENTE (direção de arte 17/11). O cenário fica; as camadas entram e saem sobre ele.
// mapa    = MapLibre com BASE RASTER licenciada (Natural Earth II no largo; Sentinel-2 cloudless 2016 no detalhe), trocada
//           pela escala (fade por zoom), destaques translúcidos com contorno, rota medida, escala gráfica e atribuição.
//           A câmera vem do plano: cada beat enquadra o SEU território (roi) dentro do quadro livre da composição
//           (foco + âncora em tela), com pan ponderado pela escala na transição e deriva lenta no beat.
// tecnico = planta técnica escura (estrutura abstrata).   mesa = mesa de investigação: madeira escura, luz de luminária, profundidade.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Img, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import type * as ML from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import * as turf from '@turf/turf';
import { feature } from 'topojson-client';
import { geoMercator, geoPath } from 'd3-geo';
import { carregarML, arrumar } from '../MapaRota';
import { W, H, clamp, easeIO, lerp } from '../ident';
import type { FormatoProps, PalcoKey } from './tipos';
import { progresso, progressoMarcos } from './TempoVisualE200';
import { cruise, smoothAngle } from './GlobalMapMotionE396D';
import { relationBox } from './RelationCameraE446';
import { solveMapLabels } from './MapLabelLayoutE409';
import { cameraAngles,projectedBounds,selectStrength,validRequest,viewportCovered,wrapNear } from './CinematicMapCameraE444';

export const palcoEm = (pk: PalcoKey[], t: number) => {
  let i = 0;
  for (let k = 0; k < pk.length; k++) if (t >= pk[k].t) i = k;
  return i;
};

// ---------------------------------------------------------------- câmera (MESMA matemática de plano.camera_em)
export const mercX = (lon: number) => (lon + 180) / 360;
export const mercY = (lat: number) => { const s = Math.sin((Math.max(-85, Math.min(85, lat)) * Math.PI) / 180); return .5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI); };
const lonDe = (x: number) => x * 360 - 180;
const latDe = (y: number) => (Math.atan(Math.sinh(Math.PI * (1 - 2 * y))) * 180) / Math.PI;
type Cam = { foco: [number, number]; ancora: [number, number]; zoom: number };
const cam = (c: any, w=W, h=H): Cam => (c.foco ? c : { foco: c.centro, ancora: [w / 2, h / 2], zoom: c.zoom });

export function cameraEm(pk: PalcoKey[], t: number, w=W, h=H): { centro: [number, number]; zoom: number; fx: number; fy: number; ancora: [number, number] } {
  const ks = pk.filter(k => k.camera);
  if (!ks.length) return { centro: [0, 0], zoom: 2, fx: .5, fy: .5, ancora: [w / 2, h / 2] };
  let a = ks[0];
  for (const k of ks) if (t >= k.t) a = k;
  const i = ks.indexOf(a), ca = cam(a.camera,w,h), d = a.dur_camera ?? 1.2;
  let fx: number, fy: number, anc: [number, number], z: number;
  if (i > 0 && d > 0 && t < a.t + d) {
    const cb = cam(ks[i - 1].camera,w,h), e = a.camera_curve==='cruise' ? cruise((t-a.t)/d) : easeIO(clamp((t - a.t) / d));
    z = lerp(cb.zoom, ca.zoom, e);
    const u = Math.abs(ca.zoom - cb.zoom) < 1e-3 ? e : (2 ** -cb.zoom - 2 ** -z) / (2 ** -cb.zoom - 2 ** -ca.zoom);
    fx = lerp(mercX(cb.foco[0]), mercX(ca.foco[0]), u); fy = lerp(mercY(cb.foco[1]), mercY(ca.foco[1]), u);
    anc = [lerp(cb.ancora[0], ca.ancora[0], e), lerp(cb.ancora[1], ca.ancora[1], e)];
  } else {
    fx = mercX(ca.foco[0]); fy = mercY(ca.foco[1]); anc = ca.ancora;
    let dt = Math.max(0, t - a.t - (i > 0 ? Math.max(0, d) : 0) - (a.inicio_deriva??0));          // = plano.camera_em (1º beat deriva desde o quadro 0)
    const Td = (a as any).dur_deriva;
    if (Td) dt = Td * (1 - Math.cos(Math.PI * Math.min(1, dt / Td))) / 2;          // = plano.camera_em (recuo suavizado)
    z = ca.zoom + (a.deriva ?? 0) * dt;
    if ((a as any).zoom_teto != null && (a.deriva ?? 0) > 0) z = Math.min(z, Math.max(ca.zoom, (a as any).zoom_teto));   // = plano.camera_em
    const S = (a as any).ponto_fixo;
    if (S && z !== ca.zoom) {          // = plano.camera_em: a deriva converge para o protagonista
      const w0 = 512 * 2 ** ca.zoom, w1 = 512 * 2 ** z, gx = fx + (S[0] - anc[0]) / w0, gy = fy + (S[1] - anc[1]) / w0;
      fx = gx - (S[0] - anc[0]) / w1; fy = gy - (S[1] - anc[1]) / w1;
    }
  }
  // MESMA restrição do MapLibre (plano._restringir): zoom ≥ log2(h/512) e centro vertical dentro do mundo
  z = Math.max(z, Math.log2(h / 512));
  const ws = 512 * 2 ** z;
  let cy = fy - (anc[1] - h / 2) / ws;
  cy = Math.min(Math.max(cy, h / 2 / ws), 1 - h / 2 / ws);
  fy = cy + (anc[1] - h / 2) / ws;
  const cx = fx - (anc[0] - w / 2) / ws;
  return { centro: [lonDe(cx), latDe(cy)], zoom: z, fx, fy, ancora: anc };
}

const vis = (t: number, t0: number, t1?: number, e = .45, s = .3) => clamp((t - t0) / e) * (t1 == null ? 1 : clamp((t1 - t) / s));
const rampa = (z: number, de?: number | null, ate?: number | null) => (de == null ? 1 : clamp((z - (de - .5)) / .8)) * (ate == null ? 1 : clamp(((ate + .3) - z) / .8));

// véu da composição (legibilidade sem cobrir o território): interpolado na troca de beat
const VEUS: Record<string, string> = {
  // referência A: o mapa aparece SEM vinheta (legenda e créditos legíveis só pela sombra do texto)
  nenhum: 'transparent',
  topo: 'linear-gradient(180deg, rgba(3,6,12,.82) 0%, rgba(3,6,12,.55) 26%, rgba(3,6,12,0) 40%, rgba(3,6,12,0) 60%, rgba(3,6,12,.72) 100%)',
  base: 'linear-gradient(180deg, rgba(3,6,12,.5) 0%, rgba(3,6,12,0) 14%, rgba(3,6,12,0) 36%, rgba(3,6,12,.86) 46%, rgba(3,6,12,.9) 100%)',
  direita: 'linear-gradient(90deg, rgba(3,6,12,0) 0%, rgba(3,6,12,0) 50%, rgba(3,6,12,.86) 56%, rgba(3,6,12,.9) 100%), linear-gradient(180deg, rgba(3,6,12,0) 60%, rgba(3,6,12,.7) 100%)',
  documento: 'linear-gradient(180deg, rgba(3,6,12,.72) 0%, rgba(3,6,12,.62) 50%, rgba(3,6,12,.85) 100%)',
};

function escalaGrafica(lat: number, zoom: number) {
  const mpp = (40075016.686 * Math.cos((lat * Math.PI) / 180)) / (512 * 2 ** zoom);
  const alvo = 220 * mpp;
  const p = 10 ** Math.floor(Math.log10(alvo));
  const n = [5, 2, 1].map(k => k * p).find(v => v <= alvo) || p;
  return { px: n / mpp, txt: n >= 1000 ? `${(n / 1000).toLocaleString('pt-BR')} km` : `${n} m` };
}

// anel que cruza a linha de data (Rússia/Chukotka no world-atlas): longitude contínua, senão o MapLibre desenha faixas
// horizontais atravessando o mundo (reuso China × EUA, vista centrada no Pacífico)
function desenrolar(fc: any) {
  const anel = (r: number[][]) => { for (let i = 1; i < r.length; i++) { while (r[i][0] - r[i - 1][0] > 180) r[i][0] -= 360; while (r[i][0] - r[i - 1][0] < -180) r[i][0] += 360; } };
  for (const f of fc.features || []) {
    const g = f.geometry; if (!g) continue;
    if (g.type === 'Polygon') g.coordinates.forEach(anel);
    else if (g.type === 'MultiPolygon') g.coordinates.forEach((pp: number[][][]) => pp.forEach(anel));
    else if (g.type === 'LineString') anel(g.coordinates);
  }
  return fc;
}

// arco de círculo máximo com longitude CONTÍNUA (cruza a linha de data sem virar MultiLineString: o Pacífico EUA → Taiwan)
function arcoContinuo(a: number[], b: number[], n = 120) {
  const gc = turf.greatCircle(a, b, { npoints: n }) as any;
  const partes: number[][][] = gc.geometry.type === 'MultiLineString' ? gc.geometry.coordinates : [gc.geometry.coordinates];
  const pts: number[][] = [];
  for (const parte of partes) for (const p of parte) {
    const q = [...p];
    if (pts.length) { const ant = pts[pts.length - 1][0]; while (q[0] - ant > 180) q[0] -= 360; while (q[0] - ant < -180) q[0] += 360; }
    if (!pts.length || Math.hypot(q[0] - pts[pts.length - 1][0], q[1] - pts[pts.length - 1][1]) > 1e-6) pts.push(q);
  }
  return turf.lineString(pts);
}

export const PalcoMapa: React.FC<{ P: FormatoProps; opac: number }> = ({ P, opac }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const panel = P.e409_wide_panel;
  if(panel && (!P.documentary_layout || P.neo_benchmark || P.facility_clean_layout ||
      P.palco.length!==1 || P.palco[0].tipo!=='mapa' || P.rotas?.length || P.destaques?.length ||
      P.camadas.length || !P.rotulos?.length || P.rotulos.some(r=>r.estilo!=='ponto')))
    throw Error('E409-WIDE-PANEL-SCOPE');
  const [panelX,panelY,panelR,panelB]=panel?.box??[0,0,W,H];
  if(panel && (!panel.box.every(Number.isFinite)||panelX<0||panelY<0||panelR>W||panelB>H||panelR<=panelX||panelB<=panelY))
    throw Error('E409-WIDE-PANEL-BOX');
  const neo = P.neo_benchmark === true, global = neo && P.neo_global_style===true, e396e=global && P.neo_e396e===true, e396f=e396e && P.neo_e396f===true, e396g=e396f && P.neo_e396g===true, vw=panel?panelR-panelX:neo?width:W, vh=panel?panelB-panelY:neo?height:H;
  const t = frame / fps;
  const T = P.tokens.palco.mapa;
  const ref = useRef<HTMLDivElement>(null);
  const [map, setMap] = useState<ML.Map | null>(null);
  const [h0] = useState(() => delayRender('palco: mapa'));
  const fc = useMemo(() => {
    const o = P.geo?.topo?.objects || {};
    const fx = (k: string) => (o[k] ? desenrolar(feature(P.geo!.topo, o[k]) as any) : turf.featureCollection([]));
    return { paises: fx('paises'), lagos: fx('lagos'), rios: fx('rios'), rota: fx('rota') };
  }, [P.geo]);
  const riverReveals=P.e409_river_reveals??[];
  if(riverReveals.length && (!P.documentary_layout || P.neo_benchmark || panel ||
      riverReveals.some(r=>!r.nome || !Number.isFinite(r.t0) || !Number.isFinite(r.t1) || r.t0<0 || r.t1<=r.t0 ||
        !fc.rios.features.some((f:any)=>f.properties?.name===r.nome))))
    throw Error('E409-RIVER-REVEAL-SCOPE');
  const rota = fc.rota.features[0] as any;
  const km = rota ? turf.length(rota, { units: 'kilometers' }) : 0;
  // rota = trajeto medido do arquivo (OSM) OU conexão entre dois pontos (arco de círculo máximo, desenho do canal —
  // não é dado de terceiros): a mesma primitiva serve a canais, rotas comerciais e cadeias de fornecimento
  const linhas = useMemo(() => (P.rotas || []).map((r: any) => {
    if (r.arco) { const l = arcoContinuo(r.arco[0], r.arco[1]); return { l, km: turf.length(l, { units: 'kilometers' }) }; }
    return { l: rota, km };
  }), [P.rotas, rota, km]);
  const cor = (c?: string) => (c === 'agua' ? T.agua : c === 'destaque2' ? T.destaque2 : c === 'foco' ? ((T as any).foco || '#A8392B') : T.destaque);
  // 'foco' = território em foco da referência A: preenchimento OPACO, contorno fino escuro, sem brilho
  const foco = (d: any) => d.cor === 'foco';
  const rasters = P.rasters || [];
  const opacityRaster=(z:number,de?:number|null,ate?:number|null)=>{const v=rampa(z,de,ate);return e396g?v*v*(3-2*v):v;};
  const terrain=e396e?P.neo_terrain:undefined;
  const pitch=terrain?terrain.pitch*cruise((t-terrain.start)/(terrain.end-terrain.start)):0;
  const bearing=terrain?terrain.bearing*cruise((t-terrain.start)/(terrain.end-terrain.start)):0;
  const terrainEnabled=useRef(false);
  const relation=P.e446_relation;
  if(relation && (!P.documentary_layout || !P.e422_relation || P.e444_camera || relation.schema!=='coringa.cartography.relation.e446.v1' || relation.names.join('|')!==P.e422_relation.names.join('|')))throw Error('E446-RELATION-SCOPE');
  const requested=P.e444_camera;
  // The private ATLAS bridge creates this only after verifying named endpoints.
  // A geometry/facility or DEM proof has a different (existing) projection contract.
  const cinematic=requested&&validRequest(requested)&&P.documentary_layout&&!neo&&!panel&&
    !P.facility_clean_layout&&!riverReveals.length&&!P.rotas?.length&&!P.destaques?.length&&
    P.palco.length===1&&P.e422_relation?.names.join('|')===requested.names.join('|')&&
    P.rotulos?.length===2&&P.rotulos.every(r=>r.estilo==='ponto'&&requested.names.includes(r.nome))
    ?requested:undefined;
  const strength=useRef(0);
  function fitCinematic(m:ML.Map):number{
    if(!cinematic)return 0;
    const safe=(P as any).seguro;
    if(!safe)return 0;
    try{
      return selectStrength(Math.ceil(cinematic.duration*fps),(a,f)=>{
        const at=cinematic.start+f/fps, base=cameraEm(P.palco,at,vw,vh);
        const angles=cameraAngles(cinematic,at,a);
        m.jumpTo({center:base.centro,zoom:base.zoom,...angles});
        const center=m.getCenter();
        if(Math.abs(m.getZoom()-base.zoom)>1e-5||
          Math.abs(wrapNear(center.lng,base.centro[0])-base.centro[0])>1e-5||
          Math.abs(center.lat-base.centro[1])>1e-5||
          !viewportCovered(m,rasters,base.zoom,vw,vh))return false;
        const active=(P.rotulos??[]).filter(r=>vis(at,r.t0,r.t1)>0);
        const project=(ll:[number,number])=>m.project([wrapNear(ll[0],center.lng),ll[1]]);
        const pins=active.map(r=>project(r.lonlat));
        if(pins.some(p=>p.x<48||p.x>vw-48||p.y<120||p.y>vh-120))return false;
        if(P.e425_arrival&&at>=P.e425_arrival.t){
          const p=project(P.e425_arrival.lonlat);
          if(p.x<80||p.x>vw-80||p.y<160||p.y>1710)return false;
        }
        const r=P.palco[0].roi;
        if(r&&at>=((P.e425_arrival?.t)??(cinematic.duration*.5))){
          const b=projectedBounds([[r[0],r[1]],[r[0],r[3]],[r[2],r[1]],[r[2],r[3]]].map(v=>project(v as [number,number])));
          if(!b||b.x<0||b.y<0||b.x+b.w>vw||b.y+b.h>vh)return false;
        }
        return !!solveMapLabels(active.map((r,i)=>({x:pins[i].x+30,y:pins[i].y-28,w:Math.max(r.nome.length*32*.68+44,r.nome.length*30*.86+50),h:56})),pins,safe);
      });
    }catch(e){
      console.log('E444_CAMERA_FALLBACK',String(e));
      return 0;
    }finally{
      const base=cameraEm(P.palco,0,vw,vh);
      m.jumpTo({center:base.centro,zoom:base.zoom,pitch:0,bearing:0});
    }
  }


  useEffect(() => {
    const c0 = cameraEm(P.palco, 0, vw, vh);
    let m: ML.Map | null = null;
    const sources: any = Object.fromEntries(Object.entries(fc).map(([k, v]) => [k, { type: 'geojson', data: v }]));
    rasters.forEach(r => { sources[`r_${r.nome}`] = { type: 'image', url: staticFile(r.src), coordinates: r.cantos }; });
    (P.rotas || []).forEach((_, i) => { sources[`rota_${i}`] = { type: 'geojson', data: turf.featureCollection([]) }; });
    if(global && P.neo_follow) sources.rota_ativa={type:'geojson',data:turf.featureCollection([])};
    const grat: any[] = [];
    // gratícula da região do arquivo (Panamá: 1°; mundo: 10°)
    const rg = (P.geo?.meta as any)?.regiao || [-100, -10, -60, 30], passoG = rg[2] - rg[0] > 90 ? 10 : 1;
    const [g0, g1, g2, g3] = [Math.floor(rg[0] / passoG) * passoG - passoG * 4, Math.max(-80, Math.floor(rg[1] / passoG) * passoG - passoG * 4),
      Math.ceil(rg[2] / passoG) * passoG + passoG * 4, Math.min(80, Math.ceil(rg[3] / passoG) * passoG + passoG * 4)];
    for (let lo = g0; lo <= g2; lo += passoG) grat.push(turf.lineString([[lo, g1], [lo, g3]]));
    for (let la = g1; la <= g3; la += passoG) grat.push(turf.lineString([[g0, la], [g2, la]]));
    sources.grat = { type: 'geojson', data: turf.featureCollection(grat) };
    const temRaster = rasters.length > 0;
    const layers: any[] = [
      { id: 'mar', type: 'background', paint: { 'background-color': T.mar } },
      ...(temRaster ? [] : [{ id: 'terra', type: 'fill', source: 'paises', paint: { 'fill-color': T.terra } }]),
      ...rasters.map(r => ({ id: `r_${r.nome}`, type: 'raster', source: `r_${r.nome}`, paint: {
        'raster-opacity': 0, 'raster-fade-duration': 0, 'raster-resampling': 'linear',
        'raster-saturation': r.ajuste?.saturacao ?? 0, 'raster-contrast': r.ajuste?.contraste ?? 0,
        'raster-brightness-min': r.ajuste?.brilho_min ?? 0, 'raster-brightness-max': r.ajuste?.brilho_max ?? 1 } })),
      { id: 'grat', type: 'line', source: 'grat', paint: { 'line-color': '#DCE8FF', 'line-width': 1, 'line-opacity': 0 } },
      ...(P.destaques || []).map((d, i) => ({ id: `dest_${i}`, type: 'fill', source: d.fonte, filter: ['==', ['get', 'name'], d.nome],
        paint: { 'fill-color': cor(d.cor), 'fill-opacity': 0 } })),
      { id: 'borda', type: 'line', source: 'paises', paint: { 'line-color': temRaster ? '#F4F1EA' : T.borda, 'line-width': 1.6, 'line-opacity': neo ? 0 : temRaster ? ((T as any).fronteira_opacidade ?? .42) : .8, 'line-dasharray': temRaster ? [3, 2] : [1, 0] } },
      ...(temRaster ? [] : [{ id: 'lagos', type: 'fill', source: 'lagos', paint: { 'fill-color': T.agua, 'fill-opacity': .9 } }]),
      ...(P.destaques || []).flatMap((d, i) => [
        { id: `destg_${i}`, type: 'line', source: d.fonte, filter: ['==', ['get', 'name'], d.nome], paint: { 'line-color': cor(d.cor), 'line-width': 16, 'line-blur': 12, 'line-opacity': 0 } },
        { id: `destl_${i}`, type: 'line', source: d.fonte, filter: ['==', ['get', 'name'], d.nome], layout: { 'line-join': 'round' },
          paint: { 'line-color': foco(d) ? 'rgba(70,16,10,.85)' : cor(d.cor), 'line-width': foco(d) ? 1.6 : 4.5, 'line-opacity': 0 } }]),
      ...riverReveals.flatMap((r,i)=>[
        {id:'river_edge_'+i,type:'line',source:'rios',filter:['==',['get','name'],r.nome],layout:{'line-cap':'round','line-join':'round'},
          paint:{'line-color':'#071A29','line-width':12,'line-opacity':0}},
        {id:'river_real_'+i,type:'line',source:'rios',filter:['==',['get','name'],r.nome],layout:{'line-cap':'round','line-join':'round'},
          paint:{'line-color':'#53DAFF','line-width':6,'line-opacity':0}}
      ]),
      ...(P.rotas || []).flatMap((r, i) => [
        { id: `rota_s_${i}`, type: 'line', source: `rota_${i}`, layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#000', 'line-width': neo ? 5 : 24, 'line-opacity': neo ? 0 : .5, 'line-blur': 8 } },
        { id: `rota_c_${i}`, type: 'line', source: `rota_${i}`, layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#0B0F17', 'line-width': neo ? (P.neo_route_overview ? 8 : 5) : 15 } },
        { id: `rota_l_${i}`, type: 'line', source: `rota_${i}`, layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': cor(r.cor), 'line-width': (r as any).largura ?? 9 } }]),
      ...(global && P.neo_follow ? [{id:'rota_ativa',type:'line',source:'rota_ativa',layout:{'line-cap':'round','line-join':'round'},paint:{'line-color':'#FFD56A','line-width':7}}] : []),
    ];
    carregarML().then(ml => {
      m = new ml.Map({ container: ref.current!, style: { version: 8, sources, layers } as any, center: c0.centro, zoom: c0.zoom, interactive: false,
        fadeDuration: 0, attributionControl: false, maxZoom: 18, canvasContextAttributes: { preserveDrawingBuffer: true, antialias: true } as any } as any);
      m.on('error', (e: any) => console.log('MAPLIBRE_ERRO', String(e && (e.error?.message || e.message || e))));
      m.on('load', () => {
        if(!m)return;
        strength.current=fitCinematic(m);
        (window as any).__coringaCameraE444={mode:strength.current>0?'PERSPECTIVE':'PLANAR',strength:strength.current};
        if(cinematic)console.log('E444_CAMERA_PATH',strength.current);
        (window as any).__mapa = m; setMap(m); continueRender(h0);
      });
    });
    return () => { m && m.remove(); };
  }, []);

  const baseCamera = cameraEm(P.palco, t, vw, vh);
  const follow = neo ? P.neo_follow : undefined;
  const travel = follow ? (global ? cruise((t-follow.start)/(follow.end-follow.start)) : progresso(t,follow.start,follow.end,'easeIO')) : 0;
  const routeProgress = follow ? lerp(follow.from??0,follow.to??1,travel) : 0;
  const routeHead = follow && rota && km>0 && t>=follow.start ? turf.along(rota,km*routeProgress,{units:'kilometers'}).geometry.coordinates as [number,number] : null;
  // Same clock and geometry as lineSliceAlong: no invented vessel position.
  const routeAhead = routeHead ? turf.along(rota,Math.min(km,km*routeProgress+.3),{units:'kilometers'}).geometry.coordinates : null;
  const routeBehind = routeHead ? turf.along(rota,Math.max(0,km*routeProgress-.3),{units:'kilometers'}).geometry.coordinates : null;
  const heading = routeAhead && routeBehind ? (global ? smoothAngle((e396g?[-3,-2,-1,0,1,2,3]:[-1.8,-.9,0,.9,1.8]).map(offset=>{
    const at=Math.min(km,Math.max(0,km*routeProgress+offset));
    return turf.bearing(turf.along(rota,Math.max(0,at-(e396g?1.6:1.1)),{units:'kilometers'}),turf.along(rota,Math.min(km,at+(e396g?1.6:1.1)),{units:'kilometers'}));
  })) : turf.bearing(routeBehind,routeAhead)) : 0;
  const blend = follow ? progresso(t,follow.start,follow.start+(e396f?1.1:global?2.2:1.25),'easeIO') : 0;
  const trackingCamera = routeHead && follow ? {...baseCamera,centro:[lerp(baseCamera.centro[0],routeHead[0],blend),lerp(baseCamera.centro[1],routeHead[1],blend)] as [number,number],zoom:lerp(baseCamera.zoom,follow.zoom,travel)} : baseCamera;
  const returnToOverview=follow?.overview_end!=null?cruise((t-follow.end)/(follow.overview_end-follow.end)):0;
  const c=returnToOverview>0?{...trackingCamera,centro:[lerp(trackingCamera.centro[0],baseCamera.centro[0],returnToOverview),lerp(trackingCamera.centro[1],baseCamera.centro[1],returnToOverview)] as [number,number],zoom:lerp(trackingCamera.zoom,baseCamera.zoom,returnToOverview)}:trackingCamera;
  // o quadro só é liberado DEPOIS que rótulos/território foram recalculados com a câmera deste quadro (sem atraso de 1 quadro)
  const [pronto, setPronto] = useState(-1);
  const pend = useRef<number | null>(null);
  useEffect(() => {
    if (pronto !== frame || pend.current == null) return;
    if(relation){
      const nodes=Array.from(ref.current?.parentElement?.querySelectorAll<HTMLElement>('[data-e446-label]')??[]);
      const active=(P.rotulos??[]).filter(r=>vis(t,r.t0,r.t1)>0);
      if(nodes.length!==active.length||nodes.some((n,i)=>n.dataset.e446Label!==active[i].nome||n.scrollWidth>n.clientWidth+1||n.scrollHeight>n.clientHeight+1))
        throw Error('E446-RELATION-LABEL-TEXT-OVERFLOW');
    }
    (window as any).__mapaQuadro = frame;
    const h = pend.current; pend.current = null; continueRender(h);
  }, [pronto, frame]);
  useEffect(() => {
    if (!map) return;
    const h = delayRender(`palco mapa ${frame}`);
    pend.current = h;
    if(terrain && t>=terrain.start && !terrainEnabled.current){
      map.addSource('neo_dem',{type:'raster-dem',tiles:[staticFile(terrain.src)+'/{z}/{x}/{y}.png'],tileSize:256,encoding:'terrarium',minzoom:terrain.zoom,maxzoom:terrain.zoom,bounds:terrain.bounds});
      map.setTerrain({source:'neo_dem',exaggeration:terrain.exaggeration});terrainEnabled.current=true;
    } else if(terrain && t<terrain.start && terrainEnabled.current){
      map.setTerrain(null);map.removeSource('neo_dem');terrainEnabled.current=false;
    }
    const angles=cinematic?cameraAngles(cinematic,t,strength.current):undefined;
    map.jumpTo({ center: c.centro, zoom: c.zoom, ...(terrain?{pitch,bearing}:angles??(relation?{pitch:0,bearing:0}:{})) });
    if(cinematic)(window as any).__coringaCameraE444={mode:strength.current>0?'PERSPECTIVE':'PLANAR',
      strength:strength.current,frame,pitch:map.getPitch(),bearing:map.getBearing()};
    rasters.forEach(r => map.setPaintProperty(`r_${r.nome}`, 'raster-opacity', opacityRaster(c.zoom, r.de, r.ate)));
    map.setPaintProperty('grat', 'line-opacity', neo || relation ? 0 : .09 * clamp((7.6 - c.zoom) / 1.2));
    (P.destaques || []).forEach((d, i) => {
      const v = vis(t, d.t0, d.t1, .6, .5);
      map.setPaintProperty(`dest_${i}`, 'fill-opacity', (e396e ? .10 : foco(d) ? ((T as any).pais_opacidade ?? .9) : d.fonte === 'lagos' ? .38 : .26) * v);
      map.setPaintProperty(`destg_${i}`, 'line-opacity', e396e || foco(d) ? 0 : .55 * v);
      map.setPaintProperty(`destl_${i}`, 'line-opacity', v);
    });
    riverReveals.forEach((r,i)=>{
      // Reveal the observed river as a whole, never simulate its discharge.
      const a=vis(t,r.t0,r.t1,.65,.15);
      map.setPaintProperty('river_edge_'+i,'line-opacity',a*.9);
      map.setPaintProperty('river_real_'+i,'line-opacity',a);
    });
    (P.rotas || []).forEach((r, i) => {
      const k = (r.marcos_progresso ? progressoMarcos(t,r.marcos_progresso,r.interpolacao!) : progresso(t,r.t0,r.t1,'easeIO')) * (r.ate ?? 1);
      const some = r.some != null ? clamp((r.some - t) / .4 + 1) : 1;
      // trecho com direção: de (fração) → para (fração); a água "desce" do lago para cada mar no instante da fala
      const de = (r as any).de ?? 0, para = (r as any).para ?? 1, fim = de + (para - de) * k;
      const a0 = Math.min(de, fim), a1 = Math.max(de, fim);
      const { l: lr, km: kr } = linhas[i] || { l: rota, km };
      const parte = !lr || k <= 0 || some <= 0 || a1 - a0 < 1e-4 ? turf.featureCollection([]) : turf.featureCollection([turf.lineSliceAlong(lr, kr * a0, Math.max(kr * a0 + .01, kr * a1), { units: 'kilometers' })]);
      (map.getSource(`rota_${i}`) as ML.GeoJSONSource).setData(parte as any);
      ['rota_l_', 'rota_c_'].forEach(id => map.setPaintProperty(`${id}${i}`, 'line-opacity', some));
      map.setPaintProperty(`rota_s_${i}`, 'line-opacity', neo || relation ? 0 : .5 * some);
    });
    if(global && follow && rota && km>0){
      const from=follow.from??0, to=routeProgress;
      const active=routeHead && to-from>.00001?turf.featureCollection([turf.lineSliceAlong(rota,km*from,km*to,{units:'kilometers'})]):turf.featureCollection([]);
      (map.getSource('rota_ativa') as ML.GeoJSONSource).setData(active as any);
    }
    map.once('idle', () => {
      if(panel){
        const actual=map.getCenter(), z=map.getZoom(), world=512*2**c.zoom;
        if(Math.abs(z-c.zoom)>1e-5 || Math.abs(mercY(actual.lat)-mercY(c.centro[1]))*world>.75 ||
          Math.abs(((actual.lng-c.centro[0]+540)%360)-180)*world/360>.75)
          throw Error('E409-WIDE-PANEL-CAMERA-DRIFT');
        for(const r of P.rotulos??[]){
          const longitude=r.lonlat[0]+360*Math.round((c.centro[0]-r.lonlat[0])/360);
          const p=map.project([longitude,r.lonlat[1]]);
          const ex=vw/2+(mercX(longitude)-mercX(c.centro[0]))*world;
          const ey=vh/2+(mercY(r.lonlat[1])-mercY(c.centro[1]))*world;
          if(Math.hypot(p.x-ex,p.y-ey)>.9 || p.x<47 || p.x>vw-47 || p.y<47 || p.y>vh-47)
            throw Error('E409-WIDE-PANEL-PROJECTION');
        }
      }
      if(terrain&&t>=terrain.end){const z=map.queryTerrainElevation(c.centro);if(z==null||!Number.isFinite(z))throw Error('E396E-DEM-NOT-LOADED');}
      if(relation){
        const center=map.getCenter(),zoom=map.getZoom();
        if(Math.abs(zoom-c.zoom)>1e-5||Math.abs(wrapNear(center.lng,c.centro[0])-c.centro[0])>1e-5||Math.abs(center.lat-c.centro[1])>1e-5||
          !viewportCovered(map,rasters,zoom,vw,vh))throw Error('E446-RELATION-CAMERA-DRIFT');
        const labels=(P.rotulos??[]).filter(r=>vis(t,r.t0,r.t1)>0).map(r=>{
          const p=map.project([wrapNear(r.lonlat[0],center.lng),r.lonlat[1]]);
          const b=relationBox(r.nome,p,relation.sides[r.nome]);
          return {name:r.nome,pin:[p.x,p.y],box:[b.x,b.y,b.w,b.h]};
        });
        console.log('E446_RELATION_FRAME '+JSON.stringify({frame,zoom,pitch:map.getPitch(),bearing:map.getBearing(),labels}));
      }
      if(cinematic){
        const actual={frame,pitch:map.getPitch(),bearing:map.getBearing(),strength:strength.current};
        const expected=cameraAngles(cinematic,t,strength.current);
        if(Math.abs(actual.pitch-expected.pitch)>.01||Math.abs(actual.bearing-expected.bearing)>.01)
          throw Error('E444_CAMERA_RENDER_DRIFT');
        console.log('E444_CAMERA_FRAME '+JSON.stringify(actual));
      }
      setPronto(frame);});
    map.triggerRepaint();
  }, [map, frame]);

  // véu: composição atual × anterior (dissolve 0,6 s)
  const ki = palcoEm(P.palco, t), ka = P.palco[ki], kb = ki > 0 ? P.palco[ki - 1] : null;
  const kv = clamp((t - ka.t) / .6);
  const veuA = VEUS[ka.veu || 'nenhum'], veuB = kb ? VEUS[kb.veu || 'nenhum'] : null;
  const desfoque = ((ka.veu === 'documento' ? kv : 0) + (kb?.veu === 'documento' ? 1 - kv : 0)) * 5;

  const proj = (ll: [number, number]) => panel ? (()=> {
    const lon=ll[0]+360*Math.round((c.centro[0]-ll[0])/360), ws=512*2**c.zoom;
    return {x:panelX+vw/2+(mercX(lon)-mercX(c.centro[0]))*ws,y:panelY+vh/2+(mercY(ll[1])-mercY(c.centro[1]))*ws};
  })() : global && !terrain ? {x:vw/2+(mercX(ll[0])-mercX(c.centro[0]))*512*2**c.zoom,y:vh/2+(mercY(ll[1])-mercY(c.centro[1]))*512*2**c.zoom} : (map ? map.project((relation||cinematic&&strength.current>0)?[wrapNear(ll[0],map.getCenter().lng),ll[1]]:ll) : { x: -999, y: -999 });
  const rots = (relation && (!map||pronto!==frame)?[]:P.rotulos || []).filter(r => {if(!panel&&vis(t,r.t0,r.t1)<=0)return false;if(!neo)return true;const p=proj(r.lonlat);return p.x>65&&p.x<vw-65&&p.y>65&&p.y<vh-100;});
  const caixas = rots.map(r => { const p = proj(r.lonlat); const fs = e396e ? 22 : neo ? 20 : r.estilo === 'oceano' ? 30 : 32; const w = r.nome.length * fs * .68 + 44;
    return r.estilo === 'ponto' ? { x: p.x + 30, y: p.y - 28, w, h: 56 } : { x: p.x - w / 2, y: p.y - 24, w, h: 48 }; });
  // rótulos do mapa dentro da área segura das plataformas (topo, margem, coluna de ícones, faixa da legenda)
  const S = panel?{esq:panelX,topo:panelY,base:panelB,dir_max:panelR,direita:[]}:(P as any).seguro;
  const legacyPos = arrumar(caixas).map(q => {
    if (!S) return q;
    const xd = (y0: number, y1: number) => Math.min(S.dir_max, ...S.direita.filter((d: any) => y1 > d.de_y && y0 < d.ate_y).map((d: any) => d.x));
    const y = Math.min(Math.max(q.y, S.topo), S.base - q.h);
    const x = Math.min(Math.max(q.x, S.esq), xd(y, y + q.h) - q.w);
    return { ...q, x, y };
  });
  // Native documentary map: multi-point labels must not collide AFTER
  // applying safe areas. The isolated E409 locator proof exposed this defect.
  // MapLibre has no meaningful projected point until its load event.
  const multiDoc=!relation&&!!map && (!cinematic||pronto===frame) && P.documentary_layout===true && S && rots.length>0 && rots.every(r=>r.estilo==='ponto');
  const resolved=multiDoc?solveMapLabels(caixas.map((q,i)=>({...q,w:Math.max(q.w,rots[i].nome.length*30*.86+50)})),rots.map(r=>proj(r.lonlat)),S):null;
  if(multiDoc&&!resolved)throw Error('E409-ATLAS-MULTI-LABEL-NO-SAFE-LAYOUT');
  const pos=relation?rots.map(r=>relationBox(r.nome,proj(r.lonlat),relation.sides[r.nome])):resolved??legacyPos;
  // território do beat em tela (para a medição nos quadros renderizados: nada de camada por cima)
  const roi = ka.roi && map ? (() => {
    const [w,s,e,n]=ka.roi!;
    if(!cinematic||strength.current===0){const a=proj([w,n]),b=proj([e,s]);return{x:a.x,y:a.y,w:b.x-a.x,h:b.y-a.y};}
    return projectedBounds([proj([w,n]),proj([e,n]),proj([e,s]),proj([w,s])]);
  })() : null;
  const esc = escalaGrafica(c.centro[1], c.zoom);
  // créditos cartográficos AUTOMÁTICOS: só das camadas visíveis neste quadro (manifesto motor4/formatos/dados/atribuicoes.json)
  const CR = P.creditos?.datasets || {};
  const creditRight = e396g || P.documentary_layout === true;
  const rotaVis = (P.rotas || []).some((r: any) => !r.arco && t >= r.t0 && (r.some == null || t < r.some + .4));   // só o trajeto OSM exige ODbL
  const vis_ds = new Set<string>(['ne_vetor']);
  rasters.forEach(r => { if (rampa(c.zoom, r.de, r.ate) > .02 && (r as any).dataset) { vis_ds.add((r as any).dataset); if ((r as any).dataset === 's2_2016') vis_ds.add('terrain_tiles'); ((r as any).datasets_extra || []).forEach((d: string) => vis_ds.add(d)); } });
  if (rotaVis) vis_ds.add('osm_rota');
  // obrigatórias (licença) sempre; cortesia (domínio público) só se couber em 2 linhas da faixa própria
  const cx0 = P.creditos?.caixa || [72, 1174, 936, 46], pxc = (P.creditos as any)?.px || 18, lnc = (P.creditos as any)?.linha || 22;
  const cabe = (xs: string[]) => xs.join(' · ').length * pxc * .6 <= Math.floor(cx0[3] / lnc) * (cx0[2] - 8) * .97;
  const obrig = new Set<string>((P.creditos as any)?.obrigatorias || []);
  let atrib = Object.keys(CR).length ? [...new Set([...vis_ds].filter(d => CR[d] && obrig.has(d)).map(d => CR[d]))]
    : [...new Set([...rasters.filter(r => rampa(c.zoom, r.de, r.ate) > .02).map(r => r.atribuicao), ...(P.geo?.meta?.atribuicao || [])])];
  // créditos de FOTO de pinos visíveis (estilo da referência: tudo na faixa de créditos) — obrigatórios (CC BY-SA)
  const extras = (((P.creditos as any)?.extras || []) as any[]).filter(e => t >= e.t0 && t <= e.t1 + .3).map(e => e.txt);
  atrib = [...new Set([...extras, ...atrib])];
  for (const d of [...vis_ds].filter(d => !e396f && CR[d] && !obrig.has(d))) { const tent = [CR[d], ...atrib.filter(x => x !== CR[d])]; if (!atrib.includes(CR[d]) && cabe(tent)) atrib = tent; }
  return (
    <div style={{ position: 'absolute', inset: 0, opacity: opac }}>
      <div ref={ref} style={{ position: 'absolute', left: panelX, top: panelY, width: vw, height: vh, filter: desfoque > .05 ? `blur(${desfoque}px)` : undefined }} />
      {veuB && <div style={{ position: 'absolute', inset: 0, background: veuB, opacity: 1 - kv }} />}
      <div style={{ position: 'absolute', inset: 0, background: veuA, opacity: kb ? kv : 1 }} />
      {roi && <div data-roi="1" style={{ position: 'absolute', left: roi.x, top: roi.y, width: roi.w, height: roi.h, pointerEvents: 'none' }} />}
      {/* escala gráfica: o espectador lê a distância (direção de arte: "escala legível") */}
      {!neo && c.zoom >= 6.5 && ka.veu !== 'documento' && (
        <div data-meta="escala" style={{ position: 'absolute', left: (P.documentary_layout ? ((P as any).seguro?.dir_max ?? 770)-10 : 1008) - esc.px, top: P.facility_clean_layout ? 1510 : P.documentary_layout ? 540 : 318, width: esc.px, opacity: .92 }}>
          <div style={{ height: 8, borderLeft: '3px solid #fff', borderRight: '3px solid #fff', borderBottom: '3px solid #fff', boxShadow: '0 2px 6px rgba(0,0,0,.7)' }} />
          <div style={{ position: 'absolute', right: 0, top: -28, fontFamily: P.tokens.fontes.dado, fontWeight: 700, fontSize: 20, color: '#fff', textShadow: '0 1px 6px #000', whiteSpace: 'nowrap' }}>{esc.txt}</div>
        </div>)}
      {/* atribuição obrigatória (CC BY / ODbL): inteira, legível, faixa própria acima da legenda; muda com as camadas visíveis */}
      {(!e396f || atrib.length>0) && <div data-atribuicao={[...vis_ds].sort().join(',')} data-meta="atribuicao" style={{ position: 'absolute', left: cx0[0], top: cx0[1], width: cx0[2], height: cx0[3],
        display: 'flex', alignItems: 'flex-end', fontFamily: P.tokens.fontes.dado, fontSize: pxc, lineHeight: `${lnc}px`, color: creditRight?'rgba(255,255,255,.93)':'rgba(255,255,255,.82)',
        textShadow: '0 1px 3px #000, 0 0 8px rgba(0,0,0,.9)' }}><span style={{ display: 'block', width: '100%',textAlign:creditRight?'right':'left',overflowWrap:creditRight?'anywhere':undefined }}>{atrib.join(' · ')}</span></div>}
      {routeHead && (follow?.ship ? <svg aria-label="Embarcação ilustrativa" width={e396f?28:e396e?24:global?20:26} height={e396f?44:e396e?38:global?32:42} viewBox="0 0 26 42" style={{position:'absolute',left:proj(routeHead).x-(e396f?14:e396e?12:global?10:13),top:proj(routeHead).y-(e396f?22:e396e?19:global?16:21),transform:`rotate(${heading}deg)`,filter:'drop-shadow(0 2px 3px #111)',pointerEvents:'none'}}><path d="M13 1 L23 12 V36 Q13 42 3 36 V12 Z" fill="#EDE8DE" stroke="#1D2326" strokeWidth="1.7"/><path d="M7 14 H19 V30 H7Z" fill="#D4473F"/><path d="M7 19 H19 M7 24 H19 M13 14 V30" stroke="#F5B7A9" strokeWidth=".8"/><rect x="7" y="32" width="12" height="4" fill="#545C61"/></svg> : <div style={{position:'absolute',left:proj(routeHead).x-5,top:proj(routeHead).y-5,width:10,height:10,borderRadius:'50%',background:'#F6E9DC',border:'2px solid #D4473F',boxShadow:'0 0 4px #000',pointerEvents:'none'}}/>)}
      {neo && follow?.ship && routeHead && <div style={{position:'absolute',left:e396e?((P as any).seguro?.esq??24):24,top:e396e?((P as any).seguro?.topo??30):30,fontFamily:P.tokens.fontes.dado,fontSize:18,fontWeight:700,color:'#fff',textShadow:'0 1px 4px #000'}}>{e396e?'TRAVESSIA ILUSTRATIVA':global?'PERCURSO ILUSTRATIVO · TRECHO':'TRAVESSIA ILUSTRATIVA'}</div>}
      {e396e && P.neo_connections_until && t<P.neo_connections_until && <div style={{position:'absolute',left:(P as any).seguro?.esq??24,top:(P as any).seguro?.topo??30,fontFamily:P.tokens.fontes.dado,fontSize:17,color:'#fff',textShadow:'0 1px 5px #000'}}>CONEXÕES GEOGRÁFICAS · NÃO ROTAS REAIS</div>}
      {terrain && !e396f && t>=terrain.start && <div style={{position:'absolute',left:(P as any).seguro?.esq??24,top:(P as any).seguro?.topo??30,fontFamily:P.tokens.fontes.dado,fontSize:16,color:'#fff',textShadow:'0 1px 5px #000'}}>RELEVO REAL · TERRAIN TILES / USGS</div>}
      {P.facility_clean_layout && P.facility_locator && (() => {
        const l=P.facility_locator, [x,y,r,b]=l.box;
        // Exact same camera clock as the raster, not a static screen pin.
        const scale=512*2**c.zoom;
        const p={x:vw/2+(mercX(l.lonlat[0])-mercX(c.centro[0]))*scale,
                 y:vh/2+(mercY(l.lonlat[1])-mercY(c.centro[1]))*scale};
        const alpha=vis(t,l.t0,undefined,.45);
        if(alpha<=0 || (l.t1!=null && t>l.t1))return null;
        const cx=Math.max(x+30,Math.min(r-30,p.x)), endY=b+8;
        const bendY=endY+28;
        // Stroke only, no opaque marker/card on the installation.
        const points=`${p.x},${p.y} ${p.x},${bendY+20} ${cx},${bendY} ${cx},${endY}`;
        const font=Math.min(38,Math.floor((r-x-12)/(l.nome.length*.64)));
        return <svg width={vw} height={vh} data-facility-locator="peripheral" style={{position:'absolute',inset:0,opacity:alpha,pointerEvents:'none'}}>
          <polyline points={points} fill="none" stroke="#101820" strokeWidth="6" strokeLinejoin="round" strokeLinecap="round" />
          <polyline points={points} fill="none" stroke="#F4D16D" strokeWidth="2.8" strokeLinejoin="round" strokeLinecap="round" />
          <circle cx={p.x} cy={p.y} r="5.5" fill="none" stroke="#F4D16D" strokeWidth="2.4"/>
          <text x={(x+r)/2} y={y+(b-y+font*.7)/2} textAnchor="middle" fontFamily={P.tokens.fontes.titulo} fontSize={font} fontWeight="800" fill="#FFFFFF" stroke="#101820" strokeWidth="5" paintOrder="stroke" strokeLinejoin="round">{l.nome}</text>
        </svg>;
      })()}
      {P.documentary_layout===true && !relation && P.e422_relation && (() => {
        const names=P.e422_relation.names;
        const root=rots.find(r=>r.nome===names[0]);
        if(!root)return null;
        const a=proj(root.lonlat);
        if(![a.x,a.y].every(Number.isFinite)||a.x<0||a.y<0||a.x>W||a.y>H)return null;
        const ends=rots.filter(r=>names.slice(1).includes(r.nome));
        if(!ends.length)return null;
        return <svg width={W} height={H} style={{position:'absolute',inset:0,pointerEvents:'none'}} aria-label="Relação geográfica, não trajetória medida">
          {ends.map(r=>{const b=proj(r.lonlat),v=Math.min(vis(t,r.t0,r.t1),vis(t,root.t0,root.t1));
            if(b.x<0||b.y<0||b.x>W||b.y>H)return null;
            const g=easeIO(clamp((t-Math.max(root.t0,r.t0))/.65));
            return <line key={r.nome} x1={a.x} y1={a.y} x2={a.x+(b.x-a.x)*g} y2={a.y+(b.y-a.y)*g} stroke="#F4D16D" strokeWidth={2.5} strokeDasharray="7 9" opacity={.72*v}/>;})}
          <text x={W/2} y={Math.max(80,Math.min(1620,(S?.base??1660)-34))} fill="#F5F2EB" textAnchor="middle" fontSize={18} fontWeight={700} stroke="#102030" strokeWidth={3} paintOrder="stroke">RELAÇÃO GEOGRÁFICA · NÃO TRAJETO</text>
        </svg>;
      })()}
      {P.documentary_layout===true && map && P.e425_arrival && t>=P.e425_arrival.t && (() => {
        const a=P.e425_arrival, p=proj(a.lonlat);
        if(![p.x,p.y].every(Number.isFinite)||p.x<40||p.y<40||p.x>vw-40||p.y>vh-40)return null;
        const v=Math.max(0,Math.min(1,(t-a.t)/.3));
        return <svg width={vw} height={vh} data-e425-arrival="verified-coordinate" style={{position:'absolute',inset:0,pointerEvents:'none',opacity:v}}>
          <circle cx={p.x} cy={p.y} r={32+10*(1-v)} fill="none" stroke="#101820" strokeWidth={5}/>
          <circle cx={p.x} cy={p.y} r={32+10*(1-v)} fill="none" stroke="#F4D16D" strokeWidth={2.6}/>
        </svg>;
      })()}
      {rots.map((r, i) => {
        const v = vis(t, r.t0, r.t1), p = proj(r.lonlat), q = pos[i];
        if(relation)return <React.Fragment key={r.nome}>
          <svg width={vw} height={vh} style={{position:'absolute',inset:0,opacity:v,pointerEvents:'none'}}>
            <line x1={p.x} y1={p.y} x2={Math.max(q.x,Math.min(q.x+q.w,p.x))} y2={Math.max(q.y,Math.min(q.y+q.h,p.y))} stroke='#F4D16D' strokeWidth={2.2}/>
            <circle cx={p.x} cy={p.y} r={14} fill='#101820' stroke='#F4D16D' strokeWidth={3}/>
            <circle cx={p.x} cy={p.y} r={4} fill='#F4D16D'/>
          </svg>
          <div data-rotulo="ponto" data-e446-label={r.nome} style={{position:'absolute',left:q.x,top:q.y,width:q.w,height:q.h,boxSizing:'border-box',display:'flex',justifyContent:'center',alignItems:'center',
            opacity:v,fontFamily:P.tokens.fontes.titulo,fontWeight:800,fontSize:28,lineHeight:'30px',color:'#fff',whiteSpace:'nowrap',textTransform:'uppercase',
            textShadow:'0 2px 3px #071521, 0 0 7px #071521',background:'rgba(8,19,29,.86)',borderRadius:4,padding:'4px 10px'}}>{r.nome}</div>
        </React.Fragment>;
        if (r.estilo === 'ponto') return (<React.Fragment key={i}>
          {P.documentary_layout===true && Math.hypot(p.x-Math.max(q.x,Math.min(q.x+q.w,p.x)),p.y-Math.max(q.y,Math.min(q.y+q.h,p.y)))>18 && <svg width={panel?W:vw} height={panel?H:vh} style={{position:'absolute',inset:0,opacity:v,pointerEvents:'none'}}><line x1={p.x} y1={p.y} x2={Math.max(q.x,Math.min(q.x+q.w,p.x))} y2={Math.max(q.y,Math.min(q.y+q.h,p.y))} stroke='#F4D16D' strokeWidth={2.0} strokeOpacity={.85}/></svg>}
          <div style={{ position: 'absolute', left: p.x - 12, top: p.y - 12, width: 24, height: 24, borderRadius: 12, background: P.tokens.cores.destaque,
            border: '4px solid #0B0F17', boxShadow: '0 0 0 3px #fff, 0 4px 14px rgba(0,0,0,.6)', opacity: v, transform: `scale(${.5 + .5 * v})` }} />
          <div data-rotulo="ponto" style={{ position: 'absolute', left: q.x, top: q.y, opacity: v, padding: '7px 16px', background: '#0B0F17',
            borderLeft: `6px solid ${P.tokens.cores.destaque}`, fontFamily: P.tokens.fontes.titulo, fontWeight: 900, fontSize: e396e ? 22 : 30, color: '#fff',
            textTransform: 'uppercase', whiteSpace: 'nowrap', boxShadow: '0 6px 18px rgba(0,0,0,.5)' }}>{r.nome}</div></React.Fragment>);
        return <div key={i} data-rotulo="area" style={{ position: 'absolute', left: q.x, top: q.y, width: q.w, textAlign: 'center', opacity: v,
          fontFamily: r.estilo === 'oceano' ? P.tokens.fontes.dado : P.tokens.fontes.titulo, fontWeight: global ? 700 : 800, fontSize: e396e ? 22 : neo ? 20 : r.estilo === 'oceano' ? 30 : 32,
          letterSpacing: neo ? 1.2 : r.estilo === 'oceano' ? 7 : 2, color: r.estilo === 'lago' ? '#E6F7FF' : '#F4F1EA', textTransform: 'uppercase',
          textShadow: '0 0 10px rgba(0,0,0,.9), 0 2px 14px rgba(0,0,0,.95)', whiteSpace: 'nowrap', fontStyle: r.estilo === 'oceano' ? 'italic' : undefined }}>{r.nome}</div>;
      })}
    </div>
  );
};

export const PalcoTecnico: React.FC<{ P: FormatoProps; opac: number }> = ({ P, opac }) => {
  // Preset ATLAS exclusivo: mapas/maquinario em marinho editorial; DOSSIÊ preserva o tema original.
  const T = ((P.formato === 'atlas' ? (P.tokens.palco as any).tecnico_atlas : null) || P.tokens.palco.tecnico) as any;
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const k = P.palco[palcoEm(P.palco, t)];
  const q = (P.composicoes?.[k.composicao || '']?.quadro) || [80, 420, 920, 600];
  const d = useMemo(() => {
    const o = P.geo?.topo?.objects;
    if (!o) return null;
    // d3-geo espera o anel externo no sentido horário; o TopoJSON vem no sentido do GeoJSON (anti-horário) → sem
    // rebobinar, o país vira o "resto do mundo" e o fitExtent enquadra um retângulo (achado na validação de 17/11)
    const fx = (n: string) => (o[n] ? (turf.rewind(feature(P.geo!.topo, o[n]) as any, { reverse: true }) as any) : null);
    const paises = fx('paises'), lagos = fx('lagos'), rota = fx('rota');
    const alvo = (paises?.features || []).filter((f: any) => f.properties?.name === (P.tecnico?.pais || 'Panama'));
    if (!alvo.length) return null;
    const pr = geoMercator().fitExtent([[q[0], q[1]], [q[0] + q[2], q[1] + q[3]]], { type: 'FeatureCollection', features: alvo } as any);
    const g = geoPath(pr);
    const viz = (paises?.features || []).filter((f: any) => !alvo.includes(f));
    return { pais: g({ type: 'FeatureCollection', features: alvo } as any) || '', viz: g({ type: 'FeatureCollection', features: viz } as any) || '',
      lagos: g({ type: 'FeatureCollection', features: (lagos?.features || []).filter((f: any) => !rota || turf.booleanIntersects(f, rota.features[0])) } as any) || '',
      rota: rota ? g(rota) || '' : '' };
  }, [P.geo, q[0], q[1], q[2], q[3]]);
  const esp = T.grade_px || 170;
  return (
    <div style={{ position: 'absolute', inset: 0, opacity: opac, background: `radial-gradient(ellipse at 50% 42%, ${T.fundo2 || '#0B1A2A'} 0%, ${T.fundo} 72%)` }}>
      <svg width={W} height={H} style={{ position: 'absolute', inset: 0 }}>
        <defs>
          <pattern id="grade" width={esp / 5} height={esp / 5} patternUnits="userSpaceOnUse"><path d={`M${esp / 5} 0H0V${esp / 5}`} fill="none" stroke={T.grade} strokeWidth="1" /></pattern>
          <pattern id="grade5" width={esp} height={esp} patternUnits="userSpaceOnUse"><path d={`M${esp} 0H0V${esp}`} fill="none" stroke={T.grade_maior || T.grade} strokeWidth="2" /></pattern>
          <filter id="brilho"><feGaussianBlur stdDeviation="6" /></filter>
        </defs>
        <rect width={W} height={H} fill="url(#grade)" />
        <rect width={W} height={H} fill="url(#grade5)" />
        {/* Isolinhas de relevo quase invisiveis: textura de mapa, nao desenho escolar nem grade verde. */}
        {P.formato === 'atlas' && <g fill="none" stroke={T.topografia || 'rgba(127,179,195,.07)'} strokeWidth={2} strokeLinecap="round">
          <path d="M-110 512 C145 360 245 670 510 496 S925 452 1190 302" />
          <path d="M-95 552 C165 398 255 710 524 538 S930 499 1175 357" />
          <path d="M-100 593 C174 439 284 754 549 580 S943 538 1180 402" />
          <path d="M-125 1660 C165 1492 276 1848 561 1674 S921 1588 1220 1444" />
          <path d="M-135 1704 C175 1536 288 1888 575 1710 S938 1634 1218 1494" />
        </g>}
        {d && <>
          <path d={d.viz} fill="rgba(255,255,255,.025)" stroke={T.linha} strokeOpacity={.18} strokeWidth={2} />
          <path d={d.pais} fill={T.terra || '#0E2236'} stroke={T.linha} strokeOpacity={.35} strokeWidth={10} filter="url(#brilho)" />
          <path d={d.pais} fill={T.terra || '#0E2236'} stroke={T.linha} strokeOpacity={.85} strokeWidth={3} />
          <path d={d.lagos} fill={T.agua_fundo || 'rgba(127,227,240,.14)'} fillOpacity={.55} stroke={T.agua_topo || T.linha} strokeOpacity={.9} strokeWidth={2.5} />
          <path d={d.rota} fill="none" stroke={T.linha} strokeOpacity={.55} strokeWidth={3} strokeDasharray="10 8" />
        </>}
      </svg>
      <div style={{ position: 'absolute', inset: 0, background: 'radial-gradient(ellipse at 50% 45%, rgba(0,0,0,0) 45%, rgba(0,0,0,.6) 100%)' }} />
    </div>
  );
};

// MESA DE INVESTIGAÇÃO: madeira escura com veio e objetos fora de foco (imagem estática gerada por
// scripts/formatos_mesa.py — o filtro SVG por quadro estourou o tempo de render no Actions, 44114805861), luz de
// luminária, vinheta e aproximação lenta. Nada aleatório por quadro.
export const PalcoMesa: React.FC<{ P: FormatoProps; opac: number }> = ({ P, opac }) => {
  const T = P.tokens.palco.mesa as any;
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const resp = 1.03 + .025 * Math.sin((t / Math.max(1, P.duracao)) * Math.PI);
  return (
    <div style={{ position: 'absolute', inset: 0, opacity: opac, background: T.fundo, overflow: 'hidden' }}>
      <Img src={staticFile('formatos/mesa_madeira.jpg')} style={{ position: 'absolute', left: -60, top: -60, width: W + 120, height: H + 120,
        transform: `scale(${resp})`, transformOrigin: '50% 40%' }} />
      <div style={{ position: 'absolute', inset: 0, background: `radial-gradient(ellipse 85% 55% at 50% 40%, ${T.luz} 0%, rgba(255,214,150,.05) 45%, rgba(0,0,0,0) 70%)`, mixBlendMode: 'screen' }} />
      <div style={{ position: 'absolute', inset: 0, background: 'radial-gradient(ellipse 95% 70% at 50% 42%, rgba(0,0,0,0) 40%, rgba(0,0,0,.78) 100%)' }} />
      <div style={{ position: 'absolute', inset: 0, background: 'linear-gradient(180deg, rgba(0,0,0,.45) 0%, rgba(0,0,0,0) 18%, rgba(0,0,0,0) 62%, rgba(0,0,0,.7) 100%)' }} />
    </div>
  );
};
