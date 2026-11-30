
import hashlib,json,subprocess
from pathlib import Path
from io import BytesIO
from PIL import Image,ImageDraw,ImageStat
ROOT=Path('qa_integrated_e40053')
def main():
 p=json.loads((ROOT/'projection.json').read_text());d=p['diagram'];f=ROOT/'portrait.mp4'
 v=next(s for s in json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(f)]))['streams'] if s['codec_type']=='video')
 assert (v['width'],v['height'],int(v['nb_frames']),v['r_frame_rate'])==(720,1280,d['duration'],'30/1')
 subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(f),'-f','null','-'],check=True)
 sheet=Image.new('RGB',(810,3*502),'#111');draw=ImageDraw.Draw(sheet)
 for i,frame in enumerate([int((i+.5)*d['duration']/9) for i in range(9)]):
  im=Image.open(BytesIO(subprocess.check_output(['ffmpeg','-v','error','-ss',str(frame/30),'-i',str(f),'-frames:v','1','-f','image2pipe','-vcodec','png','-']))).convert('RGB')
  assert max(ImageStat.Stat(im).stddev)>8
  im.thumbnail((270,480));x=i%3*270;y=i//3*502;sheet.paste(im,(x,y));draw.text((x+4,y+480),str(frame),fill='white')
 sheet.save(ROOT/'portrait-contact.jpg',quality=90)
 by={r['frame']:r for r in p['frames']};errors=[]
 for i in range(d['duration']):
  r=by.get(i);expected={a['id'] for a in d['relations'] if a['start']<=i<a['end']}
  if not r or set(r['ids'])!=expected or r['collision'] or not r['captionFit'] or not all(a['fit'] for a in r['labels']) or not expected<={a['id'] for a in r['labels']}:errors.append(i)
 (ROOT/'qa.json').write_text(json.dumps(dict(publish=False,frames=d['duration'],technical_gate=not errors,failed_frames=errors,sha256=hashlib.sha256(f.read_bytes()).hexdigest(),visual_approval='PENDING',limitations='Authored schematic, not to scale or autonomous; DOM geometry and full decode do not certify artistic quality.'),indent=2))
 assert not errors, f'GEOMETRY_OR_TIMING {errors[:12]}'
if __name__=='__main__':main()
