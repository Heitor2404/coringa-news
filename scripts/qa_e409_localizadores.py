"""Offline, source-bound portrait locator prototype with continuous longitude.
Uses the existing Natural Earth Mercator rasters, never fabricated coastlines.
Not a canonical delivery, no coverage credit, no publication.
"""
import hashlib,json,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
ROOT=Path('motor4/formatos/dados/raster')
W,H=720,1280
TOP,BOTTOM=205,1045
PANEL_H=BOTTOM-TOP
def merc(lat):
    if not -85<=lat<=85:raise ValueError('E409-LAT')
    return .5-math.asinh(math.tan(math.radians(lat)))/(2*math.pi)
def unwrap(lon,west,east):
    if not -180<=lon<=180:raise ValueError('E409-LON')
    a=[lon+k*360 for k in (-1,0,1) if west<=lon+k*360<=east]
    if not a:raise ValueError('E409-LOCATOR-OUTSIDE-BASE')
    return min(a,key=lambda x:abs(x-(west+east)/2))
def viewport(points,bounds,min_width):
    west,south,east,north=bounds
    p=[(unwrap(x['lon'],west,east)/360,merc(x['lat'])) for x in points]
    xs,ys=zip(*p);aspect=W/PANEL_H
    width=max(min_width/360,(max(xs)-min(xs))/.65,(max(ys)-min(ys))*aspect/.65)
    height=width/aspect
    cx=(min(xs)+max(xs))/2;cy=(min(ys)+max(ys))/2
    l,r=west/360,east/360;t,b=merc(north),merc(south)
    if width>r-l or height>b-t:raise ValueError('E409-LOCATOR-BASE-SMALL')
    cx=max(l+width/2,min(r-width/2,cx));cy=max(t+height/2,min(b-height/2,cy))
    box=(cx-width/2,cy-height/2,cx+width/2,cy+height/2)
    pixels=[((x-box[0])/width*W,(y-box[1])/height*PANEL_H+TOP) for x,y in p]
    if any(not 38<=x<=W-38 or not TOP+38<=y<=BOTTOM-38 for x,y in pixels):raise ValueError('E409-LOCATOR-MARGIN')
    return box,pixels
def image_base(spec):
    p=ROOT/(spec['raster']+'.json');meta=json.loads(p.read_text())
    src=ROOT/meta['arquivo']
    if hashlib.sha256(src.read_bytes()).hexdigest()!=meta['sha256'] or meta.get('atribuicao')!='Natural Earth':raise ValueError('E409-RASTER')
    im=Image.open(src).convert('RGB')
    if list(im.size)!=meta['px']:raise ValueError('E409-RASTER-SIZE')
    c=meta['cantos'];bounds=(c[0][0],c[3][1],c[1][0],c[0][1])
    return im,meta,bounds
def layout_labels(points,pixels,font,draw):
    """Find the complete collision-free layout before revealing any marker.
    Candidate offsets include diagonals and leader lines; do not greedily
    commit one label and leave later labels without room.
    """
    def overlaps(a,b,pad=6):
        return not (a[2]+pad<b[0] or a[0]-pad>b[2] or a[3]+pad<b[1] or a[1]-pad>b[3])
    def hit_marker(r,x,y):
        return r[0]-24<=x<=r[2]+24 and r[1]-24<=y<=r[3]+24
    choices=[]
    credit=(W-160,BOTTOM-42,W-8,BOTTOM-5)
    for point,(x,y) in zip(points,pixels):
        bb=draw.textbbox((0,0),point['name'],font=font)
        tw=bb[2]-bb[0]+24;th=44
        cand=[]
        for dy in (0,-40,40,-75,75,-115,115,-160,160):
            for a in (x+30,x-tw-30,x-tw/2,max(12,min(W-12-tw,x-tw/2))):
                c=y-th/2+dy
                rr=(round(a),round(c),round(a+tw),round(c+th))
                if rr[0]<12 or rr[2]>W-12 or rr[1]<TOP+12 or rr[3]>BOTTOM-12:continue
                if overlaps(rr,credit) or any(hit_marker(rr,px,py) for px,py in pixels):continue
                # Choose shortest leader; prefer horizontal displacement.
                px=max(rr[0],min(rr[2],x));py=max(rr[1],min(rr[3],y))
                distance=math.hypot(px-x,py-y)
                cand.append((distance+abs(dy)*.15,rr))
        choices.append([r for _,r in sorted(set(cand))])
    order=sorted(range(len(points)),key=lambda i:len(choices[i]))
    selected={}
    def solve(k):
        if k==len(order):return True
        i=order[k]
        for rr in choices[i]:
            if any(overlaps(rr,o) for o in selected.values()):continue
            selected[i]=rr
            if solve(k+1):return True
            del selected[i]
        return False
    if not solve(0):raise ValueError('E409-LOCATOR-LABEL')
    return [selected[i] for i in range(len(points))]

