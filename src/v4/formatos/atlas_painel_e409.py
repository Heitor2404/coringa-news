"""Native bounded MapLibre viewport contract for private geographic context.

The full-height fiscal remains unchanged. This separate, narrower contract
requires a source-covered viewport, marker margins, exact reconstructed props,
and independently checked pixels before a technical documentary receipt.
"""
import hashlib,json,math,shutil
from pathlib import Path
from . import plano as A, atlas_ref
from .qa_area_segura import carregar
from .raster_antimeridiano_e409 import subdividir

def longitude(lon,west,east):
    xs=[lon+360*k for k in range(-2,3) if west<=lon+360*k<=east]
    if len(xs)!=1:raise ValueError('E409-WIDE-LONGITUDE')
    return xs[0]

def latitude(y):return math.degrees(math.atan(math.sinh(math.pi*(1-2*y))))

def calculate(spec):
    m=A.raster_info(spec['raster']);west,south,east,north=m['bbox']
    if not isinstance(spec.get('points'),list) or not 2<=len(spec['points'])<=4:raise ValueError('E409-WIDE-COUNT')
    if len({p['name'] for p in spec['points']})!=len(spec['points']):raise ValueError('E409-WIDE-NAMES')
    for p in spec['points']:
        if not isinstance(p.get('name'),str) or not p['name'] or len(p['name'])>46 or not p.get('source','').startswith('https://') or not p.get('scope'):
            raise ValueError('E409-WIDE-SOURCE')
        if any(type(p[k]) not in (int,float) or not math.isfinite(p[k]) for k in ('lon','lat')) or not -180<=p['lon']<=180 or not south<p['lat']<north:
            raise ValueError('E409-WIDE-COORDINATE')
    merc=[A.merc(longitude(p['lon'],west,east),p['lat']) for p in spec['points']]
    xx,yy=zip(*merc);dx=max(xx)-min(xx);dy=max(yy)-min(yy)
    l,t,r,b=carregar()['slots']['visual'];w=r-l;h=b-t;uw=w-96;uh=h-96
    maximum=min(uw/dx if dx else math.inf,uh/dy if dy else math.inf,512*2**m['nitido_ate'])
    bx0,by0=A.merc(west,north);bx1,by1=A.merc(east,south)
    distances=(min(xx)-bx0,bx1-max(xx),min(yy)-by0,by1-max(yy))
    minimum=max(w/(bx1-bx0),h/(by1-by0),h,max(48/d if d>0 else math.inf for d in distances))
    if minimum>maximum or maximum>=1920:raise ValueError('E409-WIDE-NOT-NEEDED-OR-IMPOSSIBLE')
    world=min(maximum,max(minimum,minimum*1.08))
    xlo=max(bx0+w/2/world,max(xx)-uw/2/world);xhi=min(bx1-w/2/world,min(xx)+uw/2/world)
    ylo=max(by0+h/2/world,max(yy)-uh/2/world);yhi=min(by1-h/2/world,min(yy)+uh/2/world)
    if xlo>xhi or ylo>yhi:raise ValueError('E409-WIDE-CENTER')
    cx=(xlo+xhi)/2;cy=(ylo+yhi)/2;z=round(math.log2(world/512),5);ws=512*2**z
    bounds=[(cx-w/2/ws)*360-180,latitude(cy+h/2/ws),(cx+w/2/ws)*360-180,latitude(cy-h/2/ws)]
    if not A.cobre(m,bounds) or z>m['nitido_ate']:raise ValueError('E409-WIDE-BASE')
    points_px=[[l+w/2+(x-cx)*ws,t+h/2+(y-cy)*ws] for x,y in merc]
    if any(not l+47<=x<=r-47 or not t+47<=y<=b-47 for x,y in points_px):raise ValueError('E409-WIDE-MARGIN')
    return {'safe_slot':[l,t,r,b],'center_merc':[cx,cy],'zoom':z,'roi':bounds,'points_px':points_px,
            'legacy_min_world_px':1920,'max_world_px':maximum,'raster_sha256':m['sha256']}

def preparar(spec,pasta,public,*,span=5):
    from . import ponte_mapa_atlas as B
    if span!=5 or spec.get('publish',False) is not False:raise ValueError('E409-WIDE-PRIVATE')
    q=calculate(spec);m=A.raster_info(spec['raster']);src=A.RASTER_DIR/(m.get('arquivo') or spec['raster']+'.jpg')
    ds=atlas_ref.datasets().get(m.get('dataset'),{})
    if not ds.get('uso_comercial') or not m.get('atribuicao') or B.sha256(src)!=m['sha256']:raise ValueError('E409-WIDE-SOURCE-SHA')
    geo=A.RAIZ/'motor4/formatos/dados/mundo.topo.json';g=json.loads(geo.read_text())
    if 'Natural Earth' not in ' '.join(g['meta']['atribuicao']):raise ValueError('E409-WIDE-GEO')
    cx,cy=q['center_merc'];z=q['zoom']
    points=[{'nome':p['name'],'lonlat':[longitude(p['lon'],m['bbox'][0],m['bbox'][2]),p['lat']],
             't0':.6+i*.7,'t1':span+.3,'estilo':'ponto'} for i,p in enumerate(spec['points'])]
    p={'formato':'atlas','canal':'coringa','duracao':span,'beats':[],
       'palco':[{'t':0,'tipo':'mapa','veu':'nenhum','camera':{'centro':[cx*360-180,latitude(cy)],'zoom':z}}],
       'rasters':[{'nome':spec['raster']}],'rotulos':points,'rotas':[],'destaques':[]}
    props=B.layout_documental_privado(A.props(p,A.tokens_canal(A.canal('coringa')),g,{}))
    props['e409_wide_panel']={'box':q['safe_slot']}
    dest=Path(public)/'_formato'/'raster';dest.mkdir(parents=True,exist_ok=True)
    props['rasters'],tiles=subdividir(props['rasters'][0],dest)
    pasta=Path(pasta);pasta.mkdir(parents=True,exist_ok=True);pp=pasta/'props_atlas_formato.json';B.jwrite(pp,props)
    receipt={'schema':1,'renderer':'ATLAS/Formato/PalcoMapa/MapLibre','palco_original':'Formato',
       'atlas_sha256':hashlib.sha256(json.dumps(p,sort_keys=True).encode()).hexdigest(),
       'props_sha256':B.sha256(pp),'inicio_s':0,'duracao_s':span,'frame_inicio':0,'frame_fim_inclusivo':149,
       'quadro_alvo':[1080,1920],'fps':30,'mapeamento':{'palco':'PalcoMapa/MapLibre','beat':'bounded_context','roi':q['roi'],'cam_zoom':z,
       'rasters_ativos':[{'nome':spec['raster'],'dataset':m['dataset'],'sha256':m['sha256'],'arquivo':str(src.relative_to(A.RAIZ)),'atribuicao':m['atribuicao']}],
       'origem_geografica':str(geo.relative_to(A.RAIZ))},'wide_context':{'schema':'E409_BOUNDED_VIEWPORT_V1','geometry':q,'points':spec['points'],
       'lesson':'geographic context only, not measured event trajectory','human_approval':'PENDING'},'raster_tiles':tiles,
       'documentary_layout':True,'editorial_title_baked':False,'status':'PREPARADO_NAO_RENDERIZADO',
       'aprovacao_humana':'PENDENTE','publicado':False}
    B.jwrite(pasta/'preparo_atlas.json',receipt)
    return receipt
