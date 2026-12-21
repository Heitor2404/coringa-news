"""E449 camera, overlay geometry and immutable E448 compatibility checks."""
import copy, math, zipfile
from pathlib import Path
import numpy as np
import pytest
from scripts import geo_temporal_e448 as G
BENCH=G.ROOT/'benchmarks/e449'

def spec(name):return G.read(BENCH/(name+'.json'))
def tl(src):return G.timeline(src,'a'*64)
def extract(src,name,tmp):
    p=tmp/name;p.mkdir()
    with zipfile.ZipFile(BENCH/'source_fixtures.zip') as z:
        for a in src['assets']+([src['legend_asset']] if src.get('legend_asset') else [])+[src['background']]:
            f=p/a['path'];f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(z.read(a['fixture']))
    return p

def test_camera_cinematic_registers_field_and_anchors_with_no_outside_pixels():
    src=spec('ian');p=src['markers'][0]['lonlat'];x0,y0,x1,y1=src['bbox'];mx,my=G.merc(*p)
    expected=np.array([G.W*(mx-x0)/(x1-x0),G.H*(y1-my)/(y1-y0)])
    starts=[]
    for i in (0,30,90,120,180,239):
        coef,inv=G.camera_for(i,240);M=np.r_[coef,1.].reshape(3,3)
        for xy in [(0,0),(G.W,0),(G.W,G.H),(0,G.H)]:
            v=M@np.array([*xy,1]);v=v[:2]/v[2]
            assert 0<=v[0]<=G.W and 0<=v[1]<=G.H
        x,y=G.screen_anchor(src,p,inv);v=M@np.array([x,y,1]);assert np.allclose(v[:2]/v[2],expected,atol=1e-7)
        starts.append((x,y))
    assert math.dist(starts[0],starts[-1])>8
    other=src['context_labels'][-1]['lonlat']; assert math.dist(G.screen_anchor(src,other,G.camera_for(0,240)[1]),G.screen_anchor(src,other,G.camera_for(239,240)[1]))>20
    assert all(math.dist(G.screen_anchor(src,p,G.camera_for(i,240)[1]),G.screen_anchor(src,p,G.camera_for(i+1,240)[1]))<2 for i in range(239))

def test_events_are_source_timed_and_labels_not_overlapping():
    for name in ('ian','california'):
        s=spec(name);timeline=tl(s);events=G.visible_marker_events(s,timeline)
        assert events==([{'first_frame':210,'source_time':'2022-09-28T21:00:00Z','marker_label':'Costa da Flórida'}] if name=='ian' else [])
        assert G.visible_marker_events(s,timeline,profile=G.PROFILE_E448)==[]
        for i in (0,29,90,209,210,239):
            layout=G.marker_layout(s,timeline,i);boxes=[row[-1] for row in layout]
            assert len(layout)>=2
            assert all(70<=a<c<=G.W-70 and 376<=b<d<=1558 for a,b,c,d in boxes)
            assert not any(G._bbox_overlap(a,b) for j,a in enumerate(boxes) for b in boxes[j+1:])
            assert all(not event or G.timestamp(timeline['frames'][G.choose(timeline,i)]['time'])>=G.timestamp(m['start_at']) for m,event,_,_,_ in layout)
    assert G.marker_layout(spec('ian'),tl(spec('ian')),239)[0][1] is True

def test_pinned_data_and_legacy_context_and_new_context(tmp_path):
    src=spec('ian');root=extract(src,'ian',tmp_path)
    G.validate_source(root,src)
    bad=copy.deepcopy(src);bad['context_labels'][0]['lonlat'][0]+=.1
    with pytest.raises(ValueError,match='E449_PLACES_BINDING'):G.validate_source(root,bad)
    ctx=G.render_context(root,src,G.PROFILE_E449)
    assert ctx[-2]==G.TOPO_SHA and ctx[-1]==src['background']['sha256']
    # Geographic texture under the data must not recolor opaque field pixels.
    coef,_=G.camera_for(0,src['duration_s']*G.FPS)
    fg=ctx[1][0].transform((G.W,G.H),G.Image.Transform.PERSPECTIVE,coef,resample=G.Image.Resampling.NEAREST)
    img=np.array(G.compose(src,tl(src),ctx,0));field=np.array(fg)
    # In the unobscured interior, almost every fully opaque sample has exact source RGB.
    region=(slice(430,1480),slice(80,1000));mask=field[region][:,:,3]==255
    assert mask.sum()>1000
    eq=np.all(img[region]==field[region][:,:,:3],axis=2)
    assert eq[mask].mean()>.94
    legacy=copy.deepcopy(src);legacy.pop('background');legacy.pop('context_labels')
    old=G.render_context(root,legacy,G.PROFILE_E448)
    assert len(old)==4 and np.array_equal(np.asarray(G.compose(legacy,tl(legacy),old,0)),np.asarray(G._compose_legacy(legacy,tl(legacy),old,0)))
