"""Actual Remotion pixel proof on a deterministic synthetic QA texture.

No source review or documentary coverage is claimed. Exercise real compositor
for two different dimensions, still and moving media, no paid calls.
"""
import hashlib,json,math,subprocess
from pathlib import Path
from io import BytesIO
from PIL import Image,ImageChops,ImageStat
import numpy as np

ROOT=Path('stage_documental/e410-surface-native')
PUBLIC=Path('motor4/remotion/public/film_editorial')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def cmd(args,**kw):return subprocess.run(args,check=True,timeout=480,**kw)
def image(w,h):
    x,y=np.meshgrid(np.arange(w,dtype=np.float32),np.arange(h,dtype=np.float32))
    return Image.fromarray(np.uint8(np.stack([100+65*np.sin(x/91)+35*np.cos(y/73),
      130+70*np.cos(x/147+y/111),110+65*np.sin(x/39-y/95)],axis=-1).clip(0,255)))
def probe(clip,sec):
    raw=subprocess.check_output(['ffmpeg','-v','error','-ss',str(sec),'-i',str(clip),'-frames:v','1','-f','image2pipe','-vcodec','png','pipe:1'])
    return Image.open(BytesIO(raw)).convert('RGB')
def expected(im,pos):
    w,h=im.size;side=min(w,h);left=(w-side)*pos[0];top=(h-side)*pos[1]
    return im.transform((1080,1080),Image.Transform.EXTENT,(left,top,left+side,top+side),Image.Resampling.BICUBIC)
def mae(a,b):
    return sum(ImageStat.Stat(ImageChops.difference(a.resize((64,64)),b.resize((64,64)))).mean)/3
def main():
    ROOT.mkdir(parents=True,exist_ok=True);PUBLIC.mkdir(parents=True,exist_ok=True)
    rows=[]
    for kind,w,h in [('photo',2400,1600),('video',1920,1080)]:
        src=image(w,h);tmp=ROOT/(kind+'.png');src.save(tmp)
        if kind=='video':
            v=ROOT/'source.mp4'
            cmd(['ffmpeg','-v','error','-y','-loop','1','-i',str(tmp),'-t','4','-r','30','-c:v','libx264','-pix_fmt','yuv420p',str(v)])
            tmp=v
        digest=sha(tmp);asset=PUBLIC/(digest+tmp.suffix);asset.write_bytes(tmp.read_bytes())
        media='film_editorial/'+asset.name
        shot={'id':'e410-'+kind,'start':0,'end':4,'type':kind,'asset':media,'source_dimensions':[w,h],
          'source':'Textura sintética de teste','lead':'PROVA DE COMPOSIÇÃO','headline':'Amostra técnica','subject':'Superfície de teste','evidence':'literal',
          'documentary_art_direction':'E407_UNIFIED_PRIVATE','documentary_taiwan_typography_trial':True,'documentary_cinema_style':True,
          'documentary_surface_e410':{'roi':[.1,0,.9,1],'position':[.5,.5],'sha256':digest,'height':1080}}
        if kind=='photo':shot['photo_crop_preview']={'height':1080,'position':[.5,.5],'status':'PRIVATE_CANDIDATE_REVIEW_PENDING','essential_screen':[0,0,1080,1080]}
        else:shot.update(video_context_layout='recorte_relacional_seguro',documentary_viewport='1:1',source_in_seconds=0,framing_positions=[{'at':0,'position':[.5,.5]},{'at':3,'position':[.5,.5]}])
        props={'duracao':4,'shots':[shot],'preview':True,'private_review_only':True,'documentary_media_preview':True,'documentary_contract_version':'coringa.aderencia.e405.v1'}
        pp=ROOT/(kind+'-props.json');pp.write_text(json.dumps(props,ensure_ascii=False))
        clip=ROOT/(kind+'-proof.mp4')
        cmd(['npx','--no-install','remotion','render','remotion/src/index.ts','FilmeEditorial',str(clip.resolve()),
             '--props='+str(pp.resolve()),'--frames=0-119','--codec=h264','--crf=22','--concurrency=1','--public-dir=remotion/public','--log=error'],cwd='motor4')
        a=probe(clip,.1);b=probe(clip,3.8);a.save(ROOT/(kind+'-start.png'));b.save(ROOT/(kind+'-end.png'))
        crop=lambda im:im.crop((0,120,1080,1200))
        first=mae(crop(a),expected(src,[.5,.5]))
        vx=1080/(w*max(1080/w,1080/h))
        dx=min(.05,max(0,(.8-vx)/4));lastpos=[(.5*(1-vx)+dx)/(1-vx),.5] if kind=='photo' else [.5,.5]
        end=mae(crop(b),expected(src,lastpos))
        movement=mae(crop(a),crop(b))
        if first>18 or end>18 or (kind=='photo' and movement<3) or (kind=='video' and movement>6):
            raise ValueError('E410-PIXELS '+str([kind,first,end,movement]))
        rows.append({'kind':kind,'frame_start_mae':round(first,3),'frame_end_mae':round(end,3),'editorial_motion_mae':round(movement,3),'sha256':sha(clip),'viewport_fraction':.5625,'synthetic':True,'coverage_credit':False})
        print('E410 NATIVE SURFACE '+json.dumps(rows[-1]),flush=True)
    (ROOT/'summary.json').write_text(json.dumps({'proofs':rows,'publish':False,'human_approval':'PENDING','coverage_credit':False}))
if __name__=='__main__':main()