def frame(spec,base,box,pixels,t):
    im,meta,bounds=base;west,south,east,north=bounds
    l,top,r,bottom=box
    x0=(l-west/360)/(east/360-west/360)*im.width
    x1=(r-west/360)/(east/360-west/360)*im.width
    y0=(top-merc(north))/(merc(south)-merc(north))*im.height
    y1=(bottom-merc(north))/(merc(south)-merc(north))*im.height
    if not -1e-6<=x0<x1<=im.width+1e-6 or not -1e-6<=y0<y1<=im.height+1e-6:raise ValueError('E409-CROP')
    # No silent enlargement of weak rasters beyond the established 1.25x.
    scale=max(W/(x1-x0),PANEL_H/(y1-y0))
    if scale>1.25:raise ValueError('E409-LOCATOR-UPSCALE')
    tile=im.transform((W,PANEL_H),Image.Transform.EXTENT,(x0,y0,x1,y1),resample=Image.Resampling.BICUBIC)
    canvas=Image.new('RGB',(W,H),'black');canvas.paste(tile,(0,TOP))
    d=ImageDraw.Draw(canvas);font=ImageFont.truetype('DejaVuSans-Bold.ttf',29);credit=ImageFont.truetype('DejaVuSans.ttf',17)
    # Calculate all labels at the settled camera, even those not yet visible.
    # This prevents a label jumping when a later marker appears.
    positions=layout_labels(spec['points'],pixels,font,d) if t>=0 else []
    visible=0
    for j,((x,y),point) in enumerate(zip(pixels,spec['points'])):
        if t<j*.5:continue
        rr=positions[j];a,c,_,_=rr
        px=max(rr[0],min(rr[2],x));py=max(rr[1],min(rr[3],y))
        d.line((x,y,px,py),fill='#171A1C',width=5)
        d.line((x,y,px,py),fill='#FFDD39',width=2)
        rad=10+10*max(0,1-(t-j*.5)/.65)
        d.ellipse((x-rad-2,y-rad-2,x+rad+2,y+rad+2),outline='#181818',width=5)
        d.ellipse((x-rad,y-rad,x+rad,y+rad),outline='#FFDD39',width=4)
        d.ellipse((x-4,y-4,x+4,y+4),fill='#FFDD39')
        d.rounded_rectangle(rr,radius=7,fill='#171A1C')
        d.text((a+12,c+4),point['name'],font=font,fill='white')
        visible+=1
    d.text((W-12,BOTTOM-24),'Natural Earth',font=credit,fill='white',anchor='ra',stroke_width=2,stroke_fill='#202020')
    return canvas,{'native_scale':round(scale,3),'labels':visible,'viewport':box,'points':pixels}
def main():
    q=json.loads(Path('benchmarks/e409/localizadores_comerciais_20261214.json').read_text())
    if q.get('publish') is not False or q.get('coverage_credit') is not False:raise ValueError('E409-SCOPE')
    out=Path('stage_documental/e409-locators');out.mkdir(parents=True,exist_ok=True)
    for spec in q['cases']:
        if any(not x['source'].startswith('https://') for x in spec['points']):raise ValueError('E409-POINT-SOURCE')
        base=image_base(spec)
        box,pixels=viewport(spec['points'],base[2],spec['min_width_deg'])
        # Three frames prove progressive locator timing, not final motion or media coverage.
        for i,t in enumerate((0,.5,1.5)):
            im,receipt=frame(spec,base,box,pixels,t)
            im.save(out/(spec['id']+'-'+str(i)+'.png'))
        print('E409 LOCATOR '+json.dumps({'id':spec['id'],'status':'PRIVATE_FRAMES_ONLY','coverage_credit':False,'publish':False,**receipt},ensure_ascii=True),flush=True)
if __name__=='__main__':main()
