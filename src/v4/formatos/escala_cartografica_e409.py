"""Physical scale is part of the editorial obligation, not decorative zoom.

Facility detail is an editorial viewport around an independently identified
place, never a claimed facility boundary or navigation chart. A named
facility cannot be passed off as a continent-scale location marker.
"""
import math,re,unicodedata

# Explicitly researched scale references; extend by verified source, not guess.
# The airport's published runway length is used solely to size the camera.
# Do not add it to the narration or assert a current layout from older imagery.
FACILITIES=({
    'aliases':('aeroporto de lhasa','aeroporto lhasa','aeroporto de lhasa gonggar','aeroporto internacional de lhasa gonggar','lhasa gonggar international airport','lhasa gonggar airport'),
    'reference':'https://ourairports.com/airports/zuls/runways.html',
    'name':'Aeroporto de Lhasa',
    'lonlat':[90.911951,29.298001],
    'scale_reference_m':4000,
    'viewport_width_m':6200,
    'viewport_height_m':4800,
},)

def norm(v):
    return ' '.join(re.sub(r'[^a-z0-9 ]',' ',unicodedata.normalize('NFKD',str(v).lower()).encode('ascii','ignore').decode()).split())

def detalhe(m):
    q=m['atlas']
    label=norm(q['label']);title=norm(m.get('title',''))
    if m.get('objective')!='localizacao':return m
    rec=next((r for r in FACILITIES if label in r['aliases'] or title in r['aliases']),None)
    if rec is None:return m
    # Source reviewed in the original geographic contract must correspond to
    # the independently researched reference; no replacement of a distant pin.
    lon,lat=rec['lonlat'];x,y=q['lonlat']
    if math.hypot((x-lon)*111320*math.cos(math.radians(lat)),(y-lat)*111320)>3000:
        raise ValueError('E409-INSTALACAO-COORDENADA-DIVERGENTE')
    dx=rec['viewport_width_m']/2/(111320*math.cos(math.radians(lat)))
    dy=rec['viewport_height_m']/2/111320
    roi=[lon-dx,lat-dy,lon+dx,lat+dy]
    # Keep the original reviewed pin and coordinate receipt. The center is
    # a reference camera target; the marker is not rewritten.
    if not roi[0]<=x<=roi[2] or not roi[1]<=y<=roi[3]:
        raise ValueError('E409-INSTALACAO-FORA-DO-QUADRO')
    old=q['roi']
    if not (old[0]<=roi[0] and old[1]<=roi[1] and old[2]>=roi[2] and old[3]>=roi[3]):
        raise ValueError('E409-INSTALACAO-FORA-DA-REGIAO-REVISADA')
    return {**m,'atlas':{**q,'roi':roi},'delta':1.6,'fonte_continua':True,
            'facility_detail':{'schema':'coringa.e409.facility_detail.v1','publish':False,
                               'source':rec['reference'],'scale_reference_m':rec['scale_reference_m'],
                               'viewport_width_m':rec['viewport_width_m'],'viewport_height_m':rec['viewport_height_m'],
                               'roi':roi,'min_final_zoom':12.,'max_tile_zoom':14,
                               'scope':'EDITORIAL_VIEWPORT_NOT_FACILITY_BOUNDARY','visual_approval':'PENDING'}}

APROX_ROI,APROX_DELTA,APROX_MIN,APROX_MAX=.45,2.6,1.2,4.5
def aproximar(m):
    """E414: o mapa abre na região revisada e CHEGA ao ponto nomeado.

    O destino é uma janela menor, contida na região já revisada e em volta do mesmo pino; a
    relação geográfica (países, oceano) aparece na abertura. Nenhuma coordenada é criada.
    Mapa que existe para relacionar dois lugares distantes mantém a região inteira."""
    q=m['atlas'];o,s,l,n=q['roi'];x,y=q['lonlat']
    if m.get('objective')!='localizacao' or m.get('facility_detail') or m.get('require_whole_region') is True:return m
    instruction=norm(m.get('mostrar',''))
    # A relation between named places is a different visual obligation at
    # every geographic scale, not only for continental-sized regions.
    if re.search(r'\b(em relacao|entre|between|relative to|in relation to)\b',instruction):return m
    w,h=(min(APROX_MAX,max(APROX_MIN,v*APROX_ROI)) for v in (l-o,n-s))
    if w>=l-o or h>=n-s:return m
    a=min(max(x-w/2,o),l-w);b=min(max(y-h/2,s),n-h)
    # Do not zoom into a viewport that strands the reviewed marker at a
    # screen edge. Keep the existing whole-region contract instead.
    if not (.12<=(x-a)/w<=.88 and .12<=(y-b)/h<=.88):return m
    roi=[a,b,a+w,b+h];pino=[x,y]
    from scripts.qa_atlas_multiscale import escalas
    def tenta(r,d):
        try:return bool(escalas(r,d,fonte_continua=True))
        except ValueError:return False
    fora=[v+360 if i%2==0 else v for i,v in enumerate(roi)]
    for d in (APROX_DELTA,2.2,1.8,1.4,1.2):
        if tenta(roi,d):break
        if roi[2]<0 and tenta(fora,d):roi,pino=fora,[x+360,y];break   # atravessa o antimeridiano
    else:return m
    return {**m,'atlas':{**q,'roi':[round(v,5) for v in roi],'lonlat':pino},'delta':d,'fonte_continua':True,
            'aproximacao':{'schema':'coringa.e414.aproximacao.v1','roi_revisada':list(q['roi']),'publish':False,'visual_approval':'PENDING'}}

def validar_camera(m,cam,metas):
    f=m.get('facility_detail')
    if not f:return
    z=cam.get('zoom_fim',0)
    if not isinstance(z,(int,float)) or z<f['min_final_zoom']:
        raise ValueError('E409-INSTALACAO-ZOOM-INSUFICIENTE')
    if not any(x.get('dataset')=='s2_2016' and x.get('fonte',{}).get('zoom_tiles',0)>=math.ceil(z) for x in metas):
        raise ValueError('E409-INSTALACAO-SEM-BASE-NATIVA')
