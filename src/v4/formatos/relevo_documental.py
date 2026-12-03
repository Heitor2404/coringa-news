"""Source-bound two-level geographic comparisons in the native ATLAS.
The terrain background is not a survey of water levels. Numeric labels are
published elevations in the same datum, never sampled from RGB pixels.
"""
import math
from urllib.parse import urlsplit

DATASET='terrain_tiles_us'
def finite(v):return type(v) in (int,float) and math.isfinite(v)
def url(v):
    u=urlsplit(str(v or ''))
    return u.scheme=='https' and bool(u.hostname) and not u.username and not u.password and u.port in (None,443)

def validate(review,roi):
    if not isinstance(review,dict) or review.get('publish') is not False or review.get('origin')!='INSPECAO_ASSISTIDA_PRIVADA' or review.get('dataset')!=DATASET:
        raise ValueError('E405-RELEVO-ORIGEM')
    if not isinstance(roi,list) or len(roi)!=4 or not all(finite(v) for v in roi):raise ValueError('E405-RELEVO-ROI')
    o,s,l,n=roi
    # This source profile is licensed for the contiguous USA. Other regional
    # DEM providers require their own source/attribution profile.
    if not -125<o<l<-66 or not 25<s<n<49:raise ValueError('E405-RELEVO-DATASET-REGIAO')
    if not url(review.get('source_levels')) or not url(review.get('source_positions')) or not isinstance(review.get('datum'),str) or not review['datum'].strip() or review.get('quantity')!='normal_max_water_surface_elevation' or review.get('position_kind')!='reference_at_dam_not_elevation_sample' or review.get('unit') not in ('ft','m'):
        raise ValueError('E405-RELEVO-FONTE')
    pts=review.get('points')
    if not isinstance(pts,list) or len(pts)!=2:raise ValueError('E405-RELEVO-PONTOS')
    for p in pts:
        if not isinstance(p,dict) or not isinstance(p.get('label'),str) or not 1<=len(p['label'])<=12 or not finite(p.get('value')) or not isinstance(p.get('lonlat'),list) or len(p['lonlat'])!=2 or not all(finite(v) for v in p['lonlat']):
            raise ValueError('E405-RELEVO-PONTO')
        x,y=p['lonlat']
        if not o<=x<=l or not s<=y<=n:raise ValueError('E405-RELEVO-FORA-ROI')
    if pts[0]['value']<=pts[1]['value'] or pts[0]['lonlat']==pts[1]['lonlat'] or pts[0]['label']==pts[1]['label']:raise ValueError('E405-RELEVO-ORDEM')
    factor=.3048 if review['unit']=='ft' else 1
    return {'review':review,'roi':roi,'difference_m':round((pts[0]['value']-pts[1]['value'])*factor,3),'labels':[{'nome':p['label']+' máx. '+format(round(p['value']*factor),',d').replace(',','.')+' m','lonlat':p['lonlat']} for p in pts]}

def bind(plan,review,roi):
    data=validate(review,roi)
    dur=plan['duracao']
    plan['rotulos']=[{**p,'t0':max(.3,dur*f),'t1':dur,'estilo':'ponto'} for p,f in zip(data['labels'],(.22,.48))]
    return data

def check(proof,need=None):
    data=proof.get('relief_comparison')
    if not isinstance(data,dict):raise ValueError('E405-RELEVO-SEM-PROVA')
    recomputed=validate(data.get('review'),data.get('roi'))
    if any(data.get(k)!=v for k,v in recomputed.items()):raise ValueError('E405-RELEVO-DADOS-DIVERGENTES')
    if need is not None and (data.get('need_id')!=need['id'] or data.get('facts')!=need['fatos'] or data.get('show')!=need['mostrar']):
        raise ValueError('E405-RELEVO-VINCULO')
    rasters=proof.get('mapeamento',{}).get('rasters_ativos',[])
    if not rasters or any(r.get('dataset')!=DATASET for r in rasters):raise ValueError('E405-RELEVO-SEM-DEM')
    return data
