"""Wide geographic overview: safe native camera feasibility, no gate bypass.

An entire Pacific view cannot be squeezed into the legacy full-height
Mercator canvas just by relaxing the original ROI check. Derive a new
bounded viewport as a candidate contract, and distinguish an infeasible
legacy canvas from a feasible lower-height viewport. No render or coverage.
"""
import math,json
from pathlib import Path
from scripts.qa_e409_localizadores import unwrap
from src.v4.formatos import plano as A
from src.v4.formatos.qa_area_segura import carregar

def evaluate(spec, safe):
    m=A.raster_info(spec['raster']);west,south,east,north=m['bbox']
    pts=[(unwrap(p['lon'],west,east),p['lat']) for p in spec['points']]
    merc=[A.merc(*p) for p in pts]
    xx,yy=zip(*merc);dx=max(xx)-min(xx);dy=max(yy)-min(yy)
    # The film compositor owns titles and subtitles. Use its exact safe
    # visual slot, with marker margins included rather than a looser ROI.
    l,t,r,b=safe['slots']['visual'];w=r-l;h=b-t
    usable_w=w-96;usable_h=h-96
    if min(usable_w,usable_h)<=0:raise ValueError('E409-OVERVIEW-SAFE')
    maximum=min(usable_w/dx if dx else math.inf,usable_h/dy if dy else math.inf,
                512*2**m['nitido_ate'])
    minimum=max(w/((east-west)/360),h/(A.merc(0,south)[1]-A.merc(0,north)[1]),h)
    # A point near a raster edge needs enough world pixels to retain its
    # marker margin without moving the viewport beyond the source.
    bx0,by0=A.merc(west,north);bx1,by1=A.merc(east,south)
    distances=(min(xx)-bx0,bx1-max(xx),min(yy)-by0,by1-max(yy))
    edge_floor=max((48/d if d>0 else math.inf for d in distances))
    minimum=max(minimum,edge_floor)
    legacy_min=1920
    # The global legacy camera fills 1920 px vertically; a smaller map
    # canvas has a smaller legitimate minimum world size.
    report={'id':spec['id'],'safe_slot':[l,t,r,b],'max_world_px':round(maximum,3),
            'legacy_min_world_px':legacy_min,'panel_min_world_px':round(minimum,3),
            'legacy_possible':maximum>=legacy_min,'panel_possible':False,
            'publish':False,'coverage_credit':False}
    if minimum>maximum:return report
    world=min(maximum,max(minimum,minimum*1.08))
    # A viewport center must satisfy both raster bounds and all marker
    # margins. Intersect intervals instead of recentering blindly.
    xlo=max(bx0+w/2/world,max(xx)-usable_w/2/world)
    xhi=min(bx1-w/2/world,min(xx)+usable_w/2/world)
    ylo=max(by0+h/2/world,max(yy)-usable_h/2/world)
    yhi=min(by1-h/2/world,min(yy)+usable_h/2/world)
    if xlo>xhi or ylo>yhi:return report
    cx=(xlo+xhi)/2;cy=(ylo+yhi)/2
    pixels=[[round(l+w/2+(x-cx)*world,2),round(t+h/2+(y-cy)*world,2)] for x,y in merc]
    if any(not l+47<=x<=r-47 or not t+47<=y<=b-47 for x,y in pixels):raise ValueError('E409-OVERVIEW-POINT')
    report.update(panel_possible=True,world_px=round(world,3),zoom=round(math.log2(world/512),5),
                  center_merc=[cx,cy],points_px=pixels,raster_sha256=m['sha256'],
                  status='PANEL_GEOMETRY_CANDIDATE_NOT_RENDERED')
    return report

def main():
    safe=carregar()
    q=json.loads(Path('benchmarks/e409/localizadores_comerciais_20261214.json').read_text())
    rows=[evaluate(s,safe) for s in q['cases'] if len(s['points'])>1]
    for row in rows:print('E409 WIDE MAP '+json.dumps(row),flush=True)
    if len(rows)!=2:raise ValueError('E409-OVERVIEW-COUNT')
    if any(x['legacy_possible'] or not x['panel_possible'] for x in rows):raise ValueError('E409-OVERVIEW-GEOMETRY')
if __name__=='__main__':main()
