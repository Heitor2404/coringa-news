"""Private reviewed partitions of a stacked reference, not arbitrary cropping.
A partition preserves every decoded pixel across the ordered shots. The editor
must observe the separation and confirm the panels share a meaningful scale.
"""
from pathlib import Path
from PIL import Image,ImageChops
from .stage_bytes_e405 import digest

def split(source,expected,cut,output):
    source=Path(source);output=Path(output)
    if digest(source)!=expected:raise ValueError('E405-PANEL-PARENT-HASH')
    with Image.open(source) as raw:
        im=raw.convert('RGB');w,h=im.size
        if type(cut) is not int or not w<h or not 0<cut<h or cut!=h-cut or min(w,cut)<600 or w<=cut:
            raise ValueError('E405-PANEL-PARTITION')
        # Boundary must be visually reviewed; equality alone is not semantic proof.
        output.mkdir(parents=True,exist_ok=True);rows=[]
        for i,(top,bottom) in enumerate(((0,cut),(cut,h))):
            path=output/f'panel-{i+1}.png'
            im.crop((0,top,w,bottom)).save(path)
            rows.append({'schema':'coringa.panel.partition.v1','parent':str(source),'parent_sha256':expected,
                'index':i,'box':[0,top,w,bottom],'dimensions':[w,h],'path':str(path),'sha256':digest(path),
                'publish':False,'semantic_review':'PENDING'})
        return rows

def validate(plan):
    groups={};pairs=[]
    for mid,item in plan.get('media',{}).items():
        d=item.get('panel_derivation')
        if d is None:continue
        if plan.get('tipo')!='PROVA_VISUAL_PRIVADA' or plan.get('publicar') is not False or item.get('media_type')!='photo' or d.get('schema')!='coringa.panel.partition.v1' or d.get('publish') is not False or d.get('semantic_review')!='PENDING':raise ValueError('E405-PANEL-SCOPE')
        if d.get('path')!=item.get('local_source') or d.get('sha256')!=item.get('expected_sha256'):raise ValueError('E405-PANEL-BINDING')
        for p in (Path(d['parent']),Path(d['path'])):
            if p.is_absolute() or '..' in p.parts or p.parts[:1]!=('stage_documental',) or not p.resolve().is_relative_to(Path('stage_documental').resolve()) or p.is_symlink():raise ValueError('E405-PANEL-PATH')
        groups.setdefault(d['parent_sha256'],[]).append((mid,item,d))
    for parent_sha,group in groups.items():
        if len(group)!=2:raise ValueError('E405-PANEL-INCOMPLETE')
        group.sort(key=lambda x:x[2]['index'])
        (_,a,x),(_,b,y)=group
        if [x['index'],y['index']]!=[0,1] or x['parent']!=y['parent'] or x['dimensions']!=y['dimensions'] or any(a.get(k)!=b.get(k) for k in ('page','credit','license','rights_status')):raise ValueError('E405-PANEL-GROUP')
        w,h=x['dimensions']
        if h%2 or x['box']!=[0,0,w,h//2] or y['box']!=[0,h//2,w,h] or not w<h or w<=h//2:raise ValueError('E405-PANEL-BOX')
        parent=Path(x['parent'])
        if digest(parent)!=parent_sha:raise ValueError('E405-PANEL-PARENT-HASH')
        with Image.open(parent) as im:
            im=im.convert('RGB')
            if im.size!=(w,h):raise ValueError('E405-PANEL-DIMENSIONS')
            for _,_,d in group:
                if digest(d['path'])!=d['sha256']:raise ValueError('E405-PANEL-HASH')
                with Image.open(d['path']) as panel:
                    expect=im.crop(tuple(d['box']))
                    if panel.size!=expect.size or ImageChops.difference(expect,panel.convert('RGB')).getbbox():raise ValueError('E405-PANEL-PIXELS')
        if x['sha256']==y['sha256']:raise ValueError('E405-PANEL-IDENTICAL')
        shots=plan['shots'];idx=[[i for i,s in enumerate(shots) if s.get('asset')==mid] for mid,_,_ in group]
        if any(len(i)!=1 for i in idx) or idx[1][0]!=idx[0][0]+1:raise ValueError('E405-PANEL-ORDER')
        first,second=(shots[i[0]] for i in idx)
        if any(s.get('type')!='photo' or s.get('photo_framing')!='integral' or s.get('assetB') or s.get('photo_roi_candidate') or s.get('photo_crop_preview') for s in (first,second)):raise ValueError('E405-PANEL-SHOT')
        if not first.get('id') or not second.get('id') or first['id']==second['id'] or not first.get('headline') or not second.get('headline') or first['headline']==second['headline']:raise ValueError('E405-PANEL-FACT')
        pairs.append((group[0][0],group[1][0]))
    return {'groups':len(groups),'pairs':pairs,'publish':False,'semantic_review':'PENDING'}
