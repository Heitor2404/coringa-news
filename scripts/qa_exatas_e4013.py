import json,hashlib,subprocess,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageStat
from io import BytesIO
ROOT=Path('qa_exatas_e4013')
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
 if p['kind']=='dna':
    if not all(x.get('pairs')==12 and x.get('strands')==2 and x.get('focus')==(i>=144) for i,x in by.items()):errors.append('DNA_STRUCTURE')
    if len(by)==frames and by[239]['theta']<=by[0]['theta']:errors.append('NO_CAMERA_MOTION')
    stats.append({'pairs':12,'source':'1BNA','representation':'trace and schematic pair connectors'})
 else:
    for i,x in by.items():
        if x.get('destructive')!=(i>=120):errors.append('WAVE_PHASE')
        for a in x['samples']:
            if abs(a['sum']-a['p']-a['q'])>1e-7:errors.append('SUPERPOSITION')
    if len(by)==frames:
        pos=max(by[i]['peak'] for i in range(55,65));neg=min(by[i]['peak'] for i in range(175,185))
        if pos<1.95*p['amplitude'] or neg>.12*p['amplitude']:errors.append('INTERFERENCE')
        stats.append({'constructive_peak':pos,'destructive_minimum':neg,'amplitude':p['amplitude']})
 (ROOT/'qa.json').write_text(json.dumps({'publish':False,'technical_gate':not errors,'errors':errors,'stats':stats,'frames':frames,'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'visual_approval':'PENDING','limitations':'Molecular trace not literal bonds or dynamics; waves analytic illustrative pulses, not measured phenomenon. Frame logs not artistic approval.'},indent=2))
 assert not errors,errors
if __name__=='__main__':main()
