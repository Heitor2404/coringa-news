import json,hashlib,subprocess,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageStat
from io import BytesIO
ROOT=Path('qa_scientific_visual_e401')
def main():
 p=json.loads((ROOT/'props.json').read_text())['plan'];r=json.loads((ROOT/'projection.json').read_text());f=ROOT/'portrait.mp4';frames=p['duration']
 v=next(s for s in json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(f)]))['streams'] if s['codec_type']=='video')
 assert (v['width'],v['height'],int(v['nb_frames']),v['r_frame_rate'])==(720,1280,frames,'30/1')
 subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(f),'-f','null','-'],check=True)
 sheet=Image.new('RGB',(810,1506),'#111');d=ImageDraw.Draw(sheet)
 for i in range(9):
    frame=int((i+.5)*frames/9)
    im=Image.open(BytesIO(subprocess.check_output(['ffmpeg','-v','error','-ss',str(frame/30),'-i',str(f),'-frames:v','1','-f','image2pipe','-vcodec','png','-']))).convert('RGB')
    assert max(ImageStat.Stat(im).stddev)>8
    im.thumbnail((270,480));x=i%3*270;y=i//3*502;sheet.paste(im,(x,y));d.text((x+4,y+480),str(frame),fill='white')
 sheet.save(ROOT/'portrait-contact.jpg',quality=90)
 by={x['frame']:x for x in r['frames']};ann={x['frame']:x['rows'] for x in r['annotations']};errors=[];stats=[]
 if set(by)!=set(range(frames)):errors.append('MISSING_FRAMES')
 if p['kind']=='anatomy':
    for s in p['shots']:
        xs=[by.get(i,{}) for i in range(s['start'],s['end'])]
        if not all(x.get('selected') and x.get('parts') and x.get('focus')==s['focus'] for x in xs):errors.append('PART_SELECTION')
        if s['focus']:
            rows=[next((a for a in ann.get(i,[]) if a.get('id')=='anatomy-focus' and a.get('status')=='VISIBLE'),None) for i in range(s['start'],s['end'])]
            good=[a for a in rows if a];coverage=len(good)/len(rows);jump=max((math.hypot(a['x']-b['x'],a['y']-b['y']) for a,b in zip(rows,rows[1:]) if a and b),default=0)
            stats.append({'focus':s['focus'],'coverage':coverage,'max_anchor_step':jump})
            if coverage<.9 or jump>35:errors.append('ANCHOR')
 else:
    dist=[by[i]['distance'] for i in sorted(by)]
    if not dist or dist[-1]>=dist[0]*.55 or any(b>a+1e-5 for a,b in zip(dist,dist[1:])):errors.append('NO_APPROACH')
    if any(x.get('signals')!=(i>=65) for i,x in by.items()):errors.append('SIGNAL_TIMING')
    if any(not (36<a['x']<664 and 320<a['y']<910) for x in by.values() for a in x['actors']):errors.append('ACTOR_POSITION')
    stats.append({'initial_distance':dist[0] if dist else None,'final_distance':dist[-1] if dist else None})
 (ROOT/'qa.json').write_text(json.dumps({'publish':False,'technical_gate':not errors,'errors':errors,'stats':stats,'frames':frames,'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'visual_approval':'PENDING','limitations':'Anatomical subset, no heartbeat; organic motion schematic, no measured migration/deformation. Frame logs not artistic approval.'},indent=2))
 assert not errors,errors
if __name__=='__main__':main()
